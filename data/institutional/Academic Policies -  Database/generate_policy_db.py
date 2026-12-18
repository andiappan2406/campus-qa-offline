#!/usr/bin/env python3
"""Build knowledge.db: the Academic Policies knowledge base (unstructured text) for the AMYPO project.

Parent-child layout:
  documents -> parents (one policy section, returned to the answer step) -> children (2-4 sentence chunks, searched).
  children_fts is an FTS5 (BM25) index over the children. Dense vectors (FAISS) are built later from `children`.
All numbers come from the constants below, which MUST equal student.db `academic_rules`
(validate_policy_db.py checks this when student.db sits next to it).
"""
import os, re, sqlite3

HERE = os.path.dirname(os.path.abspath(__file__))
EFFECTIVE = "2026-06-01"
VERSION = "2026.1"

MIN_ATT, COND_FLOOR = 75, 65
INT_MAX, EXT_MAX, PASS_TOTAL, PASS_EXT = 40, 60, 50, 20
MAX_ATTEMPTS = 3

SCHEMA = """
CREATE TABLE documents (
  doc_id TEXT PRIMARY KEY, title TEXT NOT NULL, category TEXT NOT NULL,
  version TEXT NOT NULL, effective_date TEXT NOT NULL, summary TEXT NOT NULL,
  data_source TEXT NOT NULL DEFAULT 'synthetic-illustrative'
);
CREATE TABLE parents (
  parent_id TEXT PRIMARY KEY,                -- citation id, e.g. policy:attendance_policy:sec2
  doc_id TEXT NOT NULL REFERENCES documents(doc_id),
  section_no TEXT NOT NULL, heading TEXT NOT NULL, text TEXT NOT NULL, position INTEGER NOT NULL,
  UNIQUE (doc_id, section_no)
);
CREATE TABLE children (
  child_id TEXT PRIMARY KEY,                 -- e.g. policy:attendance_policy:sec2#c1
  parent_id TEXT NOT NULL REFERENCES parents(parent_id),
  seq INTEGER NOT NULL, text TEXT NOT NULL,
  UNIQUE (parent_id, seq)
);
CREATE VIRTUAL TABLE children_fts USING fts5(text, heading, tokenize='porter unicode61');
CREATE INDEX idx_parents_doc ON parents(doc_id);
CREATE INDEX idx_children_parent ON children(parent_id);
CREATE VIEW v_policy_sections AS
SELECT p.parent_id, d.doc_id, d.title, d.category, p.section_no, p.heading, p.text
FROM parents p JOIN documents d ON d.doc_id = p.doc_id;
"""

D = []  # (doc_id, title, category, summary, [(heading, text), ...])

D.append(("attendance_policy", "Attendance Policy", "Attendance",
 "Minimum attendance, condonation and detention rules for end-semester exams.", [
 ("Purpose and scope", "This policy applies to every undergraduate student in every branch and batch. Attendance is counted separately for each course, for theory, laboratory and project courses alike. It decides whether a student may write the end-semester examination of that course."),
 ("Minimum attendance", f"A student must have at least {MIN_ATT}% attendance in a course to be eligible for its end-semester examination. Attendance is calculated as classes attended divided by classes held in that course, multiplied by 100. The percentage is checked course by course and not on the overall average."),
 ("Condonation of shortage", f"A student whose attendance in a course is from {COND_FLOOR}% up to below {MIN_ATT}% may apply for condonation of the shortage. Condonation is approved by the Head of the Department, and it needs a valid reason such as illness or an approved college activity. The application must be submitted before the end-semester registration closes. Without approval the student cannot write the exam for that course."),
 ("Detention", f"A student whose attendance in a course is below {COND_FLOOR}% is detained in that course and cannot be condoned. A detained student must repeat the course in a later semester and attend it again. Detention in one course does not stop the student from writing the exams of other courses where attendance is sufficient."),
 ("Approved leave and activities", "Days of approved leave are not counted as present, but they can be used as supporting reasons for condonation. Students representing the college in sports, technical events or placement drives get on-duty permission through the class advisor. On-duty days are added to attendance only when the permission letter is submitted within five working days after the event."),
 ("Medical leave", "Absence due to illness needs a medical certificate from a registered doctor, submitted within seven days of returning to class. A medical certificate supports a condonation request, but it does not increase the attendance percentage by itself. Extended medical leave of more than fifteen working days must be reported to the Head of the Department."),
 ("Checking attendance", "Attendance is updated in the student portal every week. A student who finds a mistake must report it to the course faculty within seven days. The class advisor shares a shortage list with students whose attendance is below the minimum at the middle of each semester."),
 ("Placement and attendance", "Many recruiters set their own minimum attendance for placement drives. The attendance used for this check is the overall attendance of the current semester so far. A student below a company's attendance requirement cannot attend that company's drive, even if the CGPA requirement is met."),
]))

