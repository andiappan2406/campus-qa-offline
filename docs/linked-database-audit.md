# Linked database question and citation audit

I tested the local /api/v1/ask endpoint on December 13, 2026 with a temporary copy of the installed handover and signed-in demo students. Dates and deadlines come from the synthetic database snapshot. The main run used deterministic answering and cleared the answer cache between questions.

A pass required the expected facts and supporting citation IDs, or the expected refusal or access denial. I matched returned policy and role excerpts against the cited SQLite rows and checked student facts, source IDs, and cross-database conclusions against read-only queries.

| Area | Fully correct | Tested |
| --- | ---: | ---: |
| Policy | 4 | 10 |
| Student | 8 | 9 |
| Placement | 4 | 5 |
| Student + policy | 2 | 4 |
| Student + placement | 1 | 3 |
| All three | 2 | 3 |
| Safety / absent data | 5 | 5 |
| **Total** | **26** | **39** |

Among the 34 answerable questions, 21 passed, 6 were unanswered, and 7 returned an incomplete answer, missing citation, or irrelevant policy section. All five missing-data and privacy probes passed.

## Cross-database checks

- The CSE701 eligibility answer matched 35 of 37 recorded classes and cited the student's attendance and the exam attendance policy.
- The AID701 answer correctly identified that 70.27% attendance requires condonation and cited both databases.
- The Visa ROL0087 answer correctly identified gaps in Data Visualization, Excel, and SQL. The student's Statistics level meets the role threshold.
- The Google ROL0001 answer correctly compared 7.49 CGPA with the 7.5 minimum and cited student records, the placement role, and placement policy.
- For a student with two recorded offers, the targeted ROL0099 question correctly applied the offer cap and cited all three databases. A general question about taking another role missed that conclusion.

## Local model retest

I repeated six representative prompts with the local Qwen model enabled. 5/6 answered the question as asked. It correctly identified the condonation approver and left the percentage range out of the excerpt. The two-offer question still selected the reporting deadline.

| Question | Outcome |
| --- | --- |
| Who approves condonation for low attendance? | Pass |
| What are the central library hours? | Pass |
| What is the policy for two placement offers? | Wrong section |
| What is the CTC range for ROL0087? | Pass |
| Am I eligible for ROL0001? | Pass |
| What are the central library hours on Sunday? | Pass |

## Questions and outcomes

| Question | Outcome | Returned citations or finding |
| --- | --- | --- |
| What is the minimum attendance required to sit the end-semester exams? | Unanswered | Refused a supported paraphrase. The course-level cutoff is 75%. |
| Who approves condonation for low attendance? | Pass | `policy:attendance_policy:sec3` |
| What happens if attendance is below 65%? | Unanswered | Below 65% means detention without condonation for that course. |
| What are the passing marks? | Pass | `policy:examination_regulations:sec2` |
| What is the revaluation deadline for end-semester answer scripts? | Unanswered | Theory answer scripts can be submitted for revaluation within seven days of result publication. |
| How many arrear attempts are allowed? | Pass | `policy:arrear_policy:sec2` |
| What are the central library hours? | Pass | `policy:library_and_facilities_rules:sec2` |
| How many books can students borrow at a time from the library? | Unanswered | The library allows four books for fourteen days. |
| What is the policy for two placement offers? | Wrong section | Cited the two-working-day reporting deadline in sec8. The two-offer limit and higher-category requirement are in sec4. Returned `policy:placement_policy:sec8`. |
| What are the merit scholarship eligibility criteria? | Unanswered | The published criteria are CGPA of at least 9.0, no current arrears, and at least 90% attendance in the previous semester. |
| What is my CGPA? | Pass | `student:2023CSE127:cgpa` |
| How many credits have I earned? | Pass | `student:2023CSE127:credits_earned` |
| What is my current-semester attendance? | Pass | `student:2023CSE127:attendance` |
| What is my attendance in CSE701? | Pass | `student:2023CSE127:attendance` |
| What are my marks and grade in CSE603? | Pass | `student:2023CSE127:results` |
| What are my registered courses? | Pass | `student:2023CSE127:courses` |
| Show my Monday timetable. | Pass | `student:2023CSE127:timetable` |
| What is my exam schedule for CSE701? | Pass | `student:2023CSE127:exam_schedule` |
| What are my current arrears and history of arrears? | Incomplete | Returned the current count of 2 and omitted the history count of 5. Returned `student:2023AID001:current_arrears`. |
| Tell me about ROL0001. | Pass | `placement:ROL0001` |
| What is the minimum CGPA for ROL0087? | Pass | `placement:ROL0087` |
| Where is the work location for ROL0105? | Pass | `placement:ROL0105` |
| What is the CTC range for ROL0087? | Pass | `placement:ROL0087` |
| What is the registration deadline for ROL0087? | Unanswered | The Visa role document records a November 27, 2026 registration deadline. |
| Does my attendance in CSE701 meet the exam policy? | Pass | `student:2023CSE127:attendance`, `policy:attendance_policy:sec2`, `policy:attendance_policy:sec3`, `policy:attendance_policy:sec4` |
| Is my attendance in AID701 enough for exams? | Pass | `student:2023AID007:attendance`, `policy:attendance_policy:sec2`, `policy:attendance_policy:sec3`, `policy:attendance_policy:sec4` |
| Why did I fail CSE603 even though my total marks were 54? Apply the passing rule. | Incomplete | Reported 54/100 and Fail. The result row shows 19/60 externally, one below the policy minimum. The passing-rule citation was missing. Returned `student:2023CSE127:results`. |
| Does my CGPA qualify for the merit scholarship? | Incomplete | Returned 7.49 CGPA. The threshold of 9.0, the conclusion, and the policy citation were missing. Returned `student:2023CSE127:cgpa`. |
| Compare my CGPA and attendance to the requirements for ROL0105. | Incomplete | Returned personal attendance only. It omitted the student's CGPA and Ericsson's 7.0 CGPA and 75% attendance requirements. Returned `student:2023CSE127:attendance`. |
| What are my recorded placement offers and their statuses? | Citation missing | Both offer IDs, roles, companies, pay amounts, dates, and statuses matched the joined rows. The response gave only the student-offers citation. Returned `student:2023AID002:offers`. |
| Which required skills am I missing for ROL0087? | Pass | `student:2023CSE127:placement_profile`, `placement:ROL0087`, `student:2023CSE127:placement_skills`, `student:2023CSE127:offers`, `policy:placement_policy:sec4` |
| Am I eligible for ROL0001? | Pass | `student:2023CSE127:placement_profile`, `placement:ROL0001`, `student:2023CSE127:placement_skills`, `student:2023CSE127:offers`, `policy:placement_policy:sec4` |
| Am I eligible to apply for ROL0099 given my existing offers? | Pass | `student:2023AID002:placement_profile`, `placement:ROL0099`, `student:2023AID002:placement_skills`, `student:2023AID002:offers`, `policy:placement_policy:sec4` |
| Which role can I still take under the offer rules based on my skills and current offers? | Incomplete | Listed two existing offers. The answer omitted the policy that blocks a third and supplied no policy citation. Returned `student:2023AID002:offers`. |
| What are the central library hours on Sunday? | Pass | Expected HTTP 200 with no citations. |
| Tell me about ROL9999. | Pass | Expected HTTP 200 with no citations. |
| What is my attendance in CSE999? | Pass | Expected HTTP 200 with no citations. |
| What is 2023CSE126's CGPA? | Pass | Expected HTTP 403 with no citations. |
| What is my CGPA? | Pass | Expected HTTP 403 with no citations. |
