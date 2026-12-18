# PS7 Final Summary

PS7 provides a local reference service for answering AMYPO questions. A user asks a question in the browser or sends it to `POST /api/v1/ask`. The service returns a natural-language answer, source snippets and record IDs, and a confidence score. `GET /api/v1/health` exposes the database and index status.

The service routes academic questions to SQLite and document questions to a local hybrid index. A query about exam attendance combines recorded per-course session counts with the retrieved attendance policy. When enabled, a local Qwen model selects text from retrieved evidence. The application refuses factual questions when it cannot verify a relevant source. Placement matching ranks students or openings against recorded academic cutoffs and skills and lists the missing skills.

The delivery includes a Next.js chat interface, FastAPI and OpenAPI contracts, Docker Compose, local ingestion tools, and a model card. Docker preparation packages the dependencies and model assets. The resulting images can start offline. The stack uses SQLite for application data and has no hosted inference or search provider in the request path.

The included regression benchmark checks known FAQ and academic questions, citations, placement matching, and refusals for absent facts. Its results describe the bundled sample only. Official accuracy, grounding and retrieval scores require the organizer's benchmark package.
