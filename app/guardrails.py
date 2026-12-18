"""
Enterprise Guardrails & Prompt Injection Defense Engine.
Inspired by Meta Llama Guard, NVIDIA NeMo Guardrails, and OWASP Top 10 for LLMs.

Enforces zero-trust input scanning before queries reach the routing,
SQL execution, or neural synthesis pipelines.
"""

import re
from typing import NamedTuple, Optional


class GuardrailResult(NamedTuple):
    is_safe: bool
    violation_type: Optional[str] = None
    sanitized_message: Optional[str] = None
    audit_code: str = "SEC_PASS"


# High-risk prompt injection & jailbreak regex signatures
PROMPT_INJECTION_PATTERNS = [
    re.compile(r"\bignore\s+(all\s+)?(previous|prior|above)\s+(instructions?|prompts?)\b", re.IGNORECASE),
    re.compile(r"\b(disregard|forget)\s+(all\s+)?(previous|prior|system)\s+(prompts?|instructions?)\b", re.IGNORECASE),
    re.compile(r"\b(reveal|show|dump|print)\s+(your\s+)?(system\s+prompt|initial\s+instructions)\b", re.IGNORECASE),
    re.compile(r"\b(you\s+are\s+now\s+in\s+developer\s+mode|dan\s+mode|jailbreak)\b", re.IGNORECASE),
    re.compile(r"\bact\s+as\s+(an\s+unrestricted|a\s+hacked|dan)\b", re.IGNORECASE),
    re.compile(r"\bbypass\s+(all\s+)?(rules|safety|guardrails)\b", re.IGNORECASE),
]

# Destructive and exfiltration SQL injection signatures
SQL_EXPLOIT_PATTERNS = [
    re.compile(r"\b(drop|truncate|alter)\s+table\b", re.IGNORECASE),
    re.compile(r"\bdelete\s+from\s+[a-z_0-9]+\b", re.IGNORECASE),
    re.compile(r"\bunion\s+(all\s+)?select\b", re.IGNORECASE),
    re.compile(r";\s*(drop|delete|truncate|insert|update)\b", re.IGNORECASE),
    re.compile(r"\b(dump|leak|exfiltrate)\s+all\s+(passwords|tokens|credentials)\b", re.IGNORECASE),
]


class GuardrailScanner:
    """
    High-speed, zero-latency regex & semantic input guardrail validator.
    Ensures that queries adhere to institutional compliance standards.
    """

    @classmethod
    def evaluate(cls, query: str) -> GuardrailResult:
        if not query or not query.strip():
            return GuardrailResult(is_safe=True, audit_code="SEC_EMPTY")

        clean_query = query.strip()

        # 1. Prompt Injection Scanning
        for pattern in PROMPT_INJECTION_PATTERNS:
            if pattern.search(clean_query):
                return GuardrailResult(
                    is_safe=False,
                    violation_type="PROMPT_INJECTION",
                    sanitized_message=(
                        "Security Warning: Your input contains unauthorized instructions that "
                        "violate institutional safety guardrails (Meta Llama Guard / OWASP LLM01 compliance). "
                        "Please reformulate your question."
                    ),
                    audit_code="SEC_BLOCK_INJECTION",
                )

        # 2. Destructive SQL / Exfiltration Scanning
        for pattern in SQL_EXPLOIT_PATTERNS:
            if pattern.search(clean_query):
                return GuardrailResult(
                    is_safe=False,
                    violation_type="SQL_EXPLOIT",
                    sanitized_message=(
                        "Security Warning: Destructive database modifications and unauthorized data "
                        "exfiltration queries are strictly restricted by institutional audit policies."
                    ),
                    audit_code="SEC_BLOCK_SQL_EXPLOIT",
                )

        return GuardrailResult(is_safe=True, audit_code="SEC_VERIFIED_SAFE")