D.append(("examination_regulations", "Examination Regulations", "Examinations",
 "Structure of marks, passing rules, exam eligibility, timings and malpractice.", [
 ("Marks structure", f"Every theory and laboratory course is assessed for 100 marks. Internal assessment carries {INT_MAX} marks and the end-semester examination carries {EXT_MAX} marks. The total marks of a course is the sum of the internal and the external marks."),
 ("Passing rule", f"To pass a course a student must score at least {PASS_EXT} marks out of {EXT_MAX} in the end-semester examination and at least {PASS_TOTAL} marks out of 100 in total. Scoring {PASS_TOTAL} or more in total with fewer than {PASS_EXT} external marks is a fail. A failed course is recorded as an arrear with grade U."),
 ("Eligibility to write the exam", f"A student can write the end-semester exam of a course only if the attendance in that course is at least {MIN_ATT}% or the shortage has been condoned. The student must also have registered for the exam and cleared the exam fee. The hall ticket is issued only to eligible students."),
 ("Exam schedule and timings", "The Internal Assessment 2 and the end-semester timetable are published by the Controller of Examinations at least two weeks before the exams. Forenoon sessions of the internal assessment run from 10:00 to 11:30 and afternoon sessions from 14:00 to 15:30. End-semester theory examinations run from 09:30 to 12:30. Students must be in the hall fifteen minutes before the start."),
 ("Practical examinations", "End-semester practical examinations are held before the theory examinations. A student must have completed all experiments of the laboratory course, with a record notebook certified by the faculty, to appear in the practical exam. Practical exams are also marked out of 100 using the same internal and external split."),
 ("What to carry to the hall", "Students must carry the hall ticket and the college identity card. Mobile phones, smart watches and any written material are not allowed in the hall. A student without a hall ticket may write the exam only after the Controller of Examinations gives written permission."),
 ("Malpractice", "Copying, carrying unauthorised material, impersonation or helping another student are treated as malpractice. A student caught in malpractice is reported to the malpractice committee, and the answer script of that course is cancelled. The committee can additionally cancel the results of the whole semester for serious cases."),
 ("Revaluation", "A student can apply for revaluation of an end-semester answer script within seven days of the result publication. Revaluation is allowed for theory courses only, and the revised marks replace the original marks even if they are lower. Internal marks cannot be revalued."),
]))

D.append(("internal_assessment_policy", "Internal Assessment Policy", "Examinations",
 "How the 40 internal marks are earned and what happens when an assessment is missed.", [
 ("Components of internal marks", f"The {INT_MAX} internal marks of a course are earned through two internal assessment tests, assignments or quizzes, and class participation. The faculty announces the exact split in the first week of the semester. Laboratory courses award internal marks for experiments, the record notebook and a model test."),
 ("Internal assessment tests", "Two internal assessment tests are held in every semester. Internal Assessment 1 is held around the middle of the semester and Internal Assessment 2 shortly before the end-semester examinations. Both tests are compulsory and are written in the college examination hall."),
 ("Missed assessments", "A student who misses an internal assessment because of illness or an approved college event may apply for a make-up test within three working days of the original test. The application needs a medical certificate or an on-duty letter. At most one make-up test is allowed per course in a semester."),
 ("Carry-forward of internal marks", "Internal marks of a course are carried forward to arrear attempts of the same course. A student who fails a course is not required to repeat the internal assessments, unless the student was detained for shortage of attendance."),
 ("Publication of internal marks", "Internal marks are displayed in the student portal before the end-semester exams. Students must report errors to the course faculty within three working days. Once the marks are sent to the Controller of Examinations, they are final."),
]))

