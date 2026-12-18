"""
Student Quiz & Assessment Engine for AMYPO Institute of Technology & Science.
Provides verified, zero-hallucination questions across core curriculum
courses (DBMS, Operating Systems, Algorithms, Computer Networks, AI/ML, Cloud/DevOps, Full Stack Web, Embedded Systems)
with immediate score calculation, comprehensive explanations, and student talent evaluation.
"""

import json
import os
import sqlite3
import time
from typing import Any, Dict, List, Optional, Tuple

from app.db_manager import db_manager

# ══════════════════════════════════════════════════════════════════════════════
# Verified Question Bank (Categorized by Subject / Tech Stack)
# ══════════════════════════════════════════════════════════════════════════════

VERIFIED_QUIZ_BANK: Dict[str, Dict[str, Any]] = {
    "dbms": {
        "title": "Database Management Systems & SQL",
        "category": "Core Computer Science",
        "course_code": "CS501",
        "description": "Relational calculus, normalization forms (1NF to BCNF), indexing (B+ Trees), ACID transactions, and concurrency control.",
        "questions": [
            {
                "id": "dbms_q1",
                "question": "Which normal form strictly eliminates transitive functional dependencies for non-prime attributes?",
                "options": [
                    "First Normal Form (1NF)",
                    "Second Normal Form (2NF)",
                    "Third Normal Form (3NF)",
                    "Boyce-Codd Normal Form (BCNF)"
                ],
                "correct_index": 2,
                "explanation": "3NF requires a relation to be in 2NF with no non-prime attribute transitively dependent on the candidate key (if X -> A, then X is a superkey or A is a prime attribute)."
            },
            {
                "id": "dbms_q2",
                "question": "What is the primary architectural advantage of B+ Trees over standard B-Trees in database index storage engines?",
                "options": [
                    "B+ Trees have fewer nodes and faster compilation",
                    "All data records/pointers reside exclusively in the leaf nodes, which are linked for fast range scans",
                    "B+ Trees eliminate the need for write locks",
                    "B+ Trees consume zero secondary disk space"
                ],
                "correct_index": 1,
                "explanation": "In a B+ Tree, internal nodes store only routing keys, while all actual data pointers/records are at the leaf level, linked sequentially for high-throughput range scans and predictable lookup depth."
            },
            {
                "id": "dbms_q3",
                "question": "In transaction processing, the 'I' in ACID properties ensures which of the following guarantees?",
                "options": [
                    "Instantaneous completion across distributed nodes",
                    "Integrity constraints are never checked",
                    "Concurrent execution of transactions results in a system state as if they were executed serially (Isolation)",
                    "Immutable ledger recording on write"
                ],
                "correct_index": 2,
                "explanation": "Isolation guarantees that concurrently running transactions do not interfere with each other, preventing dirty reads, non-repeatable reads, and phantom phenomena."
            },
            {
                "id": "dbms_q4",
                "question": "Which SQL clause is executed FIRST in the standard relational logical query processing lifecycle?",
                "options": [
                    "SELECT",
                    "WHERE",
                    "FROM",
                    "HAVING"
                ],
                "correct_index": 2,
                "explanation": "Logical query execution order starts with FROM (including JOINs), followed by WHERE, GROUP BY, HAVING, SELECT, and finally ORDER BY / LIMIT."
            },
            {
                "id": "dbms_q5",
                "question": "Under Two-Phase Locking (2PL), once a transaction releases its very first lock, which phase does it enter?",
                "options": [
                    "Growing Phase",
                    "Shrinking Phase",
                    "Commit Phase",
                    "Deadlock Resolution Phase"
                ],
                "correct_index": 1,
                "explanation": "In Strict or Basic 2PL, a transaction cannot acquire any new locks once it releases an existing lock; releasing a lock transitions it from Growing to Shrinking phase."
            }
        ]
    },
    "os": {
        "title": "Operating Systems & Systems Programming",
        "category": "Core Computer Science",
        "course_code": "CS502",
        "description": "Kernel architecture, process scheduling, virtual memory paging, synchronization primitives, and deadlock prevention.",
        "questions": [
            {
                "id": "os_q1",
                "question": "Which condition is NOT one of the four necessary Coffman conditions required for a system deadlock to occur?",
                "options": [
                    "Mutual Exclusion",
                    "Hold and Wait",
                    "Preemption Allowed",
                    "Circular Wait"
                ],
                "correct_index": 2,
                "explanation": "The four Coffman conditions are Mutual Exclusion, Hold and Wait, No Preemption, and Circular Wait. If preemption is allowed, deadlock cannot form."
            },
            {
                "id": "os_q2",
                "question": "In virtual memory management, what phenomenon is characterized by excessive paging activity where the system spends more time servicing page faults than executing instructions?",
                "options": [
                    "Belady's Anomaly",
                    "Thrashing",
                    "Internal Fragmentation",
                    "Starvation"
                ],
                "correct_index": 1,
                "explanation": "Thrashing occurs when the total working set of active processes exceeds available physical RAM frames, causing continuous high-latency disk paging."
            },
            {
                "id": "os_q3",
                "question": "What is the key functional difference between a binary semaphore and a mutex lock?",
                "options": [
                    "A mutex lock supports thread ownership (only the thread that acquired the lock can release it), whereas a semaphore does not enforce ownership",
                    "Semaphores only operate in user space",
                    "Mutex locks allow multiple concurrent threads to enter the critical section",
                    "There is no difference in modern POSIX kernels"
                ],
                "correct_index": 0,
                "explanation": "A mutex embodies ownership: only the thread that locked the mutex is permitted to unlock it. A semaphore is a signaling mechanism with no concept of ownership."
            },
            {
                "id": "os_q4",
                "question": "In Linux process management, what happens to a child process if its parent process terminates without calling wait() or waitpid()?",
                "options": [
                    "The child is immediately terminated by the kernel",
                    "The child becomes a zombie indefinitely",
                    "The child process is adopted by the init / systemd process (PID 1)",
                    "The child causes a kernel panic"
                ],
                "correct_index": 2,
                "explanation": "Orphaned child processes are immediately re-parented by the root ancestor process (PID 1, typically systemd or init), which reaps them when they exit."
            },
            {
                "id": "os_q5",
                "question": "Which CPU scheduling algorithm is mathematically proven to produce the minimal average waiting time for a given set of stationary processes?",
                "options": [
                    "First-Come, First-Served (FCFS)",
                    "Round Robin (RR)",
                    "Shortest Job First (SJF / Preemptive SRTF)",
                    "Multilevel Feedback Queue (MLFQ)"
                ],
                "correct_index": 2,
                "explanation": "Shortest Job First (SJF) is mathematically optimal because scheduling shorter jobs ahead moves them through the wait queue rapidly, minimizing cumulative latency."
            }
        ]
    },
    "algorithms": {
        "title": "Data Structures, Algorithms & System Design",
        "category": "Core Engineering & Competitive Coding",
        "course_code": "CS503",
        "description": "Time/space complexity analysis, graph algorithms (Dijkstra, Bellman-Ford), dynamic programming, and scalable architectural patterns.",
        "questions": [
            {
                "id": "algo_q1",
                "question": "What is the tight worst-case time complexity of finding the shortest path in a graph with V vertices and E non-negative edges using Dijkstra's algorithm with a Binary Min-Heap?",
                "options": [
                    "O(V^2)",
                    "O(E log V)",
                    "O(V + E)",
                    "O(V * E)"
                ],
                "correct_index": 1,
                "explanation": "Using a binary min-heap priority queue, extracting the minimum vertex takes O(log V) per vertex and decreasing key/inserting edges takes O(log V) per edge, yielding O((V + E) log V) = O(E log V)."
            },
            {
                "id": "algo_q2",
                "question": "In distributed system design, the CAP theorem states that a distributed data store can guarantee at most two out of which three properties?",
                "options": [
                    "Concurrency, Availability, Performance",
                    "Consistency, Availability, Partition Tolerance",
                    "Capacity, Authenticity, Persistence",
                    "Clustering, Alerting, Partitioning"
                ],
                "correct_index": 1,
                "explanation": "Eric Brewer's CAP theorem proves that in the presence of an inevitable network Partition (P), a distributed system must choose between Consistency (C) and Availability (A)."
            },
            {
                "id": "algo_q3",
                "question": "Which data structure provides amortized O(1) time complexity for find and union operations with path compression and rank heuristics?",
                "options": [
                    "Red-Black Tree",
                    "Disjoint Set Union (DSU / Union-Find)",
                    "Trie (Prefix Tree)",
                    "B-Tree"
                ],
                "correct_index": 1,
                "explanation": "With both path compression and union by rank, DSU operations run in O(α(N)) time, where α is the inverse Ackermann function, which is effectively constant (<= 4) for all physical values."
            },
            {
                "id": "algo_q4",
                "question": "In consistent hashing architectures, what mechanism is used to ensure even distribution of keys across heterogeneous cache servers?",
                "options": [
                    "Virtual nodes (v-nodes / replicas)",
                    "Round-robin DNS routing",
                    "Two-phase commit consensus",
                    "Bloom filter indexing"
                ],
                "correct_index": 0,
                "explanation": "Consistent hashing maps each physical node to multiple 'virtual nodes' around the hash ring. This prevents hotspotting and spreads partitions evenly across nodes."
            },
            {
                "id": "algo_q5",
                "question": "What is the optimal auxiliary space complexity of bottom-up iterative calculation for the N-th Fibonacci number?",
                "options": [
                    "O(N)",
                    "O(log N)",
                    "O(1)",
                    "O(N^2)"
                ],
                "correct_index": 2,
                "explanation": "By retaining only the previous two computed values (prev1 and prev2) in local scalar variables during iteration, the algorithm achieves O(1) space and O(N) time."
            }
        ]
    },
    "ai_ml": {
        "title": "Artificial Intelligence, Deep Learning & ML",
        "category": "Specialized Emerging Tech",
        "course_code": "AI301",
        "description": "Transformers, self-attention mechanics, loss functions, overfitting mitigation, embeddings, and RAG architectures.",
        "questions": [
            {
                "id": "aiml_q1",
                "question": "What is the computational complexity of the standard Scaled Dot-Product Self-Attention mechanism with respect to sequence length N?",
                "options": [
                    "O(N)",
                    "O(N log N)",
                    "O(N^2)",
                    "O(N^3)"
                ],
                "correct_index": 2,
                "explanation": "In standard Transformer attention, computing Query @ Key^T yields an N x N attention matrix for sequence length N, requiring O(N^2 * d) matrix operations."
            },
            {
                "id": "aiml_q2",
                "question": "Which regularization technique randomly sets a fraction of neuron activations to zero during training to prevent co-adaptation?",
                "options": [
                    "L1 Lasso Weight Decay",
                    "Dropout",
                    "Batch Normalization",
                    "Gradient Clipping"
                ],
                "correct_index": 1,
                "explanation": "Dropout (introduced by Srivastava et al.) randomly deactivates neuron outputs during forward passes with probability p, preventing feature co-adaptation."
            },
            {
                "id": "aiml_q3",
                "question": "In retrieval-augmented generation (RAG) pipelines, what mathematical metric is computed to find the nearest document embeddings when vectors are L2-normalized?",
                "options": [
                    "Euclidean distance squared",
                    "Dot Product (Inner Product), which equals Cosine Similarity",
                    "Manhattan distance (L1 norm)",
                    "Jaccard similarity index"
                ],
                "correct_index": 1,
                "explanation": "When vectors A and B are unit-normalized (||A|| = ||B|| = 1), their inner product A · B exactly equals their cosine similarity: cos(θ) = (A · B) / (||A|| ||B||)."
            },
            {
                "id": "aiml_q4",
                "question": "Which evaluation metric is most appropriate for a classification problem with extreme class imbalance (e.g., 99.8% negative vs 0.2% positive fraud cases)?",
                "options": [
                    "Raw Accuracy",
                    "Mean Absolute Error (MAE)",
                    "PR-AUC (Precision-Recall Area Under Curve) or F1-Score",
                    "R-Squared"
                ],
                "correct_index": 2,
                "explanation": "Accuracy is misleading with high class imbalance (predicting all negative gives 99.8% accuracy). PR-AUC or F1-score measures harmonic balance between precision and recall on the minority positive class."
            },
            {
                "id": "aiml_q5",
                "question": "What is the primary role of Positional Encodings in Transformer models?",
                "options": [
                    "To normalize gradients across layer boundaries",
                    "To inject sequence order information, since multi-head attention is permutation-equivariant",
                    "To reduce vocabulary size",
                    "To generate negative sampling vectors"
                ],
                "correct_index": 1,
                "explanation": "Self-attention operations process all token representations simultaneously without intrinsic sequential awareness; positional encodings explicitly supply token ordering."
            }
        ]
    },
    "web_dev": {
        "title": "Full Stack Web Development & Enterprise APIs",
        "category": "Corporate Placement Tech Stack",
        "course_code": "CS508",
        "description": "React lifecycle, TypeScript typing, Next.js routing, FastAPI async backends, RESTful standards, and caching.",
        "questions": [
            {
                "id": "web_q1",
                "question": "In React 18+, which hook is used to cache the result of an expensive calculation between re-renders?",
                "options": [
                    "useCallback",
                    "useMemo",
                    "useRef",
                    "useEffect"
                ],
                "correct_index": 1,
                "explanation": "useMemo caches the computed return value of a function across renders based on a dependency array, whereas useCallback caches the function definition itself."
            },
            {
                "id": "web_q2",
                "question": "What HTTP status code should a REST API return when a client request successfully creates a new resource?",
                "options": [
                    "200 OK",
                    "201 Created",
                    "204 No Content",
                    "302 Found"
                ],
                "correct_index": 1,
                "explanation": "HTTP 201 Created indicates that the request has succeeded and led to the creation of a new resource, typically accompanied by a Location header."
            },
            {
                "id": "web_q3",
                "question": "In asynchronous Python web frameworks like FastAPI and Starlette, what underlying event loop runtime enables high-concurrency non-blocking I/O?",
                "options": [
                    "WSGI with Apache mod_wsgi",
                    "asyncio / uvloop via ASGI",
                    "Celery Redis Task Queues",
                    "Gunicorn prefork multi-processing only"
                ],
                "correct_index": 1,
                "explanation": "FastAPI is built on ASGI (Asynchronous Server Gateway Interface) running on top of Python's asyncio event loop (often accelerated by uvloop), enabling non-blocking cooperative multitasking."
            },
            {
                "id": "web_q4",
                "question": "What security vulnerability is mitigated by setting the `HttpOnly` flag on authentication session cookies?",
                "options": [
                    "Cross-Site Request Forgery (CSRF)",
                    "Cross-Site Scripting (XSS) stealing cookie tokens via document.cookie",
                    "SQL Injection in backend queries",
                    "Distributed Denial of Service (DDoS)"
                ],
                "correct_index": 1,
                "explanation": "The HttpOnly flag forbids client-side JavaScript from accessing the cookie via `document.cookie`, preventing malicious injected XSS scripts from reading session tokens."
            },
            {
                "id": "web_q5",
                "question": "In TypeScript, what is the difference between `unknown` and `any` types?",
                "options": [
                    "`any` disables type checking completely, whereas `unknown` forces type narrowing/checking before performing operations",
                    "`unknown` can only hold string or null values",
                    "`any` is strictly evaluated at runtime while `unknown` is erased",
                    "They are identical aliases"
                ],
                "correct_index": 0,
                "explanation": "`unknown` is the type-safe counterpart of `any`. Any value can be assigned to `unknown`, but TypeScript requires type checks/guards before calling methods or accessing properties on it."
            }
        ]
    },
    "cloud_devops": {
        "title": "Cloud Architecture, Docker & DevOps",
        "category": "Corporate Placement Tech Stack",
        "course_code": "CS504",
        "description": "Containerization, Kubernetes pods and services, CI/CD deployment pipelines, AWS infrastructure, and Linux administration.",
        "questions": [
            {
                "id": "cloud_q1",
                "question": "In Linux container technologies such as Docker, what kernel feature provides resource limit enforcement (CPU, memory quotas)?",
                "options": [
                    "Namespaces",
                    "Control Groups (cgroups)",
                    "Chroot jail",
                    "AppArmor profile"
                ],
                "correct_index": 1,
                "explanation": "Linux cgroups (control groups) meter and limit physical hardware resources (CPU, RAM, block I/O), while Namespaces isolate visibility (PID, net, mount, ipc)."
            },
            {
                "id": "cloud_q2",
                "question": "In Kubernetes, what is the smallest deployable compute unit that shares storage and network namespaces?",
                "options": [
                    "Cluster",
                    "Deployment",
                    "Pod",
                    "DaemonSet"
                ],
                "correct_index": 2,
                "explanation": "A Pod encapsulates one or more co-located containers that share an IP address, port space, IPC, and shared volumes."
            },
            {
                "id": "cloud_q3",
                "question": "Which deployment strategy involves maintaining two identical production environments to achieve zero-downtime cutovers and instant rollbacks?",
                "options": [
                    "Canary Deployment",
                    "Blue-Green Deployment",
                    "Rolling Update",
                    "Recreate Strategy"
                ],
                "correct_index": 1,
                "explanation": "Blue-Green deployment runs two identical production clusters (one live, one staging/idle). Traffic router switches instantaneously to Green once verified, allowing immediate rollback to Blue if issues occur."
            },
            {
                "id": "cloud_q4",
                "question": "In AWS architecture, which storage service is object-based with virtually unlimited capacity and eleven 9s (99.999999999%) of data durability?",
                "options": [
                    "Amazon Elastic Block Store (EBS)",
                    "Amazon Elastic File System (EFS)",
                    "Amazon Simple Storage Service (S3)",
                    "Amazon DynamoDB"
                ],
                "correct_index": 2,
                "explanation": "Amazon S3 stores immutable unstructured object blobs across multiple availability zones, guaranteeing 99.999999999% durability."
            },
            {
                "id": "cloud_q5",
                "question": "In GitOps CI/CD workflows, what tool acts as a declarative continuous delivery controller reconciler inside Kubernetes?",
                "options": [
                    "Argo CD or Flux",
                    "Docker Hub",
                    "Nginx reverse proxy",
                    "Prometheus alertmanager"
                ],
                "correct_index": 0,
                "explanation": "Argo CD / Flux continuously compares the desired state described in Git repositories with the live state of Kubernetes clusters, reconciling discrepancies automatically."
            }
        ]
    },
    "embedded_iot": {
        "title": "Embedded Systems, Firmware & IoT Engineering",
        "category": "Core Engineering Specialization",
        "course_code": "EC502",
        "description": "Microcontrollers, RTOS preemptive tasks, CAN Bus, I2C/SPI protocols, and real-time firmware development in Embedded C.",
        "questions": [
            {
                "id": "emb_q1",
                "question": "In embedded C programming, why is the `volatile` keyword applied to hardware register pointers?",
                "options": [
                    "To allocate the pointer in EEPROM storage",
                    "To prevent the compiler optimizer from caching register reads in CPU registers, ensuring every read directly accesses hardware memory",
                    "To make the variable thread-safe across multithreaded locks",
                    "To protect against buffer overflows"
                ],
                "correct_index": 1,
                "explanation": "Hardware registers can change asynchronously due to external sensor/peripheral actions. `volatile` tells the compiler that the value may change without CPU action, disabling optimizing away repeated memory reads."
            },
            {
                "id": "emb_q2",
                "question": "Which serial communication bus protocol uses two bidirectional open-drain lines (SDA and SCL) with pull-up resistors and supports multi-master topologies?",
                "options": [
                    "Universal Asynchronous Receiver-Transmitter (UART)",
                    "Serial Peripheral Interface (SPI)",
                    "Inter-Integrated Circuit (I2C)",
                    "Controller Area Network (CAN)"
                ],
                "correct_index": 2,
                "explanation": "I2C uses SDA (Serial Data) and SCL (Serial Clock) open-drain lines with pull-up resistors, supporting multi-device addressed communication."
            },
            {
                "id": "emb_q3",
                "question": "In automotive electronic control units (ECUs), what key advantage makes CAN (Controller Area Network) Bus standard?",
                "options": [
                    "Gigabit transmission throughput",
                    "Differential signaling for extreme electromagnetic noise immunity and message priority arbitration without collisions",
                    "Wireless Bluetooth interoperability",
                    "Zero wiring requirements"
                ],
                "correct_index": 1,
                "explanation": "CAN uses twisted pair differential signaling (CAN_H and CAN_L) for noise immunity, with bit-level non-destructive arbitration ensuring highest-priority messages always transmit."
            },
            {
                "id": "emb_q4",
                "question": "What is Priority Inversion in a Real-Time Operating System (RTOS)?",
                "options": [
                    "A low-priority task is preempted by a higher-priority task as expected",
                    "A high-priority task is blocked waiting for a resource held by a low-priority task, which is itself preempted by a medium-priority task",
                    "Interrupt service routines take longer than 1ms",
                    "The system stack pointer points to code memory"
                ],
                "correct_index": 1,
                "explanation": "Priority inversion occurs when a medium task preempts a low task that holds a lock needed by a high task. Solutions include Priority Inheritance and Priority Ceiling protocols."
            },
            {
                "id": "emb_q5",
                "question": "What is the primary function of a Watchdog Timer (WDT) in embedded systems?",
                "options": [
                    "To provide microsecond-accurate real-time clock timestamps for calendars",
                    "To automatically reset the microcontroller if software hangs or enters an infinite loop and fails to refresh the counter",
                    "To regulate supply voltage rails",
                    "To encrypt SPI communications"
                ],
                "correct_index": 1,
                "explanation": "A Watchdog Timer counts down continuously. The firmware must periodicially 'kick' or clear the timer. If firmware hangs, the counter expires and triggers a hardware reset."
            }
        ]
    }
}


