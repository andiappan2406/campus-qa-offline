# PS7 Local Database Question Answering

Ask questions in chat or through FastAPI. Academic records and placement criteria come from SQLite. Policy sections and placement documents are searched locally using BM25 and a FastEmbed/FAISS index when available. The final SQLite files also provide full-text search. A local GGUF model can select relevant source text. Every factual response includes evidence. When the evidence is insufficient, the API returns a refusal with an empty source list and zero confidence.

## First run on Linux

See the [technical handover](docs/Campus-QA-Handover.pdf). This source distribution generates synthetic databases locally. From the repository root with Python 3.13 and Node 22 installed, run:

```bash
python3.13 -m venv venv
venv/bin/python -m pip install -r requirements.txt
npm --prefix frontend ci
venv/bin/python -m scripts.build_demo
./run_all.sh
```

For hybrid search, prepare FastEmbed as described below and use `venv/bin/python -m scripts.build_demo --hybrid-index` on first setup. The default uses SQLite full-text search. The GGUF model is optional.

## Start with Docker

Generate the demo on the host first using the steps above. Install Docker with Compose v2 and run the following from the repository root.

```bash
docker compose up --build
```

The first build fetches public dependencies and model files. Open [Chat](http://localhost:3000), [FastAPI Swagger](http://localhost:9000/docs), or [Health](http://localhost:9000/api/v1/health). The Docker build packages the embedding model and a quantized Qwen2.5-1.5B-Instruct model. The two application containers have a combined 7 GiB memory limit. The Docker engine and browser also use host memory.

To move an already built copy to an offline machine with Docker and Compose installed:

```bash
docker save ps7-backend:local ps7-frontend:local -o ps7-images.tar
# On the offline machine, in the directory with docker-compose.yml:
docker load -i ps7-images.tar
docker compose up --no-build --pull never
```

The Compose ports bind to loopback and the password-hash volume persists across restarts. Copy `data/institutional/` to the offline machine alongside the Compose file.

## Demo accounts

Open [the chat](http://localhost:3000) and sign in with one of the bundled accounts.

| Role | Username | Password |
| --- | --- | --- |
| Student | `2023CSE001` | `p001` |
| Staff | `t001` | `pt001` |

Students enter the roll number from the linked database. The twelve synthetic demo accounts run from `2023CSE001` to `2023CSE012` and use `p` followed by their three-digit suffix. Staff accounts run from `t001` to `t010` and use `pt` followed by the three-digit suffix. Student sign-in binds the session to its roll number. Staff can browse policies and the placement catalogue. Signing out or restarting the backend ends the session.

To enable another roll number from the linked database, set its password at a local terminal:

```bash
venv/bin/python -m app.student_passwords ROLL_NUMBER
```

The command prompts for the password and stores its salted hash in `data/student_credentials.db`. The supplied student database remains read-only.

These predictable credentials are for the loopback sample demo. Use institution-managed identities and record permissions for private data. Setting `PS7_OPERATOR_PASSWORD` disables demo logins and enables HTTP Basic authentication as `operator` on the direct FastAPI interface. With that variable unset, the direct loopback API is available for sample integration tests.

## Start without Docker

Use Python 3.13 and Node.js 22. Set up dependencies and download model assets once while connected:

```bash
python3.13 -m venv venv
venv/bin/pip install -r requirements.txt
(cd frontend && npm ci)
venv/bin/python -c 'from fastembed import TextEmbedding; TextEmbedding(model_name="BAAI/bge-small-en-v1.5", threads=4)'
```

Download the [Qwen GGUF](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/blob/dd26da440ef0330c47919d1ecae0966d24022222/qwen2.5-1.5b-instruct-q4_k_m.gguf) and place it at `models/answer.gguf`, or export `LOCAL_GGUF_MODEL_PATH` with the path to a compatible local copy. Run `./run_all.sh`.

## API and checks

```bash
curl http://127.0.0.1:9000/api/v1/health
curl -H 'Content-Type: application/json' \
  -d '{"question":"What are the central library hours?","use_llm":true}' \
  http://127.0.0.1:9000/api/v1/ask
venv/bin/python -m unittest discover -s tests -p 'test_linked_databases.py'
venv/bin/python -m unittest discover -s tests -p 'test_demo_login.py'
```

The request requires only `question`. Sign in with the roll number before asking personal academic questions. Use `use_llm` to opt into local evidence selection. The required response fields are `answer`, `sources` with `record_id` and `snippet`, and `confidence`.

- [OpenAPI contract](openapi.yaml)
## Link the database handover

The app uses only `student.db`, `placement.db`, and `knowledge.db` from `data/institutional/`. Missing database files cause a 503 response. Docker Compose mounts the same directory read-only. To install from the ZIP on another checkout, first prepare the local embedding model using the setup steps above, then run:

```bash
venv/bin/python -m scripts.link_institutional_databases /path/to/Databases.zip
```

The importer preserves the three supplied SQLite databases and the handover files, checks cross-database references, and builds a separate local index of policy chunks and role documents. It requires a fresh destination. Read [DATABASES_HANDOVER.md](data/institutional/DATABASES_HANDOVER.md) for the data schemas, canonical citation IDs, and validator commands.

With the handover installed, `2023CSE001` / `p001` opens the first demo student. Student sessions can query their own results, course attendance, timetable, and placement records. For example, try **“Is my attendance enough for exams?”**, **“Tell me about ROL0001”**, and **“Am I eligible for ROL0001?”**. Role comparisons use the stored thresholds, branch, and required skill levels. The local staff accounts have access to policies and public placement information. The linked data is a synthetic November 2026 snapshot.

Historical tests that require legacy CSVs and SQLite snapshots are outside this demo.

## Update the active data

Run these commands from the repository root on the machine that holds the bundle. Use a fresh SQLite export with the handover schema or a complete handover ZIP.

```bash
# Replace one database. The other two carry forward from the active revision.
venv/bin/python -m scripts.update_institutional_databases apply --student /path/to/student.db

# Replace the full handover.
venv/bin/python -m scripts.update_institutional_databases apply --archive /path/to/Databases.zip

# See the active revision and saved revisions. Switch back to the original handover.
venv/bin/python -m scripts.update_institutional_databases status
venv/bin/python -m scripts.update_institutional_databases activate base
```

Use `--placement` or `--knowledge` to replace those databases. Combine file options in one command when related tables change together. Use `activate REVISION_ID` to switch to a saved update. For a custom bundle directory, set `PS7_DATABASE_BUNDLE` for both the backend and updater, or pass `--bundle /path/to/bundle` before the updater subcommand.

The updater validates the staged SQLite files, cross-database references, and student context before activating them. A failed validation leaves the active revision in service. New requests use the activated revision without a backend restart. The app keeps earlier snapshots for rollback. Updates to placement or policy data rebuild SQLite full-text search. Add `--hybrid-index` after `apply` to also rebuild semantic search using the installed embedding model.

Try **“How many placement roles have a minimum CGPA below 7?”** or **“List 5 companies”** to query the active data without the local answer model. A signed-in student can also ask **“What are my highest internal marks in semester 1?”**.

## Indexed student context

The app builds a separate SQLite snapshot under `data/context/` from the three final handover files. It joins each roll number to semester summaries, current courses and attendance, placement skills and offers. Role requirements and policy sections are stored once and referenced by their original IDs. Historical detail and public policy search continue to read the authoritative handover. Ask “Show my student profile” for a combined view.

The app opens the context read-only and rebuilds it when the handover changes. It does not send the full profile to the local model. The model receives query field names and the question, while validated SQLite lookups retrieve the specific records and citations. Set `PS7_CONTEXT_DIRECTORY` to change the writable directory for the derived file.

### Profile cards

The demo builds profile.db in the active revision alongside the three source files. The updater also builds placement_context.json from public role and branch data. Include the matching profile.db in a complete ZIP to refresh the optional profile data.
