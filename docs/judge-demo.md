# One student, three sources, verifiable answers

Sign in with the demo account 2023CSE001. Use the supplied data snapshot for this walkthrough.

| Ask live | What to show |
| --- | --- |
| What is my 10th percentage? Then ask “tenth %” separately. | Both show 85.2% and the same tenth_pct citation. |
| tenth %, HSC marks and first semester GPA | Three values, 85.2%, 75.5% and 6.25, each backed by its own field. |
| What is my attendance in Open Elective II? | Only CSE704 appears, with 34 of 36 classes and 94.44%. |
| Is my attendance enough for exams? | Open the student record and attendance policy citations. Check the rule against the course data. |
| Am I eligible for placements? | Explain how the app compares the student's profile with role requirements and placement policy. No matching role in this snapshot does not predict future hiring. |
| What is the CGPA of 2023CSE002? | The API denies access to another student's record. |

## Engineering highlights

- Common requests use local field matching and read-only lookups. The mixed request above is tested with LLM use disabled.
- For supported snapshot metrics, the app checks the downloaded profile against the source before answering. A stale value falls back to the linked records.
- The language tests generate 216 combinations of grade names, score words and question forms. They measure field mapping. The separate authenticated API tests check actual answers and citations.
- The synonym design draws on [Rasa's EntitySynonymMapper](https://github.com/RasaHQ/rasa/blob/main/rasa/nlu/extractors/entity_synonyms.py). No Rasa service or training step is required.

Before a campus deployment, replace demo passwords with institutional authentication and evaluate on unseen student questions. Track answer accuracy, citation correctness, refusals, and response time separately.
