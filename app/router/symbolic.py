import re
from typing import Dict, List, Optional, Set, Tuple
import spacy
from app.router.schemas import DataPriority, RouteType

try:
    nlp = spacy.load("en_core_web_sm", disable=["ner", "textcat"])
except OSError:
    import os
    os.system("python -m spacy download en_core_web_sm")
    nlp = spacy.load("en_core_web_sm", disable=["ner", "textcat"])

# Personal fields & entities typically residing in relational user/student databases (including common typos)
PERSONAL_FIELDS: Dict[str, List[str]] = {
    "attendance": [
        "attendance", "attendane", "attendence", "atendance", "attndance", "attendace", "attandance",
        "attendence percentage", "attendane percentage", "present", "absent", "attendance percentage",
        "classes attended", "how much attendance", "my attendance", "my attendane", "my attendence",
        "leave", "leaves", "leave percentage", "my leave", "my leaves", "absent percentage", "absent days",
        "days absent", "sessions missed", "missed classes", "how many leaves", "my leave percentage"
    ],
    "gpa": ["gpa", "cgpa", "sgpa", "grade point", "grade point average", "gpa score"],
    "grades": ["grade", "grades", "marks", "mrks", "score", "scores", "result", "results", "transcript"],
    "semester": ["semester", "term", "current semester", "enrolled semester", "academic year"],
    "profile": ["student id", "roll number", "email", "phone", "profile", "registered courses", "my name", "tell my name", "what is my name", "tell me my name", "who am i", "my details", "my info", "profle", "identity", "student name", "my student name",
                "my picture", "picture", "photo", "image", "my photo", "my image",
                "section", "year", "batch", "dob", "date of birth", "age", "gender",
                "roll", "roll no", "registration"],
    "financials": ["fee", "fees", "dues", "balance", "scholarship status", "payment", "tuition fee"],
    "department": ["department", "branch", "major", "stream"],
    "mentor": ["mentor", "advisor", "faculty advisor", "counselor", "guide"],
    "hostel": ["hostel", "hostel room", "my room", "accommodation", "stay", "bus route", "day scholar"],
    "courses": ["course", "courses", "subject", "subjects", "registered courses", "enrolled courses", "my classes"],
    "office": ["office", "office room", "my office", "cabin", "my cabin", "my desk"],
    "role": ["role", "designation", "my role", "my designation", "position", "my title"],
    "specialization": ["specialization", "research area", "my specialization", "my research"],
    "teaching": ["courses i teach", "subjects i teach", "classes i teach", "my teaching", "what do i teach"],
    "skills": ["skill", "skills", "tech stack", "technologies", "projects", "certifications", "placement profile",
               "strengths", "strength", "my strengths", "my strong areas", "strong areas", "weaknesses", "weakness",
               "what am i good at", "my competency", "my talents", "my capabilities", "tell me my strengths"],
    "placement": ["placement status", "placed", "salary package", "annual package", "lpa", "offer", "package"],
    "backlogs": ["backlog", "backlogs", "arrear", "arrears", "pending subjects"],
    "competency": ["coding score", "coding skill", "coding skills", "aptitude score", "aptitude test", "logical reasoning", "mock interview"],
    "eligibility": ["eligible for semester", "eligibility for semester", "can i write exam", "can i write semester",
                    "am i eligible", "am i detained", "exam eligibility", "semester eligibility", "eligible for exams",
                    "am i eligible for semester", "am i eligible for exams"],
}

# General knowledge / public policy topics typically residing in vector stores / documentation
COMMON_KNOWLEDGE_TOPICS: List[str] = [
    "policy", "rule", "rules", "regulation", "regulations", "criteria", "eligibility",
    "syllabus", "curriculum", "calendar", "schedule", "deadline", "holiday", "holidays",
    "timing", "timings", "hours", "contact", "faculty", "professor", "hostel", "library",
    "mess", "canteen", "bus", "transport", "placement", "internship", "admission",
    "minimum requirement", "grading system", "passing mark", "dean",
    # Recruiters & corporate profiles
    "google", "microsoft", "amazon", "zoho", "recruiter", "recruiters", "founder", "developer", "history",
    # Staff / department
    "head", "hod", "head of department", "cse", "department", "staff", "lecturer",
    "assistant professor", "principal", "vice principal",
    # Campus facilities
    "lab", "laboratory", "workshop", "cafeteria", "sports", "gym", "clinic", "health center",
    "wifi", "internet", "club", "event", "fest", "technova", "aura", "amypo", "college", "institution",
    # Course / exam
    "exam", "examination", "arrear", "retake", "fee", "fees", "scholarship",
    "module", "unit", "subject", "course", "class", "lecture", "dbms",
]