D.append(("grading_and_cgpa_policy", "Grading and CGPA Policy", "Grading",
 "Grade scale, grade points, SGPA and CGPA calculation.", [
 ("Grade scale", "Grades are given from the total marks out of 100. O is 91 to 100 with grade point 10. A+ is 81 to 90 with grade point 9. A is 71 to 80 with grade point 8. B+ is 61 to 70 with grade point 7. B is 56 to 60 with grade point 6. C is 50 to 55 with grade point 5. U is a fail with grade point 0."),
 ("Grade U", f"Grade U means the student did not pass the course. A student receives U when the total is below {PASS_TOTAL} marks or when the end-semester marks are below {PASS_EXT} out of {EXT_MAX}, even if the total is {PASS_TOTAL} or more. A course with grade U earns no credits and no grade points."),
 ("SGPA", "The Semester Grade Point Average is the sum of credits multiplied by grade points of the passed courses of a semester, divided by the total credits of those passed courses. Courses with grade U are left out of the calculation. SGPA is reported to two decimal places."),
 ("CGPA", "The Cumulative Grade Point Average is the sum of credits multiplied by grade points of all passed courses, divided by the total credits of those passed courses. For a course that was attempted more than once, only the latest passing attempt is used. Courses that are still failed are excluded until they are cleared, so clearing an arrear can change the CGPA. CGPA is reported to two decimal places."),
 ("Credits", "Each course carries a fixed number of credits, usually from one to four. Theory courses of three or four credits carry the most weight, and laboratory courses carry two credits. Credits are earned only when the course is passed."),
 ("Class award", "A graduating student with CGPA of 8.5 and above, no history of arrears and completion within the regular four years is awarded First Class with Distinction. CGPA of 6.5 and above with all courses passed is First Class. All other passing students receive Second Class."),
]))

D.append(("arrear_policy", "Arrear Policy", "Examinations",
 "What an arrear is, how and when to clear it, and how it counts.", [
 ("Definition", "An arrear is a course in which the student has not yet passed. A current arrear is a course whose latest attempt is a fail. A history of arrears is the number of courses the student has failed at least once, including those cleared later."),
 ("Clearing arrears", f"A failed course can be attempted at most {MAX_ATTEMPTS} times in total, one regular attempt and two arrear attempts. Arrear exams are held along with the regular end-semester exams of every semester. The student registers for arrear courses in the same exam registration. A student who fails to clear the course within these attempts must apply to the Controller of Examinations for special permission."),
 ("Marks in arrear attempts", "The internal marks earned in the regular attempt are carried forward. Only the end-semester examination is written again. The latest result replaces the earlier result for CGPA, and the earlier failed attempt stays in the record for the history of arrears."),
 ("Arrears and promotion", "Students are promoted to the next semester irrespective of arrears. All arrears must be cleared before the final semester results are declared. A student who fails to clear an arrear within the allowed attempts must apply to the Controller of Examinations for special permission."),
 ("Arrears and placement", "Companies often restrict the number of current arrears and the number of history of arrears. These are two different limits. A student with no current arrears may still have a history of arrears, and many companies count both."),
 ("Fees", "A fee is charged per arrear course at the time of exam registration. The fee amount is announced by the Controller of Examinations every year in the exam notification."),
]))   

