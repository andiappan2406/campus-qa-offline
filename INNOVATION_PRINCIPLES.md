# AMYPO System Innovation & Clear Working Principles

The **AMYPO Local Neuro-Symbolic Hybrid Question-Answering System** operates on five foundational, mathematically verifiable working principles designed to eliminate hallucinations, guarantee institutional confidentiality, and deliver deterministic multi-agent problem solving.

---

## The 5 Core Working Principles

```mermaid
flowchart TD
    UserQuery["User Natural Query"] --> P1["Principle 1: Neuro-Symbolic Cognitive Synergy"]
    P1 --> AgentSupervisor["Agent Coordinator Supervisor"]
    
    subgraph MultiAgentFrame ["Principle 5: Autonomous Multi-Agent Frame"]
        AgentSupervisor --> SQLAgent["SQL Relational Specialist"]
        AgentSupervisor --> PolicyAgent["Neural Policy Researcher"]
        AgentSupervisor --> PlacementAgent["Talent & Placement Advisor"]
        AgentSupervisor --> AuditorAgent["Grounding & Security Auditor"]
    end
    
    SQLAgent --> P2["Principle 2: Dual-Dialect Offload Planning\n(PostgreSQL Cloud + SQLite Edge)"]
    PolicyAgent --> P3["Principle 3: Hard Grounding & Cryptographic Citation"]
    PlacementAgent --> P4["Principle 4: Anti-Random Talent & Placement Vectoring"]
    AuditorAgent --> VerifiedResponse["Verified Auditable Response"]
```

---

### Principle 1: Neuro-Symbolic Cognitive Synergy (Zero-Hallucination Routing)
- **Axiom**: *Deterministic linguistic grammar must always precede probabilistic language model inference.*
- **Mechanism**:
  - High-speed pre-compiled spaCy Part-of-Speech (POS) and dependency tree analysis acts as a sub-1.5ms symbolic gatekeeper (>750 queries/sec).
  - Explicit grammatical rules classify personal queries, entity boundaries, and operational domains without GPU overhead.
  - A local Small Language Model (SLM) is invoked strictly for ambiguous semantic boundaries and hybrid synthesis, maintaining zero external cloud token exposure.

### Principle 2: Deterministic Dual-Dialect Offload Planning
- **Axiom**: *Database offloading must be deterministic, fault-tolerant, and ordered by data criticality.*
- **Mechanism**:
  - Live connection pooling to cloud **Supabase PostgreSQL 17** with instantaneous failover to local zero-config **SQLite 3**.
  - Dynamic parameter mapping (`%s` in PostgreSQL <-> `?` in SQLite) guarantees identical query results across engines.
  - Strict context offload priority hierarchy:
    `CRITICAL (Transactional Records)` $\to$ `HIGH (Official Policies)` $\to$ `MEDIUM (Curriculum)` $\to$ `LOW (Telemetry)`.

### Principle 3: Hard Grounding & Cryptographic Citation Traceability
- **Axiom**: *No statement is true unless it is directly traceable to an authoritative database record or vector citation.*
- **Mechanism**:
  - Hybrid reciprocal rank fusion (BM25 lexical search + FastEmbed L2-normalized FAISS IndexFlatIP cosine similarity).
  - Explicit confidence threshold gate (`CONFIDENCE_THRESHOLD >= 0.28`). Factual queries failing threshold validation receive an honest, polite refusal rather than speculative generation.
  - Meta Llama Guard & OWASP LLM01 compliance shields the cognitive layer from adversarial jailbreaks, SQL injections, and prompt manipulation.

### Principle 4: Anti-Random Talent & Placement Vectoring
- **Axiom**: *Recruitment screening and role recommendation must replace stochastic sorting with transparent mathematical equity.*
- **Mechanism**:
  - Deterministic evaluation formula:
    $$\text{Match Score} = (0.60 \times \text{Skill Fit}) + (0.25 \times \text{CGPA Merit}) + (0.15 \times \text{Attendance Compliance})$$
  - Automated skill-gap diagnostics pinpoint exact missing technical competencies and provide verifiable course improvement pathways.
  - Integrated technical assessment engine with verified quiz mastery badges linked directly into student skill profiles.

### Principle 5: Autonomous Multi-Agent Collaborative Frame
- **Axiom**: *Complex institutional queries require decomposed multi-agent deliberation with transparent thought and reflection loops.*
- **Mechanism**:
  - **Coordinator Supervisor**: Analyzes requests, generates structured goal plans, and delegates to specialist agents.
  - **SQL Relational Specialist**: Interacts with transactional student/faculty schemas with parameterized safety.
  - **Neural Policy Researcher**: Searches and extracts official institutional handbook documentation.
  - **Talent & Placement Advisor**: Computes job eligibility, candidate rankings, and career recommendations.
  - **Grounding & Security Auditor**: Performs post-synthesis verification, verifies claim-to-evidence faithfulness, and issues audit codes.

---

## Active Agent Registry

| Agent Name | Primary Specialty | Tools Equipped | Target Data Plane |
|---|---|---|---|
| **Coordinator Supervisor** | Planning, intent decomposition, and response synthesis | `plan_task`, `route_intent`, `synthesize_response` | Orchestration Layer |
| **SQL Relational Specialist** | Transactional queries for student & staff records | `query_personal_sql`, `inspect_table_schema` | PostgreSQL / SQLite |
| **Neural Policy Researcher** | Official institutional rules, library timings, hostel guidelines | `retrieve_policy_documents`, `rerank_passages` | FAISS + BM25 Hybrid Store |
| **Talent & Placement Advisor** | Deterministic recruiter matching and skill gap roadmaps | `match_students_for_opening`, `suggest_roles_for_student` | Placement & Skill Matrix |
| **Grounding & Security Auditor** | OWASP LLM01 screening, hallucination gate, audit trails | `audit_security_guardrails`, `verify_grounding_faithfulness` | Guardrails & Cosine Gate |

---

## Verification & API Endpoints

- **`GET /api/v1/agent/principles`**: Returns JSON schema of all 5 innovation principles.
- **`GET /api/v1/agent/framework`**: Returns active agent registry and tool metadata.
- **`POST /api/v1/agent/ask`**: Direct multi-agent cognitive loop execution with full step trace.
- **`POST /api/v1/ask`**: Unified endpoint returning answers, citations, and agentic trace telemetry.