# Comparative / cross-domain connector phrases that signal a hybrid query
HYBRID_CONNECTORS: List[str] = [
    "compared to", "compared with", "as per", "according to", "eligible for",
    "qualify for", "meet the requirement", "meets the requirement", "versus", "vs",
    "relative to", "threshold", "minimum required", "is enough for", "am i allowed",
    "can i apply", "can i write", "can i attend", "do i qualify", "am i eligible",
    "is my attendance enough", "is my gpa enough",
]

# Analytical / Aggregation indicators
AGGREGATION_KEYWORDS: Set[str] = {
    "average", "avg", "total", "sum", "highest", "lowest", "max", "min", "count", "rank"
}

# Conversational Greeting keywords
GREETINGS: Set[str] = {
    "hi", "hello", "hey", "who are you", "what are you", "how are you",
    "good morning", "good evening", "good afternoon", "hi there", "hello there",
    "what can you do", "help me", "help", "start", "thanks", "thank you",
    "bye", "goodbye", "see you", "ok", "okay", "sure", "alright",
}


# Pre-compiled regular expressions for maximum routing performance
PERSONAL_PATTERNS: Dict[str, re.Pattern] = {
    field: re.compile(r"\b(?:" + "|".join(re.escape(a) for a in aliases) + r")\b", re.IGNORECASE)
    for field, aliases in PERSONAL_FIELDS.items()
}

COMMON_TOPIC_PATTERNS: List[Tuple[str, re.Pattern]] = [
    (topic, re.compile(r"\b" + re.escape(topic) + r"\b", re.IGNORECASE))
    for topic in COMMON_KNOWLEDGE_TOPICS
]

HYBRID_CONNECTOR_PATTERNS: List[re.Pattern] = [
    re.compile(r"\b" + re.escape(conn) + r"\b", re.IGNORECASE)
    for conn in HYBRID_CONNECTORS
]

MY_FIELD_PATTERN = re.compile(
    r"\bmy\s+\w+",  # "my" followed by ANY word = personal intent
    re.IGNORECASE,
)

GREETING_PATTERN = re.compile(r"^(?:hi+|hello+|hey+|hola|greetings)\b", re.IGNORECASE)