D.append(("placement_policy", "Placement Policy", "Placement",
 "Placement registration, categories, offers and conduct.", [
 ("Who can register", "Students of the final-year batch can register with the placement cell. A student must register in the placement portal before a company's registration deadline to attend its drive. Students who do not wish to take part in campus placement can opt out in writing."),
 ("Eligibility criteria", "Every company announces its own criteria, which can include the minimum CGPA, 10th and 12th percentage, the maximum number of current arrears and of history of arrears, the maximum education gap, the minimum attendance and the allowed branches. A student must meet all of the criteria of a role to apply. The placement cell does not relax the criteria of a company."),
 ("Company categories", "Companies are grouped into four categories by the salary offered. The categories from lowest to highest are Mass, Regular, Dream and Super Dream. The category of a company is shown in the placement portal for each role."),
 ("Number of offers", "A student can hold at most two offers during campus placement. A student who already holds an offer can attend a later drive only if that company belongs to a strictly higher category than the offer already held. The higher offer is the one the student accepts."),
 ("Skill requirements", "Roles list required skills with a minimum level of 1 for basic, 2 for working and 3 for strong. A student's skills come from coursework, certifications, projects, internships and hackathons. The placement cell may shortlist students for a role only if the required skills are met."),
 ("Preparation and training", "Placement training sessions on aptitude, soft skills and technical interviews are part of the weekly timetable from the fifth semester. Attendance in these sessions is counted like attendance in a course. Mock interviews are conducted before major drives."),
 ("Conduct in drives", "Students must be punctual, dress formally and carry their identity card to every drive. A student who registers for a drive and stays absent without a valid reason may be barred from the next drive. Providing false information to a company is a serious offence that can lead to cancellation of placement registration."),
 ("Offer letters", "Offers are reported to the placement cell within two working days of receiving them. The placement cell keeps a record of the company, role, category and salary of each offer. Students must not leave a job once accepted without informing the placement cell."),
]))

D.append(("academic_calendar_and_timetable", "Academic Calendar and Timetable", "Academic",
 "Working hours, periods and semester structure.", [
 ("Class periods", "Every working day has eight periods of 50 minutes each. The periods run from 09:00 to 09:50, 09:50 to 10:40, 10:55 to 11:45, 11:45 to 12:35, 13:25 to 14:15, 14:15 to 15:05, 15:15 to 16:05 and 16:05 to 16:55. Breaks are given after the second period, after the fourth period and after the sixth period."),
 ("Working days", "Classes are held from Monday to Friday. Laboratory courses use three consecutive periods in one block. The last period on Wednesday is for sports and club activities, and the last period on Friday is the mentoring hour."),
 ("Semesters", "The four-year programme has eight semesters. Odd semesters run from June to November and end with the Nov/Dec examinations. Even semesters run from January to April and end with the Apr/May examinations."),
 ("Current semester by batch", "The batch is the year of graduation. Students in the 2027 batch are in semester 7, the 2028 batch in semester 5 and the 2029 batch in semester 3 during the current odd semester of 2026-27."),
 ("Mentoring", "Every student is assigned a faculty mentor who meets the group in the mentoring hour. Mentors review attendance, internal marks and arrears with the student. Students in trouble with attendance or arrears must meet the mentor early in the semester."),
]))

D.append(("project_and_internship_policy", "Project and Internship Policy", "Academic",
 "Mini project, project phases, internships and industrial training.", [
 ("Mini project", "The mini project is done in the sixth semester as a two-credit course. It is done in teams of up to four students under a faculty guide. It is assessed through reviews and a viva-voce."),
 ("Final-year project", "The final-year project has two phases. Project Phase I is a three-credit course in the seventh semester and Project Phase II is done in the eighth semester. Students must show working progress at each review."),
 ("Internships", "Students may do internships during the vacations after the fourth and sixth semesters. An internship must be approved by the Head of the Department before it starts. A completion certificate must be submitted to the department after the internship."),
 ("Internship with placement offer", "Some companies offer an internship with a pre-placement offer. The stipend is paid by the company during the internship. Conversion to a full-time role depends on the performance of the student."),
 ("Evidence for skills", "Projects, internships and certifications are recorded as evidence of skills in the student record. A skill with evidence can be used to match a student to the skills required by a placement role."),
]))