# ══════════════════════════════════════════════════════════════════════════════
# Database Initialization & Attempt Tracking
# ══════════════════════════════════════════════════════════════════════════════

def init_quiz_tables():
    """Ensure student quiz tracking tables exist in active database."""
    ddls = [
        """
        CREATE TABLE IF NOT EXISTS student_quiz_attempts (
            attempt_id TEXT PRIMARY KEY,
            student_id TEXT NOT NULL,
            topic_key TEXT NOT NULL,
            topic_title TEXT NOT NULL,
            score INTEGER NOT NULL,
            total_questions INTEGER NOT NULL,
            percentage REAL NOT NULL,
            passed INTEGER NOT NULL,
            attempted_at REAL NOT NULL,
            detailed_breakdown TEXT NOT NULL
        );
        """,
        """
        CREATE TABLE IF NOT EXISTS student_talent_scores (
            student_id TEXT NOT NULL,
            topic_key TEXT NOT NULL,
            mastery_level TEXT NOT NULL,
            best_score_pct REAL NOT NULL,
            verified_skills TEXT NOT NULL,
            last_tested REAL NOT NULL,
            PRIMARY KEY (student_id, topic_key)
        );
        """
    ]
    try:
        conn = db_manager.get_sqlite_connection()
        c = conn.cursor()
        for ddl in ddls:
            c.execute(ddl)
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"[Quiz Engine] Schema init warning: {e}")


