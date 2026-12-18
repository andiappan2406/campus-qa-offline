from contextlib import closing
from pathlib import Path
from shutil import copy2
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.institutional import DATABASES, bundle_path, connect, index_available
from app.main import app
from scripts.update_institutional_databases import activate, publish


@unittest.skipUnless(bundle_path(), "The database handover is not installed")
class TestDatabaseUpdates(unittest.TestCase):
    def setUp(self):
        installed = bundle_path()
        temporary = Path(self.enterContext(TemporaryDirectory()))
        self.bundle = temporary / "institutional"
        self.knowledge = temporary / "knowledge.db"
        for member in DATABASES.values():
            target = self.bundle / member
            target.parent.mkdir(parents=True, exist_ok=True)
            copy2(installed / member, target)
        copy2(installed / DATABASES["knowledge"], self.knowledge)
        self.enterContext(patch.dict("os.environ", {
            "PS7_DATABASE_BUNDLE": str(self.bundle),
            "PS7_CONTEXT_DIRECTORY": str(temporary / "context"),
            "PS7_OPERATOR_PASSWORD": "",
        }))
        self.client = self.enterContext(TestClient(app))

    def test_policy_update_rebuilds_search_and_can_roll_back(self):
        with closing(sqlite3.connect(self.knowledge)) as db, db:
            row = db.execute("""
                SELECT child_id, parent_id FROM children
                WHERE parent_id LIKE 'policy:library%' ORDER BY child_id LIMIT 1
            """).fetchone()
            child_id, parent_id = row
            passage = "The library offers photonarchivist training every Tuesday at 4 PM."
            db.execute("UPDATE children SET text = ? WHERE child_id = ?", (passage, child_id))
            db.execute("UPDATE parents SET text = ? WHERE parent_id = ?", (passage, parent_id))

        def ask():
            response = self.client.post("/api/v1/ask", json={"question": "When is photonarchivist training?"})
            self.assertEqual(response.status_code, 200, response.text)
            return response.json()

        self.assertFalse(ask()["sources"])
        revision = publish(self.bundle, replacements={"knowledge": self.knowledge})
        self.assertFalse(index_available(bundle_path()))
        updated = ask()
        self.assertIn(passage, updated["answer"])
        self.assertEqual(updated["sources"][0]["record_id"], parent_id)

        self.knowledge.write_text("invalid replacement", encoding="utf-8")
        with self.assertRaises(sqlite3.DatabaseError):
            publish(self.bundle, replacements={"knowledge": self.knowledge})
        self.assertEqual(bundle_path().name, revision)
        self.assertIn(passage, ask()["answer"])
        activate(self.bundle, "base")
        self.assertFalse(ask()["sources"])

    def test_placement_context_tracks_revisions(self):
        def ask():
            response = self.client.post("/api/v1/ask", json={
                "question": "which branch are eligible for the google india datascientist",
                "use_llm": True,
            })
            result = response.json()
            self.assertEqual(result["sources"][0]["record_id"], "placement:ROL0002")
            return result["answer"]

        placement = self.bundle.parent / "placement.db"
        copy2(self.bundle / DATABASES["placement"], placement)
        with closing(sqlite3.connect(placement)) as db, db:
            db.execute("DELETE FROM criteria_branches WHERE role_id='ROL0002' AND branch='CSE'")
        with patch("app.placement_catalogue.classify_student_intent", return_value="branches") as model:
            original = ask()
            self.assertIn("CSE (", original)
            publish(self.bundle, replacements={"placement": placement})
            self.assertTrue((bundle_path() / "placement_context.json").is_file())
            self.assertNotIn("CSE (", ask())
            self.assertNotIn("CSE (", model.call_args.args[1]["branches"])
            activate(self.bundle, "base")
            self.assertEqual(ask(), original)

    def test_student_update_is_visible_to_existing_session(self):
        credentials = {"username": "2023CSE001", "password": "p001"}
        self.assertEqual(self.client.post("/api/v1/auth/login", json=credentials).status_code, 200)
        student = self.bundle.parent / "student.db"
        copy2(self.bundle / DATABASES["student"], student)
        with connect(self.bundle, "student") as db:
            original = db.execute("SELECT cgpa FROM students WHERE student_id = ?", (credentials["username"],)).fetchone()[0]
        updated = 8.76 if original != 8.76 else 8.67
        with closing(sqlite3.connect(student)) as db, db:
            db.execute("UPDATE students SET cgpa = ? WHERE student_id = ?", (updated, credentials["username"]))

        def ask():
            response = self.client.post("/api/v1/ask", json={"question": "What is my CGPA?"})
            self.assertEqual(response.status_code, 200, response.text)
            return response.json()

        self.assertIn(f"CGPA: {original:g}", ask()["answer"])
        publish(self.bundle, replacements={"student": student})
        answer = ask()
        self.assertIn(f"CGPA: {updated:g}", answer["answer"])
        self.assertEqual(answer["sources"][0]["record_id"], "student:2023CSE001:cgpa")
        activate(self.bundle, "base")
        self.assertIn(f"CGPA: {original:g}", ask()["answer"])
