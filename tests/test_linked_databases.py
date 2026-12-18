import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.institutional import bundle_path, connect, demo_students
from app.main import app, cache
from app.student_passwords import set_password


@unittest.skipUnless(bundle_path(), "The database handover is not installed")
class TestLinkedDatabases(unittest.TestCase):
    def setUp(self):
        cache.clear()
        credentials = self.enterContext(TemporaryDirectory())
        self.environment = patch.dict("os.environ", {
            "PS7_OPERATOR_PASSWORD": "",
            "PS7_STUDENT_CREDENTIALS": str(Path(credentials) / "accounts.db"),
        })
        self.environment.start()
        self.addCleanup(self.environment.stop)
        self.client = TestClient(app, headers={"X-PS7-Browser": "1"})
        self.addCleanup(self.client.close)
        response = self.client.post("/api/v1/auth/login", json={"username": " 2023cse001 ", "password": "p001"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {
            "username": "2023CSE001", "role": "student", "record_id": "2023CSE001",
        })

    def ask(self, question, **extra):
        result = self.client.post("/api/v1/ask", json={"question": question, **extra})
        self.assertEqual(result.status_code, 200, result.text)
        return result.json()

    def test_roll_numbers_require_the_correct_password(self):
        for username, password in (
            ("s001", "p001"), ("2023CSE001", "p002"), ("2023ZZZ999", "p001"),
            ("2023CSE127", "p001"),
        ):
            with self.subTest(username=username):
                result = self.client.post("/api/v1/auth/login", json={"username": username, "password": password})
                self.assertEqual(result.status_code, 401)
        other_roll = "2023CSE002"
        result = self.client.post("/api/v1/auth/login", json={"username": other_roll, "password": "p002"})
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json()["record_id"], other_roll)

    def test_provisioned_roll_number_reaches_its_own_record(self):
        root = bundle_path()
        with connect(root, "student") as db:
            row = next(row for row in db.execute("SELECT student_id, cgpa FROM students ORDER BY student_id")
                       if row["student_id"] not in demo_students(root))
        roll = row["student_id"]
        result = self.client.post("/api/v1/auth/login", json={"username": roll, "password": "pass-for-test"})
        self.assertEqual(result.status_code, 401)
        set_password(roll, "pass-for-test")
        result = self.client.post("/api/v1/auth/login", json={"username": roll, "password": "pass-for-test"})
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json()["record_id"], roll)
        answer = self.ask("What is my CGPA?", user_id="2023CSE001")
        self.assertIn(f"CGPA: {row['cgpa']}", answer["answer"])
        self.assertEqual(answer["sources"][0]["record_id"], f"student:{roll}:cgpa")

    def test_student_attendance_and_policy_use_linked_sources(self):
        result = self.ask("What is my current attendance?", user_id="2023CSE126")
        self.assertIn("95.19%", result["answer"])
        self.assertEqual(result["sources"][0]["record_id"], "student:2023CSE001:attendance")
        result = self.ask("Is my attendance enough for exams?")
        self.assertIn("CSE701", result["answer"])
        self.assertIn("policy:attendance_policy:sec2", [item["record_id"] for item in result["sources"]])

    def test_attendance_for_one_course_returns_only_that_course(self):
        for course in ("Open Elective II", "Professional Ethics", "CSE704"):
            with self.subTest(course=course):
                result = self.ask(f"What is my attendance in {course}?")
                answer = "CSE704 Open Elective II - Professional Ethics: 34/36 classes (94.44%)."
                self.assertEqual(result["answer"], answer)
                self.assertEqual(result["sources"][0]["snippet"], answer)
                self.assertEqual(result["sources"][0]["record_id"], "student:2023CSE001:attendance:CSE704")
        self.assertEqual(self.ask("What is my attendance in an unknown course?")["sources"], [])

    def test_attendance_across_every_enrolled_course(self):
        with connect(bundle_path(), "student") as db:
            rows = db.execute("""
                SELECT a.*, c.course_name FROM attendance a JOIN courses c USING(course_code)
                WHERE student_id=?
            """, ("2023CSE001",)).fetchall()
        self.assertTrue(rows)
        for row in rows:
            code = row["course_code"]
            for question in (f"what is attendance in {row['course_name']}", f"what is my attendance is {code.lower()}"):
                with self.subTest(question=question):
                    reply = self.ask(question, use_llm=False)
                    expected = f"{code} {row['course_name']}: {row['classes_attended']}/{row['classes_held']} classes ({row['attendance_pct']:.2f}%)."
                    if row["semester"] != 7:
                        expected = f"Semester {row['semester']} · " + expected
                    self.assertEqual(reply["answer"], expected)
                    self.assertEqual(reply["sources"][0]["record_id"], f"student:2023CSE001:attendance:{code}")
                    self.assertEqual(reply["sources"][0]["snippet"], expected)
        self.assertFalse(self.ask("my attendance in CSE404 semester 7")["sources"])
        self.assertIn("CSE407", self.ask("Computer Networks lab attendance")["answer"])
        self.assertFalse(self.ask("my attendance in networks")["sources"])

    def test_attendance_phrasing_and_follow_up(self):
        self.assertEqual(self.ask("WHAT IS PERCENTAGE", session_id="new")["route"], "clarification")
        for question in (
            "WHAT IS MY PERCENTAGE IN OPEN ELECTIVE",
            "WHAT IS MY PERCENTAGE IN OPEN ELECTIVE II",
            "what is my attendance Open Elective II",
            "WHAT IS PERCENTAGE",
        ):
            with self.subTest(question=question):
                result = self.ask(question, session_id="elective")
                self.assertIn("94.44%", result["answer"])
                self.assertEqual(result["sources"][0]["record_id"], "student:2023CSE001:attendance:CSE704")
        result = self.ask("WHAT IS MY ATTENDANCE PERCENTAGE")
        self.assertEqual(result["answer"], "Your current-semester attendance is **95.19%**.")

    def test_general_placement_eligibility_resolves_against_roles(self):
        result = self.ask("AM I ELIGIBLE FOR THE PLACEMENTS")
        self.assertIn("No roles in the supplied placement database match", result["answer"])
        self.assertIn("policy:placement_policy:sec4", [source["record_id"] for source in result["sources"]])

    def test_course_enrollment_paraphrases(self):
        for question in ("what is my enrolled course", "Which subjects am I taking?",
                         "Show the modules I registered for"):
            with self.subTest(question=question):
                result = self.ask(question)
                self.assertIn("CSE704 Open Elective II - Professional Ethics", result["answer"])
                self.assertEqual(result["sources"][0]["record_id"], "student:2023CSE001:courses")
        self.assertEqual(self.ask("What were my enrolled courses last semester?", use_llm=True)["sources"], [])

    def test_model_selects_an_existing_lookup_for_unfamiliar_phrasing(self):
        cases = (
            ("What is on my academic plate this term?", "courses", "courses"),
            ("How many units have I accumulated?", "credits", "credits_earned"),
        )
        for question, intent, citation in cases:
            with self.subTest(question=question), patch("app.main.classify_student_intent", return_value=intent):
                result = self.ask(question, use_llm=True)
                self.assertEqual(result["sources"][0]["record_id"], f"student:2023CSE001:{citation}")

    def test_school_percentages_resolve_to_the_signed_in_students_marks(self):
        for question in ("tenth %", "Class X marks", "Please provide my SSLC score", "what is my 10th percentage", "tenth_pct", "What were my marks in class 10?"):
            with self.subTest(question=question):
                result = self.ask(question)
                self.assertEqual(result["answer"], "10th-grade percentage: 85.2%.")
                self.assertEqual(result["sources"][0]["record_id"], "student:2023CSE001:tenth_pct")
        self.assertEqual(self.ask("what is my 12th percentage")["answer"], "12th-grade percentage: 75.5%.")
        with TestClient(app) as anonymous:
            self.assertEqual(anonymous.post("/api/v1/ask", json={"question": "tenth_pct"}).json()["sources"], [])

    def test_one_cell_paraphrases_follow_source_even_with_stale_card(self):
        from contextlib import closing
        from shutil import copy2
        import sqlite3
        from app.institutional import DATABASES

        roll = "2023CSE001"
        questions = (
            "what is my 10 mark", "what is my 10 percentage", "tenth %", "10th percentage", "tenth_pct", "Class X marks",
            "How much did I score in my tenth board exams?",
            "Could you please tell me the percentage I obtained in class ten?",
            "What was my overall SSLC aggregate?",
            "Kindly show the percentage recorded for my matriculation examination.",
            "What is my grade 10 percentgae?", "10th percantage", "tenth percentge",
            "What percentage is listed in my academic profile for class X?",
            "SSC per cent", "What were my 10th standard marks?",
        )
        sql = "SELECT tenth_pct FROM students WHERE student_id = ?"
        original = bundle_path()
        with connect(original, "student") as db:
            before = db.execute(sql, (roll,)).fetchone()[0]

        def verify(root):
            with connect(root, "student") as db:
                value = db.execute(sql, (roll,)).fetchone()[0]
            expected = f"10th-grade percentage: {value:g}%."
            for question in questions:
                with self.subTest(question=question, value=value):
                    result = self.ask(question, use_llm=False)
                    self.assertEqual(result["answer"], expected)
                    self.assertEqual([(s["record_id"], s["snippet"]) for s in result["sources"]],
                                     [(f"student:{roll}:tenth_pct", expected)])
            return value

        verify(original)
        target = Path(self.enterContext(TemporaryDirectory()))
        for filename in DATABASES.values():
            dest = target / filename
            dest.parent.mkdir()
            copy2(original / filename, dest)
        with patch.dict("os.environ", {"PS7_DATABASE_BUNDLE": str(target),
                                       "PS7_PROFILE_DB": str(target / "derived.db")}):
            # Keep the downloaded card unchanged and reuse the authenticated session.
            with closing(sqlite3.connect(target / DATABASES["student"])) as db, db:
                db.execute("UPDATE students SET tenth_pct = ? WHERE student_id = ?",
                           (72.3 if before != 72.3 else 81.4, roll))
            self.assertNotEqual(verify(target), before)
        with connect(original, "student") as db:
            self.assertEqual(db.execute(sql, (roll,)).fetchone()[0], before)

    def test_short_requests_route_to_authenticated_records(self):
        for question, key, phrase in (
            ("what is my 10 mark", "tenth_pct", "85.2%"),
            ("what is my 10 percentage", "tenth_pct", "85.2%"),
            ("10th percentage", "tenth_pct", "85.2%"),
            ("12 marks", "twelfth_pct", "75.5%"),
            ("name", "full_name", "Sneha Anand"),
            ("current CGPA", "cgpa", "6.5"),
            ("first semester GPA", "sgpa:semester1", "6.25"),
            ("registered courses", "courses", "CSE704"),
            ("Open Elective II attendence", "attendance:CSE704", "94.44%"),
            ("Data Structures internal marks", "results", "31/40"),
            ("placement offers", "offers", "offer"),
            ("exam timetable", "exam_schedule", "CSE"),
        ):
            with self.subTest(question=question):
                result = self.ask(question, use_llm=True)
                self.assertEqual(result["sources"][0]["record_id"], f"student:2023CSE001:{key}")
                self.assertIn(phrase.lower(), result["answer"].lower())

    def test_unmatched_subject_never_expands_to_all_records(self):
        for question in ("Unknown Course marks", "Unknown Course attendance"):
            with self.subTest(question=question):
                answer = self.ask(question, use_llm=True)
                self.assertEqual(answer["route"], "clarification")
                self.assertFalse(answer["sources"])

    def test_short_mixed_profile_request(self):
        result = self.ask("tenth %, HSC marks and first semester GPA", use_llm=False)
        self.assertEqual([s["record_id"] for s in result["sources"]], [
            f"student:2023CSE001:{key}" for key in ("tenth_pct", "twelfth_pct", "sgpa:semester1")
        ])
        for value in ("85.2%", "75.5%", "6.25"):
            self.assertIn(value, result["answer"])

    def test_semester_model_cannot_change_metric_or_term(self):
        question = "How did I perform in my third semester?"
        for label in ("sgpa", "unknown", None):
            with patch("app.main.classify_student_intent", return_value=label):
                rejected = self.ask(question, use_llm=True)
                self.assertFalse(rejected["sources"])
                self.assertEqual(rejected["route"], "clarification")
        with patch("app.main.classify_student_intent", return_value="results"):
            answer = self.ask(question, use_llm=True)
            self.assertEqual(answer["sources"][0]["record_id"], "student:2023CSE001:results:semester3")
            self.assertIn("CSE301", answer["answer"])
            self.assertNotIn("COM101", answer["answer"])
        from app.data_query import QueryPlan, execute_plan
        with self.assertRaises(ValueError):
            execute_plan(bundle_path(), QueryPlan(dataset="profile", operation="list", fields=["cgpa"]),
                         "GPA in semester 3", student_id="2023CSE001")

    def test_semester_results_match_latest_attempts(self):
        overall = self.ask("semester 6 overall result")
        regular = self.ask("semester 6 result")
        self.assertEqual(overall["answer"], regular["answer"])
        self.assertEqual(overall["sources"], regular["sources"])
        with connect(bundle_path(), "student") as db:
            for sem, questions in [(1, ["sem 1 result", "first semester grades", "results for sem1", "Show me my report card for semester 1"]),
                                   (3, ["sem 3 results", "3rd sem marks", "my semester 3 results"])]:
                expected = {row[0]: row for row in db.execute("""
                    SELECT course_code, total_marks, grade, result, attempt_no FROM results
                    WHERE student_id=? AND semester=? ORDER BY attempt_no
                """, ("2023CSE001", sem))}
                self.assertTrue(expected)
                for question in questions:
                    with self.subTest(question=question):
                        reply = self.ask(question, use_llm=True)
                        self.assertEqual(reply["sources"][0]["record_id"], f"student:2023CSE001:results:semester{sem}")
                        lines = reply["sources"][0]["snippet"].splitlines()
                        self.assertEqual(len(lines), len(expected))
                        for code, marks, grade, outcome, attempt in expected.values():
                            line, = [line for line in lines if line.startswith(code + " ")]
                            self.assertIn(f"{marks}/100, grade {grade}, {outcome} (attempt {attempt})", line)
                            self.assertIn(line, reply["answer"])
        self.assertFalse(self.ask("sem 99 results", use_llm=True)["sources"])

    def test_sgpa_uses_the_requested_semester(self):
        for question in ("first semester GPA", "SGPA sem1", "what is my sgpa in semester 1", "What is my GPA in sem 1?", "What is my SGPA in the 1st semester?"):
            with self.subTest(question=question):
                result = self.ask(question)
                self.assertEqual(result["answer"], "Semester 1 SGPA: 6.25.")
                self.assertEqual(result["sources"][0]["record_id"], "student:2023CSE001:sgpa:semester1")
        self.assertEqual(self.ask("What is my SGPA in semester 99?")["sources"], [])
        self.assertEqual(self.ask("What is my current semester?")["answer"], "Current semester: 7.")

    def test_profile_and_semester_fields_match_the_database(self):
        from app.institutional import STUDENT_FIELDS

        with connect(bundle_path(), "student") as db:
            profile = db.execute("""
                SELECT p.*, s.admission_year, s.data_source FROM v_student_profile p
                JOIN students s USING (student_id) WHERE student_id = '2023CSE001'
            """).fetchone()
            semester = db.execute("""
                SELECT * FROM semester_summary WHERE student_id = '2023CSE001' AND semester = 1
            """).fetchone()
        for field in [field for field, _, _ in STUDENT_FIELDS] + ["tenth_pct", "twelfth_pct"]:
            with self.subTest(field=field):
                result = self.ask(field)
                self.assertIn(f"student:2023CSE001:{field}", [s["record_id"] for s in result["sources"]])
                self.assertIn(str(profile[field]), result["answer"])
        for field in ("credits_registered", "credits_earned", "pending_arrears"):
            with self.subTest(field=field):
                result = self.ask(f"What are my {field.replace('_', ' ')} in semester 1?")
                self.assertIn(f"student:2023CSE001:{field}:semester1", [s["record_id"] for s in result["sources"]])
                self.assertIn(f": {semester[field]}.", result["answer"])

    def test_dynamic_query_uses_scoped_sql_and_public_metadata(self):
        import json

        plans = [
            ("What are my highest internal marks in semester 1?", {
                "dataset": "results", "operation": "max", "fields": ["internal_marks"],
                "filters": [{"field": "semester", "op": "eq", "value": 1}],
            }, "student:2023CSE001:query:results"),
            ("How many placement roles have a minimum CGPA below 7?", {
                "dataset": "roles", "operation": "count",
                "filters": [{"field": "min_cgpa", "op": "lt", "value": 7}],
            }, "placement:query:roles"),
            ("How many policy documents are recorded?", {
                "dataset": "policies", "operation": "count",
            }, "knowledge:query:policies"),
        ]
        queries = [
            ("student", "SELECT MAX(internal_marks) FROM results WHERE student_id='2023CSE001' AND semester=1"),
            ("placement", "SELECT COUNT(*) FROM v_role_overview WHERE min_cgpa < 7"),
            ("knowledge", "SELECT COUNT(*) FROM documents"),
        ]
        for (question, plan, citation), (database, sql) in zip(plans, queries, strict=True):
            with self.subTest(question=question), patch("app.data_query.generate_query_plan", return_value=json.dumps(plan)):
                with connect(bundle_path(), database) as db:
                    expected = db.execute(sql).fetchone()[0]
                result = self.ask(question, use_llm=True)
                self.assertTrue(result["answer"].endswith(f": {expected}."), result)
                self.assertEqual(result["sources"][0]["record_id"], citation)
                with patch("app.data_query.generate_query_plan", side_effect=AssertionError("Unexpected model call")):
                    offline = self.ask(question, use_llm=False)
                self.assertEqual(offline["answer"], result["answer"])
                self.assertEqual(offline["sources"], result["sources"])

    def test_public_catalogue_listing_without_model(self):
        result = self.ask("List 5 companies")
        self.assertEqual(result["sources"][0]["record_id"], "placement:query:companies")
        self.assertEqual(sum(line.startswith("- ") for line in result["answer"].splitlines()), 5)

    def test_query_plan_rejects_other_students_and_unknown_fields(self):
        from app.data_query import QueryPlan, execute_plan

        unsafe_plans = [
            {"dataset": "results", "operation": "list", "fields": ["total_marks"],
             "filters": [{"field": "student_id", "op": "eq", "value": "2023CSE002"}]},
            {"dataset": "profile", "operation": "list", "fields": ["email"]},
            {"dataset": "attendance", "operation": "count",
             "filters": [{"field": "semester", "op": "eq", "value": 6}]},
        ]
        for raw in unsafe_plans:
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                execute_plan(bundle_path(), QueryPlan.model_validate(raw), "My record for semester 1", student_id="2023CSE001")
        with self.assertRaises(ValueError):
            execute_plan(bundle_path(), QueryPlan(dataset="profile", operation="count"), "Count students")

    def test_joined_profile_has_student_records_and_original_policy_citations(self):
        result = self.ask("Show my student profile")
        self.assertIn("CGPA: 6.5", result["answer"])
        self.assertIn("10th-grade percentage: 85.2%", result["answer"])
        self.assertIn("Related policies", result["answer"])
        citations = {source["record_id"] for source in result["sources"]}
        self.assertIn("student:2023CSE001:profile", citations)
        self.assertIn("policy:attendance_policy:sec2", citations)
        self.assertIn("policy:placement_policy:sec4", citations)
        result = self.ask("What are my placement offers?")
        self.assertEqual(result["answer"], "No placement offers are recorded for your roll number.")

    def test_context_rebuilds_when_source_changes_and_remains_read_only(self):
        from sqlite3 import OperationalError
        from shutil import copy2
        from app.institutional import DATABASES
        from app.student_context import connect_context, ensure_context

        original = bundle_path()
        target = Path(self.enterContext(TemporaryDirectory()))
        context_dir = target / "derived"
        for filename in DATABASES.values():
            dest = target / filename
            dest.parent.mkdir()
            copy2(original / filename, dest)

        with patch.dict("os.environ", {"PS7_CONTEXT_DIRECTORY": str(context_dir)}):
            path = ensure_context(target)
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            with connect_context(target) as db:
                self.assertEqual(db.execute("SELECT COUNT(*) FROM student_profile").fetchone()[0], 2691)
                self.assertEqual(db.execute("SELECT COUNT(*) FROM v_role_overview").fetchone()[0], 250)
                self.assertEqual(db.execute("SELECT COUNT(*) FROM policy_sections").fetchone()[0], 79)
                self.assertIsNotNone(db.execute("SELECT * FROM v_placement_outcomes LIMIT 1").fetchone())
                with self.assertRaises(OperationalError):
                    db.execute("DELETE FROM student_profile WHERE 0")
            inode = path.stat().st_ino
            self.assertEqual(ensure_context(target).stat().st_ino, inode)
            # Stage a changed source without touching the original handover.
            from contextlib import closing
            import sqlite3
            with closing(sqlite3.connect(target / DATABASES["student"])) as db, db:
                db.execute("UPDATE students SET section = 'Z' WHERE student_id = '2023CSE001'")
            with connect_context(target) as db:
                self.assertEqual(db.execute("SELECT section FROM student_profile WHERE student_id='2023CSE001'").fetchone()[0], "Z")
            self.assertNotEqual(path.stat().st_ino, inode)

    def test_question_with_multiple_records_and_a_public_policy(self):
        result = self.ask("What is my CGPA and SGPA in semester 1? What are the central library hours?")
        ids = {source["record_id"] for source in result["sources"]}
        self.assertEqual(ids, {
            "student:2023CSE001:cgpa", "student:2023CSE001:sgpa:semester1",
            "policy:library_and_facilities_rules:sec2",
        })
        self.assertIn("6.25", result["answer"])
        self.assertIn("18:00", result["answer"])

    def test_named_course_preserves_all_requested_mark_components(self):
        result = self.ask("What are my internal and external marks in Data Structures?")
        self.assertIn("CSE302 Data Structures", result["answer"])
        self.assertIn("Internal marks: 31/40", result["answer"])
        self.assertIn("External marks: 40/60", result["answer"])
        self.assertNotIn("CSE303", result["answer"])

    def test_arrear_definition_uses_definition_section(self):
        for question in ("what is arrear", "what is an arrear", "define arrear", "define arrears",
                         "What are backlogs?", "What's arrear?"):
            with self.subTest(question=question), patch("app.main.select_evidence", side_effect=AssertionError("Definition must use the policy directly")):
                result = self.ask(question, use_llm=True)
                self.assertTrue(result["answer"].startswith("An arrear is a course"))
                self.assertEqual(result["sources"][0]["record_id"], "policy:arrear_policy:sec1")
        for question in ("What is my arrear count?", "What are my current arrears?"):
            result = self.ask(question, use_llm=True)
            self.assertEqual(result["sources"][0]["record_id"], "student:2023CSE001:current_arrears")

    def test_conversational_policy_and_personal_questions(self):
        for question, citation in (
            ("Could you explain CGPA in simple words?", "policy:grading_and_cgpa_policy:sec4"),
            ("What does SGPA mean?", "policy:grading_and_cgpa_policy:sec3"),
            ("Revaluation meaning", "policy:examination_regulations:sec8"),
            ("Please tell me about medical leave", "policy:attendance_policy:sec6"),
            ("What is my CGPA?", "student:2023CSE001:cgpa"),
            ("Could you show my semester 6 results please?", "student:2023CSE001:results:semester6"),
        ):
            with self.subTest(question=question):
                result = self.ask(question, use_llm=True)
                self.assertEqual(result["sources"][0]["record_id"], citation)

    def test_deadlines_and_scoped_followups(self):
        for question, section in (
            ("if we are apply for revaluation within how many days we have to apply?", "examination_regulations:sec8"),
            ("How long do I have to submit my medical certificate?", "attendance_policy:sec6"),
        ):
            result = self.ask(question, use_llm=True)
            self.assertIn("seven days", result["answer"])
            self.assertEqual(result["sources"][0]["record_id"], "policy:" + section)
        self.ask("Show my semester 6 results", session_id="term")
        followup = self.ask("What about semester 3?", session_id="term")
        self.assertIn("CSE301", followup["answer"])
        self.assertNotIn("CSE601", followup["answer"])

    def test_policy_conditions_keep_all_requirements(self):
        for question in ("what is elibility for the distinction?", "How can I get distinction?"):
            with patch("app.llm_engine.classify_student_intent", return_value="p0") as model:
                result = self.ask(question, use_llm=True)
                model.assert_called_once()
                self.assertEqual(result["sources"][0]["record_id"], "policy:grading_and_cgpa_policy:sec6")
                for condition in ("8.5", "no history of arrears", "regular four years"):
                    self.assertIn(condition, result["answer"])
        self.assertIn("90%", self.ask("What do I need to qualify for a merit scholarship?")["answer"])

    def test_hours_refer_to_the_requested_schedule(self):
        for question, start, end in (
            ("working hour", "09:00", "16:55"),
            ("give working hour", "09:00", "16:55"),
            ("What are the college timings?", "09:00", "16:55"),
            ("library working hours", "08:30", "18:00"),
            ("exam timings", "09:30", "12:30"),
        ):
            with self.subTest(question=question):
                result = self.ask(question, use_llm=True)
                self.assertIn(start, result["answer"])
                self.assertIn(end, result["sources"][0]["snippet"])

    def test_selection_rounds_group_identical_roles(self):
        result = self.ask("how many selection rounds in google india", use_llm=True)
        self.assertIn("4 selection rounds", result["answer"])
        self.assertEqual(result["answer"].count("Hiring Manager Interview"), 1)
        self.assertEqual(len(result["sources"]), 2)
        for question in ("Google India data scientist hiring process", "Selection rounds for ROL0002"):
            result = self.ask(question)
            self.assertEqual([s["record_id"] for s in result["sources"]], ["placement:ROL0002:selection_rounds"])

    def test_policy_search_and_exact_role(self):
        result = self.ask("What is the minimum attendance required for end-semester exams?")
        self.assertIn("75%", result["answer"])
        self.assertTrue(result["sources"][0]["record_id"].startswith("policy:"))
        result = self.ask("Who approves condonation for low attendance?")
        self.assertIn("Head of the Department", result["answer"])
        result = self.ask("Tell me about ROL0001")
        self.assertIn("Google India", result["answer"])
        self.assertEqual(result["sources"][0]["record_id"], "placement:ROL0001")

    def test_linked_policy_takes_precedence_over_old_demo_hours(self):
        result = self.ask("What are the central library hours?")
        self.assertIn("18:00", result["answer"])
        self.assertEqual(result["sources"][0]["record_id"], "policy:library_and_facilities_rules:sec2")
        result = self.ask("What are the central library hours on Sunday?")
        self.assertEqual(result["sources"], [])

    def test_eligibility_matches_shared_student_and_placement_fields(self):
        result = self.ask("Am I eligible for ROL0001?")
        self.assertIn("CGPA: 6.5 (requires ≥ 7.5)", result["answer"])
        self.assertIn("placement:ROL0001", [item["record_id"] for item in result["sources"]])
        recommendations = self.client.get("/api/v1/placement/suggest-roles", params={"student_id": "2023CSE001"})
        self.assertEqual(recommendations.status_code, 200)
        self.assertEqual(recommendations.json()["student"]["student_id"], "2023CSE001")
        self.assertEqual(recommendations.json()["recommended_openings"], [])

    def test_other_students_are_private_and_databases_are_read_only(self):
        result = self.client.post("/api/v1/ask", json={"question": "What is 2023CSE126's CGPA?"})
        self.assertEqual(result.status_code, 403)
        with TestClient(app) as anonymous:
            result = anonymous.post("/api/v1/ask", json={"question": "What is my CGPA?", "user_id": "2023CSE001"})
            self.assertEqual(result.status_code, 403)
        with connect(bundle_path(), "student", with_placement=True) as database:
            from sqlite3 import OperationalError

            for table in ("students", "placement.companies"):
                with self.assertRaises(OperationalError):
                    database.execute(f"DELETE FROM {table} WHERE 0")