D.append(("leave_and_condonation_rules", "Leave and Condonation Rules", "Attendance",
 "Leave application and how to apply for condonation of an attendance shortage.", [
 ("Applying for leave", "Students apply for leave through the class advisor. A leave of more than two days needs the permission of the Head of the Department. Parents must be informed of leave of more than three days."),
 ("Condonation process", f"A student with attendance between {COND_FLOOR}% and below {MIN_ATT}% in a course submits a condonation request with the supporting documents to the class advisor. The class advisor forwards the request to the Head of the Department, who forwards the approved list to the Controller of Examinations. Requests submitted after the exam registration closes are not accepted."),
 ("Supporting documents", "A medical certificate, an on-duty letter or a family emergency letter signed by the parent can be submitted. Documents must show the dates of absence. Documents that are not genuine are treated as a disciplinary matter."),
 ("Condonation limit", f"Condonation can be given only once per course. Attendance below {COND_FLOOR}% cannot be condoned by the department. The student is detained in that course and repeats it in a later semester."),
]))

D.append(("code_of_conduct", "Student Code of Conduct", "Conduct",
 "Rules of behaviour, dress code and disciplinary action.", [
 ("General conduct", "Students must behave respectfully with faculty, staff and fellow students. Ragging in any form is strictly prohibited and is punishable under the law. Students must carry the identity card on the campus at all times."),
 ("Dress code", "Students wear formal or semi-formal clothes on regular days, and a college uniform on the days announced by the department. Students attending placement drives wear formal clothes. Students not in proper dress may be sent back from the class."),
 ("Mobile phones and devices", "Mobile phones must be silent in classrooms and are not allowed in examination halls. Students must not record faculty or fellow students without permission. Misuse of the college network is a disciplinary offence."),
 ("Disciplinary action", "Violations of the code of conduct are handled by the disciplinary committee. Actions range from a warning to suspension and, for serious cases, removal from the college. The student gets an opportunity to explain before action is taken."),
 ("Grievances", "A student with a complaint about marks, attendance or conduct first speaks to the class advisor, then to the Head of the Department, and then to the Principal. A written grievance receives a reply within ten working days."),
]))

D.append(("library_and_facilities_rules", "Library and Facilities Rules", "Facilities",
 "Library borrowing, laboratory and campus facility rules.", [
 ("Library borrowing", "Students can borrow up to four books at a time for fourteen days. The loan can be renewed once if no other student has reserved the book. A fine is charged for each day a book is returned late."),
 ("Library hours", "The library is open from 08:30 to 18:00 on working days. The reading hall stays open until 20:00 during examination weeks. Students must keep silence and carry their identity card."),
 ("Laboratory use", "Students must wear lab coats and follow the safety instructions in every laboratory. Damage to equipment must be reported immediately, and the cost may be recovered from the student. Laboratory use outside class hours needs the permission of the faculty in charge."),
 ("Computer centre and wifi", "Students get a campus account at admission. The account is for academic use only and is protected by a password the student must not share. Downloading illegal or harmful content is prohibited."),
 ("Student identity and email", "Every student gets a student ID made of the admission year, the branch code and a serial number, for example 2023CSE001. The college email is the lower-case student ID followed by the student mail domain. The student ID is used to log in to the portal."),
]))

D.append(("scholarship_and_fee_policy", "Scholarship and Fee Policy", "Finance",
 "Fee payment, late fees and merit scholarship criteria.", [
 ("Fee payment", "Tuition and other fees are paid per semester before the announced due date. A late fee is charged after the due date. A student with unpaid dues will not receive the hall ticket for the end-semester examination."),
 ("Merit scholarship", "Students with a CGPA of 9.0 and above, no current arrears and attendance of at least 90% in the previous semester can apply for the merit scholarship. The scholarship is renewed every year after the results are checked. A student who gets an arrear or whose CGPA falls below the limit loses the scholarship for that year."),
 ("Government scholarships", "Students eligible for government scholarships must submit the documents to the scholarship office within the dates announced by the department. The college helps with the application, but the approval is decided by the government agency."),
 ("Refund", "Fees paid are not refunded after the semester starts, except as required by the regulations of the university. A student who leaves the college must clear all dues before the transfer certificate is issued."),
]))