# Initialize tables upon module load
init_quiz_tables()


# ══════════════════════════════════════════════════════════════════════════════
# Public Quiz APIs
# ══════════════════════════════════════════════════════════════════════════════

def get_available_quiz_topics() -> List[Dict[str, Any]]:
    """Returns directory of all available quiz domains and subject tracks."""
    topics = []
    for key, data in VERIFIED_QUIZ_BANK.items():
        topics.append({
            "topic_key": key,
            "title": data["title"],
            "category": data["category"],
            "course_code": data["course_code"],
            "description": data["description"],
            "total_questions": len(data["questions"]),
        })
    return topics


def get_quiz_questions(topic_key: str, student_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """
    Retrieves questions for a topic with options sanitized (correct answer hidden)
    so students cannot inspect answers in the payload.
    """
    clean_key = topic_key.strip().lower()
    quiz = VERIFIED_QUIZ_BANK.get(clean_key)
    if not quiz:
        # Match by substring or category
        for k, q in VERIFIED_QUIZ_BANK.items():
            if clean_key in k or clean_key in q["title"].lower():
                quiz = q
                clean_key = k
                break

    if not quiz:
        return None

    client_questions = []
    for q in quiz["questions"][:5]:
        client_questions.append({
            "id": q["id"],
            "question": q["question"],
            "options": q["options"],
        })

    return {
        "topic_key": clean_key,
        "title": quiz["title"],
        "category": quiz["category"],
        "course_code": quiz["course_code"],
        "description": quiz["description"],
        "total_questions": len(quiz["questions"]),
        "questions": client_questions,
    }


def evaluate_quiz_submission(
    student_id: str,
    topic_key: str,
    answers: Dict[str, int],  # question_id -> chosen option index
) -> Dict[str, Any]:
    """
    Evaluates a student's submitted quiz with ground-truth accuracy.
    Calculates score, percentage, question-by-question breakdown,
    determines talent level, and records performance to database.
    """
    clean_key = topic_key.strip().lower()
    quiz = VERIFIED_QUIZ_BANK.get(clean_key)
    if not quiz:
        for k, q in VERIFIED_QUIZ_BANK.items():
            if clean_key in k or clean_key in q["title"].lower():
                quiz = q
                clean_key = k
                break

    if not quiz:
        return {
            "success": False,
            "message": f"Quiz topic '{topic_key}' not found."
        }

    questions = quiz["questions"]
    correct_count = 0
    breakdown = []

    for q in questions:
        qid = q["id"]
        chosen = answers.get(qid)
        correct_idx = q["correct_index"]
        is_correct = (chosen is not None and chosen == correct_idx)
        if is_correct:
            correct_count += 1

        breakdown.append({
            "question_id": qid,
            "question": q["question"],
            "options": q["options"],
            "chosen_index": chosen,
            "chosen_text": q["options"][chosen] if chosen is not None and 0 <= chosen < len(q["options"]) else "Unanswered",
            "correct_index": correct_idx,
            "correct_text": q["options"][correct_idx],
            "is_correct": is_correct,
            "explanation": q["explanation"],
        })

    total_q = len(questions)
    percentage = round((correct_count / total_q) * 100.0, 1) if total_q > 0 else 0.0
    passed = percentage >= 60.0

    if percentage >= 85.0:
        talent_tier = "Expert / Strong Skill"
        talent_badge = "Specialized Talent (Ready for Advanced Placement)"
        feedback = f"Outstanding performance in {quiz['title']}. You demonstrated verified domain mastery and deep conceptual understanding."
    elif percentage >= 65.0:
        talent_tier = "Proficient / Solid Foundation"
        talent_badge = "Qualified Competence (Placement Eligible)"
        feedback = f"Good performance in {quiz['title']}. You have a solid grasp of core principles with a few targeted gaps to review before technical rounds."
    else:
        talent_tier = "Needs Preparation"
        talent_badge = "Developing Knowledge"
        feedback = f"Fundamental skills need reinforcement in {quiz['title']}. Review the explanations below and re-test before appearing for technical interviews."

    attempt_id = f"ATT-{student_id}-{clean_key}-{int(time.time())}"
    now_ts = time.time()

    # Save attempt in database
    try:
        conn = db_manager.get_sqlite_connection()
        c = conn.cursor()
        c.execute("""
            INSERT INTO student_quiz_attempts VALUES (?,?,?,?,?,?,?,?,?,?)
        """, (
            attempt_id,
            student_id,
            clean_key,
            quiz["title"],
            correct_count,
            total_q,
            percentage,
            1 if passed else 0,
            now_ts,
            json.dumps(breakdown),
        ))

        # Update student_talent_scores (record best score)
        c.execute("""
            INSERT INTO student_talent_scores (student_id, topic_key, mastery_level, best_score_pct, verified_skills, last_tested)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(student_id, topic_key) DO UPDATE SET
                mastery_level = CASE WHEN excluded.best_score_pct > student_talent_scores.best_score_pct THEN excluded.mastery_level ELSE student_talent_scores.mastery_level END,
                best_score_pct = MAX(student_talent_scores.best_score_pct, excluded.best_score_pct),
                last_tested = excluded.last_tested
        """, (
            student_id,
            clean_key,
            talent_tier,
            percentage,
            json.dumps([quiz["title"]]),
            now_ts,
        ))

        conn.commit()
        conn.close()
    except Exception as e:
        print(f"[Quiz Engine] Error recording attempt: {e}")

    return {
        "success": True,
        "attempt_id": attempt_id,
        "student_id": student_id,
        "topic_key": clean_key,
        "topic_title": quiz["title"],
        "course_code": quiz["course_code"],
        "score": correct_count,
        "total_questions": total_q,
        "percentage": percentage,
        "passed": passed,
        "talent_tier": talent_tier,
        "talent_badge": talent_badge,
        "feedback": feedback,
        "breakdown": breakdown,
    }


def get_student_quiz_history(student_id: str) -> Dict[str, Any]:
    """Retrieves all quiz attempts and verified talent levels for a student."""
    if not student_id:
        return {"attempts": [], "talent_badges": []}

    try:
        conn = db_manager.get_sqlite_connection()
        c = conn.cursor()

        c.execute("""
            SELECT attempt_id, topic_key, topic_title, score, total_questions,
                   percentage, passed, attempted_at
            FROM student_quiz_attempts
            WHERE UPPER(TRIM(student_id)) = UPPER(TRIM(?))
            ORDER BY attempted_at DESC
        """, (student_id,))
        rows = c.fetchall()
        attempts = [
            {
                "attempt_id": r[0],
                "topic_key": r[1],
                "topic_title": r[2],
                "score": r[3],
                "total_questions": r[4],
                "percentage": r[5],
                "passed": bool(r[6]),
                "attempted_at": r[7],
            }
            for r in rows
        ]

        c.execute("""
            SELECT topic_key, mastery_level, best_score_pct, last_tested
            FROM student_talent_scores
            WHERE UPPER(TRIM(student_id)) = UPPER(TRIM(?))
            ORDER BY best_score_pct DESC
        """, (student_id,))
        t_rows = c.fetchall()
        badges = [
            {
                "topic_key": r[0],
                "title": VERIFIED_QUIZ_BANK.get(r[0], {}).get("title", r[0].upper()),
                "mastery_level": r[1],
                "best_score_pct": r[2],
                "last_tested": r[3],
            }
            for r in t_rows
        ]

        conn.close()
        return {"attempts": attempts, "talent_badges": badges}
    except Exception as e:
        print(f"[Quiz Engine] Error retrieving history: {e}")
        return {"attempts": [], "talent_badges": []}