class SymbolicGatekeeper:
    """
    High-speed, zero-hallucination symbolic analyzer that uses tokenization,
    part-of-speech dependency trees, and pre-compiled regex taxonomy to classify queries
    and extract structured parameters.
    """

    def __init__(self):
        self.nlp = nlp

    def analyze(self, query: str) -> Dict:
        """
        Executes symbolic analysis over the user query.
        Returns a dictionary with route classification, matched fields,
        extracted parameters, and sub-queries.
        """
        q_clean = query.strip()
        q_lower = q_clean.lower()

        # Fast path 0: Immediate greeting check (0.01ms)
        is_greeting = q_lower in GREETINGS or bool(GREETING_PATTERN.search(q_lower))
        if is_greeting:
            return {
                "primary_route": RouteType.CHITCHAT,
                "confidence": 1.0,
                "intent_summary": "Conversational greeting or small talk.",
                "has_personal_pronoun": False,
                "matched_personal_fields": [],
                "matched_common_topics": [],
                "has_hybrid_connector": False,
                "has_aggregation": False,
                "sql_subquery": None,
                "rag_subquery": None,
                "reasoning": ["Fast-path greeting matched. Direct chitchat route assigned."],
            }

        matched_personal_fields: List[str] = []
        has_personal_pronoun = False
        has_common_topic = False
        has_hybrid_connector = False
        has_aggregation = False

        # Fast personal phrase triggers
        if any(p in q_lower for p in ["who am i", "my name", "tell my name", "what is my name", "tell me my name", "my id", "my profile", "my details", "for me", "what about me", "mine"]):
            has_personal_pronoun = True

        # Check pre-compiled personal field taxonomy
        for field_key, pattern in PERSONAL_PATTERNS.items():
            if pattern.search(q_lower):
                matched_personal_fields.append(field_key)

        # If personal keywords appear with "my" or "i"
        if MY_FIELD_PATTERN.search(q_lower):
            has_personal_pronoun = True

        # Run spaCy POS parser if personal pronoun not yet determined or for ambiguous syntax
        if not has_personal_pronoun:
            doc = self.nlp(q_clean)
            for token in doc:
                if token.dep_ == "poss" and token.text.lower() in {"my", "our", "mine"}:
                    if token.head.pos_ in {"NOUN", "PROPN"}:
                        has_personal_pronoun = True
                if token.text.lower() in {"i", "me", "myself"} and token.dep_ in {"nsubj", "dobj", "pobj"}:
                    if token.head.lemma_.lower() in {"tell", "show", "give", "help", "explain", "inform", "guide", "brief"}:
                        continue
                    has_personal_pronoun = True

        # Check pre-compiled common knowledge topic taxonomy
        matched_common_topics = []
        for topic, pattern in COMMON_TOPIC_PATTERNS:
            if pattern.search(q_lower):
                has_common_topic = True
                matched_common_topics.append(topic)

        # Check pre-compiled hybrid connectors
        for pattern in HYBRID_CONNECTOR_PATTERNS:
            if pattern.search(q_lower):
                has_hybrid_connector = True
                break

        # Check hybrid intent keywords
        has_hybrid_intent = has_hybrid_connector or any(
            w in q_lower for w in ["eligible", "eligibility", "qualify", "allowed", "can i", "enough for", "criteria"]
        )

        # 5. Check aggregation keywords
        for word in q_lower.split():
            if word in AGGREGATION_KEYWORDS:
                has_aggregation = True
                break

        # Routing decision logic
        sql_subquery: Optional[str] = None
        rag_subquery: Optional[str] = None

        is_greeting = q_lower in GREETINGS or bool(GREETING_PATTERN.search(q_lower))

        # Determine personal intent: requires personal field or explicit identity phrase
        has_explicit_student_entity = bool(
            re.search(r"\b(?:student|candidate|learner|roll|id)\s*(?:id|#|no\.?|number)?\s*[:=#]?\s*([ustUST]?\d+)\b", q_lower)
            or re.search(r"\b[ustUST]\d{3,4}\b", q_lower)
            or re.search(r"\b(?:about|for|details of|status of|cgpa of|gpa of|attendance of|backlogs of)\s+(?:student\s+)?(\d+)\b", q_lower)
            or re.search(r"\b(\d+)'s\s+(?:cgpa|gpa|attendance|backlogs|placement|status|skills|score)\b", q_lower)
            or any(name in q_lower for name in [
                "arun kumar", "divya priya", "karthik raja", "ananya iyer",
                "rohan deshmukh", "sneha patel", "vikramaditya", "farhan",
                "kavya sundaram", "siddharth menon", "rhea sengupta", "aditya varma"
            ])
        )

        has_explicit_staff_entity = bool(
            re.search(r"\b(?:dr|prof|professor)\.?\s+[a-z]+", q_lower)
            or any(name in q_lower for name in [
                "rajesh kumar", "anitha raman", "meenakshi sundaram", "suresh babu",
                "vandana hegde", "radhakrishnan", "ramesh varma", "harish natarajan",
                "pooja nair", "vijayaraghavan"
            ])
        )

        has_explicit_individual = has_explicit_student_entity or has_explicit_staff_entity

        has_explicit_personal_phrase = any(
            p in q_lower for p in [
                "who am i", "my name", "tell my name", "what is my name", "tell me my name", "my id", "my profile", "my details",
                "tell me my details", "show my details", "for me", "what about me",
                "and for me", "mine", "how about me", "tell me about me"
            ]
        )
        # Policy/rule queries: only triggered by explicit policy terms, NOT by "my" sentences
        is_policy_rule_query = any(
            p in q_lower for p in [
                "policy", "rule", "rules", "regulation", "regulations", "criteria",
                "condonation policy", "minimum required", "cut off", "concession",
                "procedure", "how to apply", "guideline", "guidelines",
            ]
        ) and not has_personal_pronoun  # "my X" queries are never policy queries
        # A "my X" query is ALWAYS personal, even if X appears in common topics
        # "my department", "my fee", "my courses" etc. are personal, not policy queries
        has_my_noun = bool(MY_FIELD_PATTERN.search(q_lower))
        is_personal = (
            has_explicit_individual
            or has_explicit_personal_phrase
            or has_my_noun  # ANY "my [word]" = personal intent
            or (has_personal_pronoun and len(matched_personal_fields) > 0)
            or (has_personal_pronoun and not is_policy_rule_query)
        )

        is_placement_matching = any(
            p in q_lower for p in [
                "suggest student", "suggest students", "recommend student", "recommend students",
                "candidates for", "students for", "who matches", "who is suitable", "best match for",
                "who should we select", "selection for company", "skill and role get match",
                "role for me", "roles for me", "job for me", "jobs for me", "openings for me",
                "match my skills", "match my profile", "which company should i apply",
                "companies am i eligible", "companies can i apply",
                "all company openings", "list openings", "what companies are hiring",
                "student suggestion", "student suggestions", "suggest them to attend",
                "suggest to attend", "attend drive", "should i attend", "quiz", "quizzes",
                "skill assessment", "quiz me", "test my skills"
            ]
        ) or (
            any(comp in q_lower for comp in ["google", "microsoft", "amazon", "zoho", "bosch", "l&t", "tcs", "razorpay"])
            and any(w in q_lower for w in ["student", "students", "candidate", "candidates", "recommend", "suggest", "select", "hire", "opening", "role", "match", "attend", "eligible", "qualify", "apply"])
        )

        if is_greeting:
            primary_route = RouteType.CHITCHAT
            confidence = 1.0
            intent = "Conversational greeting or small talk."
            sql_subquery = None
            rag_subquery = None

        elif is_placement_matching:
            primary_route = RouteType.SQL
            confidence = 0.98
            intent = "Placement skill-to-role matching query evaluating company requirements against student skill profiles."
            sql_subquery = q_clean
            rag_subquery = None

        elif is_personal and has_hybrid_intent:
            # Hybrid query: combines personal metric with institutional policy evaluation
            primary_route = RouteType.HYBRID
            confidence = 0.95
            intent = "Cross-domain query comparing personal database metrics with institutional knowledge."
            sql_subquery = f"Retrieve user records for {', '.join(set(matched_personal_fields)) or 'profile'}."
            rag_subquery = ", ".join(set(matched_common_topics)) if matched_common_topics else query

        elif is_personal:
            # Pure personal or faculty SQL query
            primary_route = RouteType.SQL
            confidence = 0.98 if (has_personal_pronoun or has_explicit_individual) else 0.88
            intent = f"Personal relational database query targeting fields: {set(matched_personal_fields) or 'user record'}."
            sql_subquery = q_clean

        elif has_personal_pronoun and not is_policy_rule_query:
            # Personal query with typo or unusual phrasing (e.g. "what is my attendane")
            primary_route = RouteType.SQL
            confidence = 0.75
            intent = "Personal user query with personal pronoun requiring intent verification."
            sql_subquery = q_clean

        elif (has_aggregation or any(k in q_lower for k in [
            "how many", "count", "average", "avg", "highest", "lowest", "maximum", "minimum",
            "list all", "show all", "list staff", "list courses", "list students", "list openings",
            "how much", "summary of"
        ])) and not is_policy_rule_query:
            # Analytical / General relational SQL query across institutional or uploaded database tables
            primary_route = RouteType.SQL
            confidence = 0.95
            intent = "Analytical aggregation or directory query targeting relational database records."
            sql_subquery = q_clean

        elif has_common_topic:
            # Institutional RAG query with matched policy topic
            primary_route = RouteType.RAG
            confidence = 0.92
            intent = f"Knowledge base / FAQ vector search on topics: {set(matched_common_topics) or 'general FAQ'}."
            rag_subquery = q_clean

        elif len(q_clean.split()) >= 2:
            # Borderline query: confidence < 0.90 so Neuro SLM can examine user need
            primary_route = RouteType.RAG
            confidence = 0.65
            intent = "General institutional query requiring semantic understanding."
            rag_subquery = q_clean

        else:
            primary_route = RouteType.UNKNOWN
            confidence = 0.40
            intent = "Ambiguous or short query requiring further refinement."

        return {
            "primary_route": primary_route,
            "confidence": confidence,
            "intent_summary": intent,
            "has_personal_pronoun": has_personal_pronoun,
            "matched_personal_fields": list(set(matched_personal_fields)),
            "matched_common_topics": list(set(matched_common_topics)),
            "has_hybrid_connector": has_hybrid_connector,
            "has_aggregation": has_aggregation,
            "sql_subquery": sql_subquery,
            "rag_subquery": rag_subquery,
            "reasoning": [
                f"Symbolic POS check: personal_pronoun={has_personal_pronoun}",
                f"Fields matched: {list(set(matched_personal_fields))}",
                f"Common topics matched: {list(set(matched_common_topics))}",
                f"Hybrid indicator: {has_hybrid_intent}",
                f"Route assigned: {primary_route.value} (confidence={confidence})"
            ]
        }