FAQ = [
 ("What is the minimum attendance to write the exam?", f"You need at least {MIN_ATT}% attendance in each course. Between {COND_FLOOR}% and {MIN_ATT}% you can apply for condonation. Below {COND_FLOOR}% you are detained in that course."),
 ("What are the pass marks?", f"You must score at least {PASS_EXT} out of {EXT_MAX} in the end-semester exam and at least {PASS_TOTAL} out of 100 in total."),
 ("How is CGPA calculated?", "CGPA is the credit-weighted average of the grade points of your passed courses. Courses with grade U are left out until you clear them."),
 ("How many times can I attempt a failed course?", f"You can attempt a course {MAX_ATTEMPTS} times in total, one regular attempt and two arrear attempts."),
 ("Can I get a second job offer in campus placement?", "You can hold at most two offers. A second offer must come from a company in a higher category than the first."),
 ("What is the difference between current arrears and history of arrears?", "Current arrears are courses you have not yet cleared. History of arrears counts every course you ever failed, even if you cleared it later."),
 ("How do I apply for revaluation?", "Apply within seven days of the result publication. Only theory courses can be revalued, and the revised mark replaces the original."),
 ("When are the class periods?", "There are eight periods a day from 09:00 to 16:55, Monday to Friday."),
 ("What is my student ID format?", "It is the admission year, the branch code and a serial number, for example 2023CSE001."),
 ("Which exams does an attendance shortage affect?", "It affects only the end-semester exam of the course in which attendance is short."),
]
D.append(("student_faq", "Student FAQ", "FAQ", "Short answers to common student questions, based on the policies above.",
          [(q, a) for q, a in FAQ]))


def split_sentences(text):
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", text) if s.strip()]


def make_children(text):
    """Group sentences into chunks of 2-4 sentences (a single short section stays one chunk)."""
    sents = split_sentences(text)
    if len(sents) <= 3:
        return [" ".join(sents)]
    chunks, i = [], 0
    while i < len(sents):
        n = 3 if len(sents) - i != 4 else 2
        if len(sents) - i - n == 1:
            n += 1
        chunks.append(" ".join(sents[i:i + n]))
        i += n
    return chunks


def main():
    out = os.path.join(HERE, "knowledge.db")
    if os.path.exists(out):
        os.remove(out)
    with open(os.path.join(HERE, "schema.sql"), "w", encoding="utf-8") as f:
        f.write(SCHEMA.strip() + "\n")
    db = sqlite3.connect(out)
    db.executescript(SCHEMA)
    n_par = n_chi = 0
    for doc_id, title, cat, summary, secs in D:
        db.execute("INSERT INTO documents VALUES (?,?,?,?,?,?,'synthetic-illustrative')",
                   (doc_id, title, cat, VERSION, EFFECTIVE, summary))
        for pos, (heading, text) in enumerate(secs, start=1):
            pid = f"policy:{doc_id}:sec{pos}"
            db.execute("INSERT INTO parents VALUES (?,?,?,?,?,?)", (pid, doc_id, str(pos), heading, text, pos))
            n_par += 1
            for seq, ch in enumerate(make_children(text), start=1):
                cur = db.execute("INSERT INTO children VALUES (?,?,?,?)", (f"{pid}#c{seq}", pid, seq, ch))
                db.execute("INSERT INTO children_fts(rowid, text, heading) VALUES (?,?,?)",
                           (cur.lastrowid, ch, heading))
                n_chi += 1
    db.commit()
    db.execute("INSERT INTO children_fts(children_fts) VALUES('optimize')")
    db.commit()
    print(f"Built {out}: {len(D)} documents, {n_par} sections (parents), {n_chi} chunks (children)")


if __name__ == "__main__":
    main()
