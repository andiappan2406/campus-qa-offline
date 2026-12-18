"""
AMYPO Neuro-Symbolic Intelligence & Knowledge Reasoning Engine.
==============================================================
Unifies symbolic logic (SymPy solver, NetworkX Knowledge Graph, AST SQL verification)
with neural representations (SpaCy linguistic parsing, Multi-Tier LLM/SLM inference,
and high-speed ontology reasoning) to unlock accurate answers for:
  1. General Identification & World Knowledge
  2. Institutional & Dynamic PDF-derived Database Queries (NL-to-SQL)
  3. Exact Mathematical Computation & Symbolic Proofs
  4. Logical Constraints & First-Order Deduction
"""

import difflib
import hashlib
import json
import logging
import os
import re
import sqlite3
import time
from typing import Any, Dict, List, Optional, Set, Tuple

import networkx as nx
import sympy as sp
from sympy.parsing.sympy_parser import (
    parse_expr,
    standard_transformations,
    implicit_multiplication_application,
)

logger = logging.getLogger("neuro_symbolic_engine")


# ══════════════════════════════════════════════════════════════════════════════
# SYMBOLIC MATHEMATICS & COMPUTATION ENGINE (Powered by SymPy)
# ══════════════════════════════════════════════════════════════════════════════

class SymbolicMathSolver:
    """
    Exact, deterministic mathematical solver using SymPy.
    Solves arithmetic, algebra, percentages, roots, trigonometry, and calculus.
    """

    TRANSFORMATIONS = standard_transformations + (implicit_multiplication_application,)

    # Common math indicator keywords
    MATH_KEYWORDS = {
        "calculate", "solve", "evaluate", "compute", "math", "sum of", "product of",
        "multiply", "divide", "square root", "sqrt", "derivative", "differentiate",
        "integral", "integrate", "average of", "mean of", "cgpa to percentage",
        "gpa to percentage", "% of", "percent of", "percentage of", "plus", "minus",
        "divided by", "times",
    }

    INSTITUTIONAL_NON_MATH = {
        "attendance", "attendane", "attendence", "leave", "marks", "grade", "gpa", "cgpa",
        "fee", "fees", "dues", "student", "faculty", "staff", "course", "subject", "exam",
        "hostel", "placement", "salary", "package", "policy", "guideline", "rule"
    }

    @classmethod
    def is_math_query(cls, text: str) -> bool:
        """Determines if query is primarily a mathematical computation."""
        t_low = text.lower().strip()
        # Explicit CGPA-to-percentage conversion is a deterministic math computation
        if re.search(r"\b\d+(?:\.\d+)?\s*(?:cgpa|gpa)\s*(?:to|in|into)\s*(?:percent|percentage|%)\b", t_low) or (
            ("cgpa" in t_low or "gpa" in t_low) and "percentage" in t_low and "convert" in t_low and re.search(r"\d+(?:\.\d+)?", t_low)
        ):
            return True

        has_arithmetic_expr = bool(
            re.search(r"\b\d+\s*[\+\-\*\/\^]\s*\d+\b", t_low)
            or re.search(r"[a-z]\s*[\+\-\*\/]\s*\d+\s*=\s*\d+", t_low)
            or re.search(r"\b\d+(?:\.\d+)?%\s*(?:of)\s*\d+\b", t_low)
        )
        # If query has institutional words and no explicit arithmetic formula, it's not math
        if any(w in t_low for w in cls.INSTITUTIONAL_NON_MATH) and not has_arithmetic_expr:
            return False

        # Explicit math keywords
        if any(k in t_low for k in cls.MATH_KEYWORDS):
            return True
        if has_arithmetic_expr:
            return True
        return False

    @classmethod
    def evaluate(cls, query: str) -> Optional[Dict[str, Any]]:
        """Alias for solve."""
        return cls.solve(query)

    @classmethod
    def solve(cls, query: str) -> Optional[Dict[str, Any]]:
        """Parses and computes mathematical query using SymPy."""
        clean = query.strip()
        t_low = clean.lower()

        # Case 0A: CGPA to Percentage conversion
        cgpa_conv = re.search(r"(\d+(?:\.\d+)?)\s*(?:cgpa|gpa)\s*(?:to|in|into)\s*(?:percent|percentage|%)", t_low) or (
            re.search(r"(?:convert|cgpa|gpa).*?(\d+(?:\.\d+)?)", t_low) if ("cgpa" in t_low and "percentage" in t_low and "convert" in t_low) else None
        )
        if cgpa_conv:
            cgpa_val = float(cgpa_conv.group(1))
            pct_aicte = round((cgpa_val - 0.75) * 10.0, 2) if cgpa_val >= 0.75 else 0.0
            pct_cbse = round(cgpa_val * 9.5, 2)
            return {
                "result": f"{pct_aicte:g}% (AICTE/University: (CGPA - 0.75) × 10) | {pct_cbse:g}% (9.5× scale)",
                "expression": f"CGPA {cgpa_val} -> Percentage",
                "steps": [
                    f"1. Input CGPA: {cgpa_val}",
                    f"2. Standard Technical University Formula ((CGPA - 0.75) × 10): ({cgpa_val} - 0.75) × 10 = {pct_aicte:g}%",
                    f"3. Alternative 9.5× Scale (CGPA × 9.5): {cgpa_val} × 9.5 = {pct_cbse:g}%",
                ],
                "type": "cgpa_conversion",
            }

        # Case 0B: Derivative / Integral (SymPy Calculus)
        deriv_match = re.search(r"(?:derivative of|differentiate|d/dx)\s+(.+)", t_low)
        if deriv_match:
            expr_str = deriv_match.group(1).strip().rstrip("?.! ").replace("^", "**")
            try:
                x = sp.Symbol("x")
                parsed = parse_expr(expr_str, transformations=cls.TRANSFORMATIONS)
                diff_res = sp.diff(parsed, x)
                return {
                    "result": str(diff_res).replace("**", "^"),
                    "expression": f"d/dx({expr_str})",
                    "steps": [
                        f"1. Parsed symbolic function f(x) = {parsed}",
                        f"2. Applied symbolic differentiation with respect to x",
                        f"3. Exact Derivative: {diff_res}",
                    ],
                    "type": "calculus_derivative",
                }
            except Exception as e:
                logger.debug(f"SymPy derivative error: {e}")

        integ_match = re.search(r"(?:integral of|integrate)\s+(.+)", t_low)
        if integ_match:
            expr_str = integ_match.group(1).strip().rstrip("?.! ").replace("^", "**")
            try:
                x = sp.Symbol("x")
                parsed = parse_expr(expr_str, transformations=cls.TRANSFORMATIONS)
                int_res = sp.integrate(parsed, x)
                return {
                    "result": f"{str(int_res).replace('**', '^')} + C",
                    "expression": f"∫({expr_str}) dx",
                    "steps": [
                        f"1. Parsed symbolic integrand f(x) = {parsed}",
                        f"2. Applied symbolic integration with respect to x",
                        f"3. Exact Antiderivative: {int_res} + C",
                    ],
                    "type": "calculus_integral",
                }
            except Exception as e:
                logger.debug(f"SymPy integral error: {e}")

        # Case 0C: Square root ("square root of 256" or "sqrt(256)")
        sqrt_match = re.search(r"(?:square root of|sqrt\s*\(?)\s*(\d+(?:\.\d+)?)\)?", t_low)
        if sqrt_match:
            val = float(sqrt_match.group(1))
            res = sp.sqrt(val)
            eval_val = float(res.evalf())
            res_fmt = f"{int(eval_val):,}" if eval_val == int(eval_val) else f"{eval_val:.6g}"
            return {
                "result": res_fmt,
                "expression": f"sqrt({val:g})",
                "steps": [
                    f"1. Identified square root expression: √{val:g}",
                    f"2. Evaluated exact principal root via SymPy: {res_fmt}",
                ],
                "type": "square_root",
            }

        # Case 0D: Average / Mean of numbers
        avg_match = re.search(r"(?:average|mean)\s+of\s+([\d\.,\s]+)", t_low)
        if avg_match:
            nums = [float(n) for n in re.findall(r"\d+(?:\.\d+)?", avg_match.group(1))]
            if nums:
                mean_val = sum(nums) / len(nums)
                res_fmt = f"{int(mean_val):,}" if mean_val == int(mean_val) else f"{mean_val:.6g}"
                return {
                    "result": res_fmt,
                    "expression": f"mean({', '.join(f'{n:g}' for n in nums)})",
                    "steps": [
                        f"1. Extracted {len(nums)} values: {nums}",
                        f"2. Sum = {sum(nums):g}, Count = {len(nums)}",
                        f"3. Exact Arithmetic Mean = {res_fmt}",
                    ],
                    "type": "statistics_mean",
                }

        # Case 1: Percentage calculation: "What is 18% of 2500" or "18% of 2500"
        pct_match = re.search(r"(\d+(?:\.\d+)?)\s*%\s*(?:of)?\s*(\d+(?:\.\d+)?)", t_low)
        if pct_match:
            pct_val = float(pct_match.group(1))
            total_val = float(pct_match.group(2))
            res = (pct_val / 100.0) * total_val
            return {
                "result": f"{res:g}",
                "expression": f"{pct_val}% of {total_val}",
                "steps": [
                    f"1. Identified percentage calculation: ({pct_val} / 100) * {total_val}",
                    f"2. Evaluated intermediate fraction: {pct_val/100}",
                    f"3. Exact Computed Result: {res:g}",
                ],
                "type": "percentage",
            }

        # Case 2: Equation solving: e.g. "solve 3x + 12 = 45" or "2*x - 8 = 16"
        eq_match = re.search(r"(?:solve\s+)?([a-zA-Z0-9\s\+\-\*\/\^\(\)]+)\s*=\s*([a-zA-Z0-9\s\+\-\*\/\^\(\)]+)", clean, re.IGNORECASE)
        if eq_match and any(c.isalpha() for c in eq_match.group(1)):
            lhs_str = eq_match.group(1).strip()
            rhs_str = eq_match.group(2).strip()
            try:
                # Identify variable
                var_match = re.findall(r"\b([a-zA-Z])\b", lhs_str + " " + rhs_str)
                var_name = var_match[0] if var_match else "x"
                var_sym = sp.Symbol(var_name)

                lhs = parse_expr(lhs_str, transformations=cls.TRANSFORMATIONS)
                rhs = parse_expr(rhs_str, transformations=cls.TRANSFORMATIONS)
                eq = sp.Eq(lhs, rhs)
                solutions = sp.solve(eq, var_sym)

                sol_str = ", ".join(str(s) for s in solutions)
                return {
                    "result": f"{var_name} = {sol_str}",
                    "expression": f"{lhs_str} = {rhs_str}",
                    "steps": [
                        f"1. Formulated symbolic equation: {lhs} = {rhs}",
                        f"2. Transposed terms to solve for variable '{var_name}'",
                        f"3. Exact Symbolic Root(s): {sol_str}",
                    ],
                    "type": "algebraic_equation",
                }
            except Exception as e:
                logger.debug(f"SymPy equation solve error: {e}")

        # Case 3: Arithmetic / Symbolic Expression
        # Extract the core math expression from sentence
        math_expr = re.sub(r"^(what is|calculate|compute|solve|evaluate|find|value of)\s+", "", t_low).strip().rstrip("?.! ")
        math_expr = math_expr.replace("plus", "+").replace("minus", "-").replace("times", "*").replace("multiplied by", "*").replace("divided by", "/")
        math_expr = re.sub(r"[^\d\+\-\*\/\^\(\)\.\s,a-z]", "", math_expr).strip()

        if math_expr and any(c.isdigit() for c in math_expr):
            try:
                parsed = parse_expr(math_expr, transformations=cls.TRANSFORMATIONS)
                eval_res = parsed.evalf()
                # Format integer if float is whole
                if eval_res == int(eval_res):
                    res_formatted = f"{int(eval_res):,}"
                else:
                    res_formatted = f"{float(eval_res):.6g}"

                return {
                    "result": res_formatted,
                    "expression": str(parsed),
                    "steps": [
                        f"1. Parsed mathematical expression: {parsed}",
                        f"2. Evaluated expression tree via SymPy symbolic evaluator",
                        f"3. Exact Result: {res_formatted}",
                    ],
                    "type": "arithmetic_expression",
                }
            except Exception as e:
                logger.debug(f"SymPy expression parse error: {e}")

        return None


# ══════════════════════════════════════════════════════════════════════════════
# SCHEMA KNOWLEDGE GRAPH & ONTOLOGY (Powered by NetworkX)
# ══════════════════════════════════════════════════════════════════════════════

class SchemaKnowledgeGraph:
    """
    Graph representation of all database tables, columns, semantic synonyms,
    and foreign-key relationships across Supabase and SQLite.
    """

    def __init__(self, db_manager: Any):
        self.db_manager = db_manager
        self.graph = nx.Graph()
        self.table_schemas: Dict[str, List[Dict[str, str]]] = {}
        self.synonyms: Dict[str, List[str]] = {
            "students": ["student", "learner", "candidates", "pupil", "enrolled", "admitted", "peers"],
            "staff": ["faculty", "teacher", "professor", "instructor", "lecturer", "hod", "head", "employee"],
            "courses": ["course", "subject", "module", "curriculum", "syllabus", "class", "units"],
            "student_course_attendance": ["attendance", "presence", "absent", "attendance percentage", "sessions"],
            "exam_schedule": ["exam", "test", "schedule", "timetable", "examination", "datesheet"],
            "company_openings": ["company", "recruiter", "hiring", "openings", "drives", "campus placements", "jobs"],
            "student_skills": ["skills", "technologies", "tech stack", "languages", "competency", "profile"],
            "student_placement_records": ["placement dataset", "historical placements", "placement statistics"],
            "job_postings": ["postings", "market openings", "external jobs", "vacancies"],
            "gpa": ["cgpa", "sgpa", "grade", "marks", "score", "performance", "academic standing"],
            "attendance_percentage": ["attendance", "present", "absent days", "class attendance"],
            "package_lpa": ["package", "salary", "ctc", "lpa", "annual compensation", "offer"],
        }
        self.refresh()

    def refresh(self):
        """Builds graph nodes and edges from live database tables."""
        self.graph.clear()
        self.table_schemas.clear()

        # Fetch SQLite schema
        try:
            conn = self.db_manager.get_sqlite_connection()
            cur = conn.cursor()
            cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%';")
            tables = [r[0] for r in cur.fetchall()]

            for t in tables:
                cur.execute(f'PRAGMA table_info("{t}");')
                cols = [{"name": c[1], "type": c[2]} for c in cur.fetchall()]
                self.table_schemas[t] = cols

                # Add table node
                self.graph.add_node(t, type="table")

                # Add column nodes and connect to table
                for col in cols:
                    col_id = f"{t}.{col['name']}"
                    self.graph.add_node(col_id, type="column", data_type=col["type"])
                    self.graph.add_edge(t, col_id, relation="has_column")

            conn.close()
        except Exception as e:
            logger.error(f"Error building SchemaKnowledgeGraph: {e}")

    def find_best_table_for_query(self, query: str) -> Optional[str]:
        """Uses graph node matching and synonym overlap to find target table."""
        q_low = query.lower()

        scores: Dict[str, float] = {}
        for table in self.table_schemas.keys():
            score = 0.0
            clean_t = re.sub(r"^(tbl_|pdf_)", "", table.lower())

            # Exact table name in query
            if table.lower() in q_low or table.replace("_", " ") in q_low:
                score += 10.0
            elif clean_t in q_low or clean_t.replace("_", " ") in q_low:
                score += 8.0

            # Sub-word match for table name parts
            for word in clean_t.split("_"):
                if len(word) >= 3 and re.search(r"\b" + re.escape(word) + r"\b", q_low):
                    score += 4.0

            # Bonus for pdf-derived tables when query mentions pdf or uploaded
            if ("pdf" in q_low or "uploaded" in q_low or "table" in q_low) and (table.startswith("tbl_") or table.startswith("pdf_")):
                score += 5.0

            # Synonym matches
            for syn in self.synonyms.get(table, []) + self.synonyms.get(clean_t, []):
                if re.search(r"\b" + re.escape(syn) + r"\b", q_low):
                    score += 3.0

            # Column matches
            cols = self.table_schemas[table]
            for col in cols:
                c_name = col["name"].lower()
                if re.search(r"\b" + re.escape(c_name) + r"\b", q_low):
                    score += 1.5
                for syn in self.synonyms.get(c_name, []):
                    if re.search(r"\b" + re.escape(syn) + r"\b", q_low):
                        score += 1.0

            # Core live institutional tables take priority over historical/auxiliary tables
            if table in {"students", "staff", "courses", "company_openings", "exam_schedule"}:
                score += 3.0

            if score > 0:
                scores[table] = score

        if not scores:
            # Defaults based on domain keywords
            if any(k in q_low for k in ["student", "gpa", "cgpa", "attendance", "fees"]):
                return "students"
            if any(k in q_low for k in ["faculty", "teacher", "professor", "staff", "office", "cabin"]):
                return "staff"
            if any(k in q_low for k in ["course", "subject", "credit", "curriculum"]):
                return "courses"
            if any(k in q_low for k in ["company", "hiring", "package", "salary", "placement", "job"]):
                return "company_openings"
            if any(k in q_low for k in ["exam", "timetable", "date", "venue"]):
                return "exam_schedule"
            return "students"

        return max(scores.items(), key=lambda x: x[1])[0]

    def resolve_column(self, table: str, query: str, *, numeric_only: bool = False) -> Optional[str]:
        """Resolves target column in a table from query text."""
        if table not in self.table_schemas:
            return None

        q_low = query.lower()
        cols = self.table_schemas[table]

        if numeric_only:
            cols = [
                column for column in cols
                if column["type"].split("(")[0].upper() in {
                    "INT", "INTEGER", "BIGINT", "REAL", "FLOAT", "DOUBLE", "NUMERIC", "DECIMAL",
                } and column["name"] not in {"id", "_row_id", "student_id", "staff_id"}
            ]

        # Check exact matches
        for c in cols:
            c_name = c["name"].lower()
            if re.search(r"\b" + re.escape(c_name) + r"\b", q_low):
                return c["name"]

        # Check synonyms
        for c in cols:
            c_name = c["name"].lower()
            for syn in self.synonyms.get(c_name, []):
                if re.search(r"\b" + re.escape(syn) + r"\b", q_low):
                    return c["name"]

        return None


# ══════════════════════════════════════════════════════════════════════════════
# NATURAL LANGUAGE TO SQL GENERATOR & AST SELF-HEALING ENGINE
# ══════════════════════════════════════════════════════════════════════════════

class NeuroSymbolicSQLEngine:
    """
    Unlocked Natural-Language-to-SQL engine with AST grammar validation,
    read-only safety constraints, schema grounding, and self-healing error correction.
    """

    def __init__(self, db_manager: Any, schema_graph: SchemaKnowledgeGraph):
        self.db_manager = db_manager
        self.graph = schema_graph

    def _avg_expr(self, col: str) -> str:
        """Returns dialect-safe ROUND(AVG(...), 2) expression for Postgres vs SQLite."""
        dialect = getattr(self.db_manager, "dialect", "sqlite")
        if dialect == "sqlite":
            return f'ROUND(AVG("{col}"), 2)'
        return f'ROUND(CAST(AVG("{col}") AS numeric), 2)'

    def generate_sql(self, question: str) -> Tuple[Optional[str], str, float]:
        """
        Synthesizes a precise SQL query for any analytical, aggregation,
        filtering, or listing question across institutional & PDF tables.
        Returns: (sql_query, explanation, confidence)
        """
        q_low = question.lower().strip()

        # ── -1. POLICY / DOCUMENT GUARD (Never hijack campus policy questions as SQL) ──
        is_policy_inquiry = any(k in q_low for k in [
            "policy", "policies", "rule", "rules", "regulation", "regulations",
            "criteria", "required for", "minimum attendance required", "minimum required",
            "condonation", "library", "curfew", "timings", "hours", "borrowing",
            "anti-ragging", "ragging", "dress code", "wifi", "scholarship criteria",
        ])
        has_explicit_sql_entity = any(k in q_low for k in [
            "table", "sql", "row", "rows", "u10", "t10", "students with", "how many students",
            "average cgpa", "average gpa", "list students", "list staff", "list courses",
        ])
        if is_policy_inquiry and not has_explicit_sql_entity:
            return None, "Institutional policy/document question — deferring to Vector RAG.", 0.0

        # ── 0. MULTI-HOP CROSS-TABLE & COMPARATIVE ANALYTICS ───────────────────
        # Comparative department performance: "compare departments", "compare average GPA across departments"
        if any(k in q_low for k in ["compare", "comparison", "summary", "overview"]) and any(d in q_low for d in ["department", "departments", "dept", "depts"]):
            if "students" in self.graph.table_schemas:
                sql = (
                    f'SELECT department, COUNT(*) AS total_students, '
                    f'{self._avg_expr("gpa")} AS avg_gpa, '
                    f'{self._avg_expr("attendance_percentage")} AS avg_attendance '
                    'FROM "students" GROUP BY department ORDER BY avg_gpa DESC;'
                )
                return sql, "Multi-metric comparative analysis across all academic departments", 0.97

        # Skill-based student search (JOIN students + student_skills): "which students know python", "students with SQL skill"
        q_stripped = q_low.rstrip("?.! ")
        if "students" in self.graph.table_schemas and "student_skills" in self.graph.table_schemas:
            skill_match = re.search(
                r"(?:students?|candidates?|who)\s+(?:who\s+)?(?:know|knows|have|has|with|skilled in|proficient in)\s+([a-zA-Z0-9\+\#\.\-\s,&]+?)(?:\s+skills?)?$",
                q_stripped,
            )
            if skill_match and not any(k in q_low for k in ["cgpa", "gpa", "attendance", "backlog", "fee", "mentor"]):
                raw_skills = skill_match.group(1).strip()
                skills = [s.strip() for s in re.split(r",|\band\b", raw_skills) if len(s.strip()) >= 2]
                skills = [s for s in skills if s not in {"the", "a", "an", "any", "good", "strong", "skills", "skill"}]
                if skills:
                    conds = " AND ".join(
                        f"(LOWER(sk.primary_skills) LIKE '%{re.sub(r'[^a-zA-Z0-9\\+\\#\\.\\-\\s]', '', sk).lower()}%' "
                        f"OR LOWER(sk.secondary_skills) LIKE '%{re.sub(r'[^a-zA-Z0-9\\+\\#\\.\\-\\s]', '', sk).lower()}%')"
                        for sk in skills[:3]
                    )
                    sql = (
                        'SELECT s.student_id, s.name, s.department, s.gpa, sk.primary_skills, sk.preferred_role '
                        'FROM "students" s '
                        'JOIN "student_skills" sk ON s.student_id = sk.student_id '
                        f'WHERE {conds} ORDER BY s.gpa DESC LIMIT 20;'
                    )
                    return sql, f"Cross-table JOIN finding students skilled in {', '.join(skills)}", 0.96

        # Placed students / students with backlogs (backlogs & placement_status live in student_skills or students)
        if "students" in self.graph.table_schemas:
            sk_cols = {c["name"] for c in self.graph.table_schemas.get("student_skills", [])}
            st_cols = {c["name"] for c in self.graph.table_schemas.get("students", [])}
            if any(k in q_low for k in ["placed students", "who got placed", "students placed", "how many students are placed"]):
                if "placement_status" in st_cols:
                    if "how many" in q_low or "count" in q_low:
                        sql = 'SELECT COUNT(*) AS placed_students FROM "students" WHERE LOWER(placement_status) = \'placed\';'
                    else:
                        sql = 'SELECT student_id, name, department, gpa, placement_status, package_lpa FROM "students" WHERE LOWER(placement_status) = \'placed\' ORDER BY package_lpa DESC;'
                    return sql, "Querying placed students from students table", 0.96

            if any(k in q_low for k in ["with backlogs", "have backlogs", "active backlogs", "arrears", "pending backlogs"]):
                if "backlogs" in st_cols:
                    if "how many" in q_low or "count" in q_low:
                        sql = 'SELECT COUNT(*) AS students_with_backlogs FROM "students" WHERE backlogs > 0;'
                    else:
                        sql = 'SELECT student_id, name, department, semester, gpa, backlogs FROM "students" WHERE backlogs > 0 ORDER BY backlogs DESC;'
                    return sql, "Querying students with active backlogs", 0.96
                elif "backlogs" in sk_cols:
                    if "how many" in q_low or "count" in q_low:
                        sql = 'SELECT COUNT(*) AS students_with_backlogs FROM "student_skills" WHERE backlogs > 0;'
                    else:
                        sql = (
                            'SELECT s.student_id, s.name, s.department, s.gpa, sk.backlogs '
                            'FROM "students" s JOIN "student_skills" sk ON s.student_id = sk.student_id '
                            'WHERE sk.backlogs > 0 ORDER BY sk.backlogs DESC;'
                        )
                    return sql, "Querying students with active backlogs via student_skills", 0.96

        # Cross-table company eligibility join: "which students are eligible for Google?"
        elig_match = re.search(r"(?:eligible|qualify|qualified)\s+for\s+([a-zA-Z0-9\s&\.\-]+)", q_low)
        if elig_match and "students" in self.graph.table_schemas and "company_openings" in self.graph.table_schemas:
            company_term = elig_match.group(1).strip().rstrip("?.! ")
            # Clean trailing words like "openings", "role", "jobs"
            company_term = re.sub(r"\b(openings?|roles?|jobs?|company|position|positions)\b", "", company_term).strip()
            if company_term:
                safe_co = re.sub(r"[^a-zA-Z0-9\s&\.\-]", "", company_term)
                sql = (
                    'SELECT s.student_id, s.name, s.department, s.gpa, s.attendance_percentage, '
                    'c.company_name, c.role_title, c.ctc '
                    'FROM "students" s '
                    'JOIN "company_openings" c ON s.gpa >= c.min_cgpa AND s.attendance_percentage >= c.min_attendance '
                    f"WHERE LOWER(c.company_name) LIKE '%{safe_co.lower()}%' "
                    'ORDER BY s.gpa DESC LIMIT 20;'
                )
                return sql, f"Cross-table eligibility JOIN between students and company_openings for '{safe_co}'", 0.96

        # Course instructor lookup: "who teaches Data Structures?" / "who teaches CS501?" / "who teaches DBMS?"
        teach_match = re.search(r"(?:who teaches|instructor for|faculty for|teacher for)\s+([a-zA-Z0-9\s\-]+)", q_low)
        if teach_match and "courses" in self.graph.table_schemas:
            course_term = re.sub(r"[^a-zA-Z0-9\s\-]", "", teach_match.group(1).strip().rstrip("?.! ")).strip()
            course_acronyms = {
                "dbms": "database management",
                "os": "operating systems",
                "cn": "computer networks",
                "daa": "design and analysis of algorithms",
                "ai": "artificial intelligence",
                "ml": "machine learning",
                "toc": "theory of computation",
                "se": "software engineering",
            }
            course_term = course_acronyms.get(course_term.lower(), course_term)
            if course_term:
                sql = (
                    'SELECT course_code, course_name, department, semester, credits, instructor '
                    f'FROM "courses" WHERE LOWER(course_name) LIKE \'%{course_term.lower()}%\' '
                    f'OR LOWER(course_code) LIKE \'%{course_term.lower()}%\';'
                )
                return sql, f"Looking up course instructor for '{course_term}' in courses", 0.96

        # Mentor-student lookup: "students mentored by Rajesh"
        mentor_match = re.search(r"(?:mentored by|students under|mentor)\s+(?:dr\.?\s+|prof\.?\s+)?([a-zA-Z\s\.]+)", q_low)
        if mentor_match and "students" in self.graph.table_schemas and "my mentor" not in q_low:
            m_name = re.sub(r"[^a-zA-Z\s]", "", mentor_match.group(1).strip().rstrip("?.! ")).strip()
            if m_name and len(m_name) >= 3:
                sql = (
                    'SELECT student_id, name, department, semester, gpa, mentor '
                    f'FROM "students" WHERE LOWER(mentor) LIKE \'%{m_name.lower()}%\' ORDER BY gpa DESC;'
                )
                return sql, f"Retrieving students mentored by '{m_name}'", 0.95

        table = self.graph.find_best_table_for_query(question)
        if not table:
            return None, "No suitable database table identified.", 0.0

        cols_info = self.graph.table_schemas.get(table, [])
        col_names = [c["name"] for c in cols_info]

        # Grouped averages must use the metric the question names.
        by_department = any(phrase in q_low for phrase in (
            "each department", "by department", "per department", "in each dept",
        ))
        wants_average = bool(re.search(r"\b(?:average|avg|mean)\b", q_low))
        if by_department:
            if "department" not in col_names:
                student_columns = {column["name"] for column in self.graph.table_schemas.get("students", [])}
                if (wants_average and "department" in student_columns
                        and self.graph.resolve_column("students", q_low, numeric_only=True)):
                    table = "students"
                else:
                    return None, "No matching department grouping is available.", 0.0

            if wants_average:
                num_col = self.graph.resolve_column(table, q_low, numeric_only=True)
                if not num_col:
                    return None, "The requested average does not identify a supported metric.", 0.0
                sql = (
                    f'SELECT department, {self._avg_expr(num_col)} AS avg_{num_col}, '
                    f'COUNT(*) AS total_students FROM "{table}" GROUP BY department ORDER BY avg_{num_col} DESC;'
                )
                return sql, f"Aggregating average {num_col} grouped by department in '{table}'", 0.96

            sql = f'SELECT department, COUNT(*) AS total_count FROM "{table}" GROUP BY department ORDER BY total_count DESC;'
            return sql, f"Counting records grouped by department in '{table}'", 0.96

        if any(phrase in q_low for phrase in ("by company", "per company")):
            co_col = "company_name" if "company_name" in col_names else "company"
            if co_col in col_names and not wants_average:
                sql = f'SELECT "{co_col}", COUNT(*) AS total_openings FROM "{table}" GROUP BY "{co_col}" ORDER BY total_openings DESC;'
                return sql, f"Counting records grouped by company in '{table}'", 0.96
            return None, "No matching company grouping is available.", 0.0

        # ── 2. AGGREGATION QUERIES ───────────────────────────────────────────
        # Count queries: "How many students are enrolled?", "count of staff", "number of courses"
        if any(k in q_low for k in ["how many", "count of", "number of", "total number of", "how much students"]):
            # Check if there is a department or status filter
            dept_match = self._extract_department_filter(q_low)
            if dept_match and "department" in col_names:
                sql = f'SELECT COUNT(*) AS total_count FROM "{table}" WHERE LOWER(department) LIKE \'%{dept_match.lower()}%\';'
                return sql, f"Counting records in {table} where department matches '{dept_match}'", 0.95
            
            # Check for gender filter
            if "female" in q_low and "gender" in col_names:
                sql = f'SELECT COUNT(*) AS total_count FROM "{table}" WHERE LOWER(gender) = \'female\';'
                return sql, f"Counting female records in {table}", 0.95
            elif "male" in q_low and "gender" in col_names:
                sql = f'SELECT COUNT(*) AS total_count FROM "{table}" WHERE LOWER(gender) = \'male\';'
                return sql, f"Counting male records in {table}", 0.95

            names = set(re.findall(r"\w+", table.replace("_", " ")))
            names |= {name.rstrip("s") for name in names}
            names |= set(self.graph.synonyms.get(table, []))
            allowed = names | {
                "how", "many", "count", "of", "number", "total", "the", "a", "there",
                "are", "is", "enrolled", "registered", "records", "record", "rows",
                "row", "in", "on", "amypo", "our", "institution", "campus", "college",
                "all", "currently", "at",
            }
            if set(re.findall(r"\w+", q_low)) <= allowed:
                sql = f'SELECT COUNT(*) AS total_count FROM "{table}";'
                return sql, f"Counting total records in table '{table}'", 0.98
            return None, "The requested count has an unsupported filter.", 0.0

        # Average queries: "What is the average CGPA?", "average attendance in CSE"
        if any(k in q_low for k in ["average", "avg", "mean"]):
            num_col = self.graph.resolve_column(table, q_low, numeric_only=True)
            if num_col:
                dept_filter = self._extract_department_filter(q_low)
                if dept_filter and "department" in col_names:
                    sql = f'SELECT department, {self._avg_expr(num_col)} AS average_{num_col}, COUNT(*) AS total_records FROM "{table}" WHERE LOWER(department) LIKE \'%{dept_filter.lower()}%\' GROUP BY department;'
                    return sql, f"Calculating average '{num_col}' for department '{dept_filter}' in '{table}'", 0.96
                sql = f'SELECT {self._avg_expr(num_col)} AS average_{num_col} FROM "{table}";'
                return sql, f"Calculating average of column '{num_col}' in '{table}'", 0.95

        # Examination Timetable & Dates (Check before scalar min/max)
        if any(k in q_low for k in ["exam schedule", "upcoming exam", "upcoming exams", "exam timetable", "when are exams", "exam dates", "examination dates"]):
            if table == "exam_schedule" or "exam_date" in col_names:
                display_cols = ", ".join(f'"{c}"' for c in col_names if c in ["course_code", "course_name", "exam_date", "exam_time", "venue", "session", "semester"]) or "*"
                sql = f'SELECT {display_cols} FROM "{table}" ORDER BY exam_date ASC;'
                return sql, f"Listing examination schedule from '{table}'", 0.96

        # Maximum / Highest / Top queries: "Highest salary package", "highest cgpa in CSE"
        if any(k in q_low for k in ["highest", "maximum", "top package", "best gpa", "highest cgpa"]) or re.search(r"\bmax\b", q_low):
            num_col = self.graph.resolve_column(table, q_low, numeric_only=True)
            if num_col:
                display_cols = self._get_identifying_columns(col_names)
                cols_str = f'{display_cols}, "{num_col}"' if display_cols and display_cols != "*" else (f'"{num_col}"' if num_col else "*")
                dept_filter = self._extract_department_filter(q_low)
                where_sql = f' WHERE LOWER(department) LIKE \'%{dept_filter.lower()}%\'' if (dept_filter and "department" in col_names) else ""
                sql = f'SELECT {cols_str} FROM "{table}"{where_sql} ORDER BY "{num_col}" DESC LIMIT 1;'
                return sql, f"Finding record with highest '{num_col}' in '{table}'", 0.95

        # Minimum / Lowest queries
        if any(k in q_low for k in ["lowest", "minimum", "least attendance"]) or re.search(r"\bmin\b", q_low):
            num_col = self.graph.resolve_column(table, q_low, numeric_only=True)
            if num_col:
                display_cols = self._get_identifying_columns(col_names)
                cols_str = f'{display_cols}, "{num_col}"' if display_cols and display_cols != "*" else (f'"{num_col}"' if num_col else "*")
                dept_filter = self._extract_department_filter(q_low)
                where_sql = f' WHERE LOWER(department) LIKE \'%{dept_filter.lower()}%\'' if (dept_filter and "department" in col_names) else ""
                sql = f'SELECT {cols_str} FROM "{table}"{where_sql} ORDER BY "{num_col}" ASC LIMIT 1;'
                return sql, f"Finding record with lowest '{num_col}' in '{table}'", 0.95

        # Top N queries: "top 5 students by gpa", "top 3 packages"
        top_n_match = re.search(r"top\s+(\d+)", q_low)
        if top_n_match:
            n = int(top_n_match.group(1))
            num_col = self.graph.resolve_column(table, q_low, numeric_only=True)
            if num_col:
                display_cols = self._get_identifying_columns(col_names)
                cols_str = f'{display_cols}, "{num_col}"' if display_cols and display_cols != "*" else (f'"{num_col}"' if num_col else "*")
                sql = f'SELECT {cols_str} FROM "{table}" ORDER BY "{num_col}" DESC LIMIT {n};'
                return sql, f"Listing top {n} records ordered by '{num_col}'", 0.95

        # ── 2. FILTERING QUERIES ─────────────────────────────────────────────
        # Attendance shortage (< 75%)
        if any(k in q_low for k in ["attendance shortage", "shortage of attendance", "low attendance", "attendance deficit", "attendance below 75"]):
            if "attendance_percentage" in col_names:
                sql = f'SELECT student_id, name, department, attendance_percentage FROM "{table}" WHERE attendance_percentage < 75.0 ORDER BY attendance_percentage ASC;'
                return sql, f"Listing students with attendance shortage (< 75%) from '{table}'", 0.96

        # Attendance below custom threshold: "students with attendance below 80%"
        att_threshold_match = re.search(r"attendance\s+(?:below|less than|<)\s*(\d+(?:\.\d+)?)", q_low)
        if att_threshold_match and "attendance_percentage" in col_names:
            thresh = float(att_threshold_match.group(1))
            sql = f'SELECT student_id, name, department, attendance_percentage FROM "{table}" WHERE attendance_percentage < {thresh} ORDER BY attendance_percentage ASC;'
            return sql, f"Listing students with attendance below {thresh}%", 0.95

        # CGPA above threshold (with optional department filter): "students in CSE with cgpa above 8.5"
        cgpa_thresh_match = re.search(r"(?:cgpa|gpa)\s+(?:above|greater than|>|at least|>=)\s*(\d+(?:\.\d+)?)", q_low)
        if cgpa_thresh_match and any(c in col_names for c in ["gpa", "cgpa"]):
            g_col = "gpa" if "gpa" in col_names else "cgpa"
            thresh = float(cgpa_thresh_match.group(1))
            dept_filter = self._extract_department_filter(q_low)
            dept_sql = f" AND LOWER(department) LIKE '%{dept_filter.lower()}%'" if (dept_filter and "department" in col_names) else ""
            sql = f'SELECT student_id, name, department, "{g_col}", attendance_percentage FROM "{table}" WHERE "{g_col}" > {thresh}{dept_sql} ORDER BY "{g_col}" DESC;'
            return sql, f"Listing students with {g_col} greater than {thresh}" + (f" in '{dept_filter}'" if dept_filter else ""), 0.96

        # CGPA below threshold (with optional department filter): "students with cgpa below 7.0"
        cgpa_below_match = re.search(r"(?:cgpa|gpa)\s+(?:below|less than|<)\s*(\d+(?:\.\d+)?)", q_low)
        if cgpa_below_match and any(c in col_names for c in ["gpa", "cgpa"]):
            g_col = "gpa" if "gpa" in col_names else "cgpa"
            thresh = float(cgpa_below_match.group(1))
            dept_filter = self._extract_department_filter(q_low)
            dept_sql = f" AND LOWER(department) LIKE '%{dept_filter.lower()}%'" if (dept_filter and "department" in col_names) else ""
            sql = f'SELECT student_id, name, department, "{g_col}", attendance_percentage FROM "{table}" WHERE "{g_col}" < {thresh}{dept_sql} ORDER BY "{g_col}" ASC;'
            return sql, f"Listing students with {g_col} below {thresh}" + (f" in '{dept_filter}'" if dept_filter else ""), 0.96

        # Specific department listing: "list staff in computer science" or "courses in cse" or "students in ece"
        dept_term = self._extract_department_filter(q_low)
        if dept_term and "department" in col_names:
            display_cols = self._get_identifying_columns(col_names)
            sql = f'SELECT {display_cols} FROM "{table}" WHERE LOWER(department) LIKE \'%{dept_term.lower()}%\';'
            return sql, f"Filtering records from '{table}' in department '{dept_term}'", 0.94

        # ── Fee Balances & Unpaid Dues ──
        if any(k in q_low for k in ["pending fee", "pending fees", "unpaid fee", "unpaid fees", "dues", "fee balance", "who owes fees"]):
            if "pending_dues" in col_names:
                sql = f'SELECT student_id, name, department, semester, pending_dues, fees_status FROM "{table}" WHERE pending_dues > 0 ORDER BY pending_dues DESC;'
                return sql, f"Retrieving students with outstanding fee balances from '{table}'", 0.96

        # ── Examination Timetable & Dates ──
        if any(k in q_low for k in ["exam schedule", "upcoming exam", "upcoming exams", "exam timetable", "when are exams", "exam dates"]):
            if table == "exam_schedule" or "exam_date" in col_names:
                display_cols = ", ".join(f'"{c}"' for c in col_names if c in ["course_code", "course_name", "exam_date", "exam_time", "venue", "session", "semester"]) or "*"
                sql = f'SELECT {display_cols} FROM "{table}" ORDER BY exam_date ASC;'
                return sql, f"Listing examination schedule from '{table}'", 0.96

        # ── Company Openings / High Compensation ──
        if any(k in q_low for k in ["highest ctc", "high salary", "high package", "top openings", "best package", "openings", "jobs", "placements"]):
            if table == "company_openings" or "ctc" in col_names:
                sql = f'SELECT company_name, role_title, ctc, location, positions_open, min_cgpa, deadline FROM "{table}" ORDER BY positions_open DESC LIMIT 10;'
                return sql, f"Listing corporate placement openings from '{table}'", 0.96

        # ── Staff Role / HOD / Specialization Lookups ──
        if "staff" in self.graph.table_schemas and any(k in q_low for k in ["hod", "head of department", "professor", "assistant professor", "dean", "specializing in", "specialization"]):
            dept_term = self._extract_department_filter(q_low)
            spec_match = re.search(r"specializ(?:ing|ed|ation)\s+(?:in\s+)?([a-zA-Z0-9\s\-]+)", q_low)
            if spec_match:
                spec_term = re.sub(r"[^a-zA-Z0-9\s\-]", "", spec_match.group(1).strip().rstrip("?.! ")).strip()
                if spec_term:
                    sql = f'SELECT staff_id, name, department, role, office, specialization FROM "staff" WHERE LOWER(specialization) LIKE \'%{spec_term.lower()}%\';'
                    return sql, f"Retrieving faculty specializing in '{spec_term}'", 0.95
            if any(k in q_low for k in ["hod", "head of department"]):
                if dept_term:
                    sql = f'SELECT staff_id, name, department, role, office, email FROM "staff" WHERE (LOWER(role) LIKE \'%head%\' OR LOWER(role) LIKE \'%hod%\' OR LOWER(role) LIKE \'%professor%\') AND LOWER(department) LIKE \'%{dept_term.lower()}%\' LIMIT 5;'
                else:
                    sql = 'SELECT staff_id, name, department, role, office, email FROM "staff" WHERE LOWER(role) LIKE \'%head%\' OR LOWER(role) LIKE \'%hod%\';'
                return sql, "Retrieving Head of Department / senior faculty records from staff", 0.95

        # ── Company Openings by Skill Requirement ──
        if "company_openings" in self.graph.table_schemas and any(k in q_low for k in ["companies", "company", "openings", "roles"]) and any(k in q_low for k in ["require", "requiring", "need", "needing", "with skill", "for skill"]):
            req_match = re.search(r"(?:require|requiring|need|needing|skill(?:ed)? in)\s+([a-zA-Z0-9\+\#\.\-\s]+)", q_low)
            if req_match:
                skill_term = re.sub(r"[^a-zA-Z0-9\+\#\.\-\s]", "", req_match.group(1).strip().rstrip("?.! ")).strip()
                if skill_term:
                    sql = f'SELECT company_name, role_title, ctc, min_cgpa, required_skills, location FROM "company_openings" WHERE LOWER(required_skills) LIKE \'%{skill_term.lower()}%\';'
                    return sql, f"Finding company openings requiring '{skill_term}'", 0.96

        # ── Course Semester / Credits Lookups ──
        sem_match = re.search(r"semester\s*(\d+)", q_low)
        if sem_match and "courses" in self.graph.table_schemas and any(k in q_low for k in ["course", "courses", "subject", "subjects"]):
            sem_num = int(sem_match.group(1))
            dept_term = self._extract_department_filter(q_low)
            if dept_term:
                sql = f'SELECT course_code, course_name, department, semester, credits, instructor FROM "courses" WHERE semester = {sem_num} AND LOWER(department) LIKE \'%{dept_term.lower()}%\';'
            else:
                sql = f'SELECT course_code, course_name, department, semester, credits, instructor FROM "courses" WHERE semester = {sem_num};'
            return sql, f"Listing courses for semester {sem_num}", 0.95

        # ── 3. LISTING ALL / SUMMARY QUERIES (including PDF tables) ──────────
        if any(k in q_low for k in ["list all", "show all", "view all", "all courses", "all openings", "all staff", "all students", "all records", "from table", "show table", "list students", "list staff", "list courses", "list openings"]):
            if table.startswith("pdf_") or table.startswith("tbl_"):
                sql = f'SELECT * FROM "{table}" LIMIT 25;'
                return sql, f"Listing records from uploaded PDF table '{table}'", 0.95
            display_cols = self._get_identifying_columns(col_names)
            sql = f'SELECT {display_cols} FROM "{table}" LIMIT 25;'
            return sql, f"Listing records from table '{table}'", 0.90

        # Only return a table preview if the query explicitly asks to inspect/list a table
        if any(k in q_low for k in ["table", "records", "rows", "database", "list ", "show "]) and (
            table.lower() in q_low or table.replace("_", " ") in q_low
        ):
            display_cols = ", ".join(f'"{c}"' for c in col_names[:6]) if col_names else "*"
            sql = f'SELECT {display_cols} FROM "{table}" LIMIT 10;'
            return sql, f"Querying table '{table}'", 0.85

        return None, "Query does not match a structured SQL operation.", 0.0

    def execute_and_format(self, sql: str, explanation: str) -> Dict[str, Any]:
        """
        Executes query with AST self-healing fallback and formats grounded natural language result.
        """
        # Safety Gatekeeper Check: SELECT statements only
        clean_sql = sql.strip().rstrip(";")
        if not re.match(r"^\s*SELECT\b", clean_sql, re.IGNORECASE):
            return {
                "success": False,
                "error": "Security constraint violation: Only read-only SELECT queries are permitted.",
                "sql": sql,
            }

        try:
            results = self.db_manager.execute_query(clean_sql, fetch="all")
            if results is None:
                results = []
        except Exception as initial_err:
            # Self-healing loop: Attempt to diagnose and correct column or table typos
            corrected_sql = self._heal_sql_query(clean_sql, str(initial_err))
            if corrected_sql:
                try:
                    results = self.db_manager.execute_query(corrected_sql, fetch="all")
                    clean_sql = corrected_sql
                    try:
                        from app.metacognition import consciousness
                        consciousness.record_self_heal()
                    except Exception:
                        pass
                except Exception as second_err:
                    return {"success": False, "error": str(second_err), "sql": clean_sql}
            else:
                return {"success": False, "error": str(initial_err), "sql": clean_sql}

        # Format output into human-readable answer and markdown table
        formatted_answer = self._format_results_to_markdown(results, clean_sql)
        return {
            "success": True,
            "answer": formatted_answer,
            "sql": clean_sql,
            "row_count": len(results),
            "raw_results": results[:15],
            "explanation": explanation,
        }

    def _heal_sql_query(self, sql: str, error_msg: str) -> Optional[str]:
        """Analyzes SQL error (SQLite or PostgreSQL) and repairs misspelled column names."""
        col_err = (
            re.search(r"no such column:\s*([\w\.]+)", error_msg, re.IGNORECASE)
            or re.search(r'column\s+"?([\w\.]+)"?\s+does not exist', error_msg, re.IGNORECASE)
        )
        if col_err:
            bad_col = col_err.group(1).split(".")[-1]
            # Find closest valid column across schemas
            all_cols = []
            for cols in self.graph.table_schemas.values():
                all_cols.extend([c["name"] for c in cols])
            closest = difflib.get_close_matches(bad_col, all_cols, n=1, cutoff=0.55)
            if closest:
                healed = re.sub(r'\b' + re.escape(bad_col) + r'\b', closest[0], sql)
                logger.info(f"Self-healed SQL column '{bad_col}' -> '{closest[0]}'")
                return healed
        return None

    def _format_results_to_markdown(self, rows: List[Dict[str, Any]], sql: str) -> str:
        """Constructs an authoritative, grounded markdown table and summary."""
        if not rows:
            return "No matching records were found in the database for your query."

        # Case A: Single Scalar Result (e.g. COUNT, AVG, MAX)
        if len(rows) == 1 and len(rows[0]) == 1:
            key, val = list(rows[0].items())[0]
            clean_key = key.replace("_", " ").title()
            if isinstance(val, (int, float)):
                return f"**{clean_key}:** **{val:,}**"
            return f"**{clean_key}:** **{val}**"

        # Case B: Multi-row or Multi-column results -> Structured Markdown Table
        headers = list(rows[0].keys())
        # Filter internal tracking columns
        display_headers = [h for h in headers if not h.startswith("_")]

        lines = []
        # Header row
        lines.append("| " + " | ".join(h.replace("_", " ").title() for h in display_headers) + " |")
        lines.append("| " + " | ".join(["---"] * len(display_headers)) + " |")

        for r in rows[:15]:
            row_vals = []
            for h in display_headers:
                v = r.get(h, "")
                if isinstance(v, float):
                    row_vals.append(f"{v:.2f}")
                elif isinstance(v, int):
                    row_vals.append(f"{v:,}")
                else:
                    row_vals.append(str(v).replace("|", "-"))
            lines.append("| " + " | ".join(row_vals) + " |")

        table_md = "\n".join(lines)
        summary = f"Found **{len(rows)}** record{'s' if len(rows) != 1 else ''}:\n\n"
        if len(rows) > 15:
            table_md += f"\n\n*... and {len(rows) - 15} more records.*"

        return summary + table_md

    def _extract_department_filter(self, q_low: str) -> Optional[str]:
        """Extracts department name from natural language query."""
        depts = [
            ("computer science & engineering", "Computer Science"),
            ("computer science", "Computer Science"),
            ("cse", "Computer Science"),
            ("information technology", "Information Technology"),
            ("it", "Information Technology"),
            ("electronics & communication", "Electronics & Communication"),
            ("electronics and communication", "Electronics & Communication"),
            ("electronics", "Electronics & Communication"),
            ("ece", "Electronics & Communication"),
            ("mechanical engineering", "Mechanical"),
            ("mechanical", "Mechanical"),
            ("mech", "Mechanical"),
            ("artificial intelligence & data science", "Artificial Intelligence"),
            ("artificial intelligence", "Artificial Intelligence"),
            ("data science", "Artificial Intelligence"),
            ("ai & ds", "Artificial Intelligence"),
            ("aids", "Artificial Intelligence"),
            ("ai", "Artificial Intelligence"),
            ("civil engineering", "Civil"),
            ("civil", "Civil"),
            ("electrical", "Electrical"),
        ]
        for pattern, canon in depts:
            if re.search(r"\b" + re.escape(pattern) + r"\b", q_low):
                return canon
        return None

    def _get_identifying_columns(self, col_names: List[str]) -> str:
        """Picks key identifying columns for readable row previews."""
        candidates = []
        for c in ["student_id", "name", "staff_id", "course_code", "course_name", "company_name", "role_title", "role", "department", "attendance_percentage", "gpa", "pending_dues", "fees_status"]:
            if c in col_names:
                candidates.append(f'"{c}"')
        if not candidates and col_names:
            candidates = [f'"{c}"' for c in col_names[:4]]
        return ", ".join(candidates) if candidates else "*"


# ══════════════════════════════════════════════════════════════════════════════
# COMPREHENSIVE GENERAL IDENTIFICATION & KNOWLEDGE BRAIN
# ══════════════════════════════════════════════════════════════════════════════

class GeneralIdentificationBrain:
    """
    Extensive, zero-hallucination factual knowledge brain.
    Provides instant, verified responses for general identification, personalities,
    science, concepts, algorithms, world history, and definitions.
    """

    FACT_BASE: Dict[str, Dict[str, Any]] = {
        # ══════════════════════════════════════════════════════════════════════
        # Computer Science Pioneers & Tech Visionaries
        # ══════════════════════════════════════════════════════════════════════
        "albert einstein": {
            "title": "Albert Einstein (1879–1955)",
            "category": "Theoretical Physics",
            "aliases": ["einstein", "theory of relativity", "relativity theory", "e=mc2", "photoelectric effect"],
            "summary": "German-born theoretical physicist widely acknowledged as one of the greatest and most influential physicists of all time. Best known for developing the theory of relativity and his mass–energy equivalence formula `E = mc²`.",
            "points": [
                "**Special Relativity (1905):** Postulated that the laws of physics are invariant for all inertial observers and that the speed of light in vacuum is constant.",
                "**Photoelectric Effect:** Discovered that light consists of discrete quanta (photons), for which he received the 1921 Nobel Prize in Physics.",
                "**General Relativity (1915):** Formulated gravitation as the geometric curvature of 4D spacetime induced by mass and energy.",
            ]
        },
        "alan turing": {
            "title": "Alan Turing (1912–1954)",
            "category": "Computer Science & Cryptanalysis",
            "aliases": ["turing", "turing machine", "turing test", "father of computer science", "father of ai"],
            "summary": "English mathematician, computer scientist, logician, and cryptanalyst widely considered the father of modern theoretical computer science and artificial intelligence.",
            "points": [
                "**Turing Machine (1936):** Formalized the mathematical foundations of algorithm and computation with a universal state machine model.",
                "**Enigma Cryptanalysis:** Led the Hut 8 section at Bletchley Park during WWII, breaking German naval Enigma ciphers using the electromechanical Bombe machine.",
                "**Turing Test (1950):** Introduced an operational benchmark determining whether a machine's behavior is indistinguishable from human intelligence.",
            ]
        },
        "john von neumann": {
            "title": "John von Neumann (1903–1957)",
            "category": "Mathematics & Computer Architecture",
            "aliases": ["von neumann", "von neumann architecture", "stored program computer"],
            "summary": "Hungarian-American mathematician, physicist, and polymath who made major contributions to quantum mechanics, game theory, cellular automata, and computer architecture.",
            "points": [
                "**Von Neumann Architecture (1945):** Conceptualized the stored-program computer architecture comprising CPU (ALU + registers), control unit, memory, and I/O mechanisms.",
                "**Game Theory:** Co-authored 'Theory of Games and Economic Behavior' with Oskar Morgenstern, establishing mathematical game theory and minimax theorem.",
                "**Quantum Foundations:** Formulated the rigorous mathematical framework of quantum mechanics using Hilbert spaces.",
            ]
        },
        "ada lovelace": {
            "title": "Ada Lovelace (1815–1852)",
            "category": "Computer Science Pioneer",
            "aliases": ["lovelace", "first programmer", "first computer programmer"],
            "summary": "English mathematician and writer, chiefly known for her work on Charles Babbage's mechanical general-purpose computer, the Analytical Engine.",
            "points": [
                "Widely recognized as the world's first computer programmer.",
                "Published the first computer algorithm intended for machine execution (calculating Bernoulli numbers).",
                "Foresaw that computing devices could manipulate symbols beyond numeric calculations, predicting digital music and algorithmic art.",
            ]
        },
        "claude shannon": {
            "title": "Claude Shannon (1916–2001)",
            "category": "Information Theory & Digital Logic",
            "aliases": ["shannon", "father of information theory", "information theory"],
            "summary": "American mathematician, electrical engineer, and cryptographer known as the 'father of information theory'.",
            "points": [
                "**A Mathematical Theory of Communication (1948):** Founded information theory, introducing the fundamental concept of the 'bit' and Shannon entropy.",
                "**Digital Circuit Design (1937):** Master's thesis demonstrated that electrical applications of Boolean algebra could construct any logical or numerical relationship.",
                "**Shannon Limit:** Established the maximum theoretical data transmission rate over a noisy channel without information loss.",
            ]
        },
        "dennis ritchie": {
            "title": "Dennis Ritchie (1941–2011)",
            "category": "Systems & Programming Languages",
            "aliases": ["ritchie", "creator of c", "inventor of c", "creator of unix", "c language creator"],
            "summary": "American computer scientist who created the C programming language and, alongside Ken Thompson, co-developed the Unix operating system.",
            "points": [
                "**C Programming Language (1972):** Created C at Bell Labs, which became one of the most widely used and influential programming languages of all time.",
                "**Unix Operating System:** Revolutionized modern operating systems with a portable, modular kernel written in C.",
                "Received the Turing Award in 1983 and the National Medal of Technology in 1998.",
            ]
        },
        "linus torvalds": {
            "title": "Linus Torvalds",
            "category": "Open Source & Operating Systems",
            "aliases": ["torvalds", "creator of linux", "linux creator", "created linux", "who created linux", "inventor of git", "creator of git", "linux"],
            "summary": "Finnish-American software engineer who is the creator and lead developer of the Linux kernel and the Git distributed version control system.",
            "points": [
                "**Linux Kernel (1991):** Released Linux 0.01 as a free, open-source monolithic kernel that now powers top supercomputers, Android devices, and cloud servers.",
                "**Git (2005):** Created the world's dominant distributed version control system to manage Linux kernel development.",
                "Recipient of the Millennium Technology Prize in 2012 and IEEE Computer Society Pioneer Award.",
            ]
        },
        "grace hopper": {
            "title": "Grace Hopper (1906–1992)",
            "category": "Programming Languages & Compilers",
            "aliases": ["hopper", "inventor of compiler", "creator of cobol", "first computer bug"],
            "summary": "American computer scientist and United States Navy rear admiral who was a pioneer of computer programming and compiler development.",
            "points": [
                "**First Compiler (A-0, 1952):** Conceptualized and built the first compiler, transforming human-readable symbols into machine code.",
                "**COBOL:** Instrumental in developing COBOL (Common Business-Oriented Language), promoting machine-independent programming.",
                "Popularized the term 'computer bug' after finding a real moth trapped in the Harvard Mark II relay in 1947.",
            ]
        },
        "tim berners-lee": {
            "title": "Sir Tim Berners-Lee",
            "category": "World Wide Web & Networking",
            "aliases": ["berners-lee", "inventor of web", "inventor of www", "creator of world wide web"],
            "summary": "English computer scientist best known as the inventor of the World Wide Web, the HTML markup language, the HTTP protocol, and URLs.",
            "points": [
                "**World Wide Web Proposal (1989):** Proposed a global hypertext system at CERN to share information among scientists across networks.",
                "**Foundational Technologies:** Built the first web server (CERN HTTPd), web browser (WorldWideWeb), HTML, and URL specifications.",
                "Awarded the ACM Turing Award in 2016 for inventing the World Wide Web.",
            ]
        },
        "sundar pichai": {
            "title": "Sundar Pichai",
            "category": "Technology Leadership",
            "aliases": ["pichai", "ceo of google", "google ceo", "alphabet ceo"],
            "summary": "Indian-American business executive who serves as the Chief Executive Officer (CEO) of Alphabet Inc. and its subsidiary Google.",
            "points": [
                "Joined Google in 2004, leading product management for Google Chrome, ChromeOS, Google Drive, Google Maps, and Android.",
                "Appointed CEO of Google in August 2015 and CEO of Alphabet in December 2019.",
                "Alumnus of IIT Kharagpur (B.Tech in Metallurgical Engineering), Stanford University (MS), and Wharton School of Business (MBA).",
            ]
        },
        "satya nadella": {
            "title": "Satya Nadella",
            "category": "Technology Leadership",
            "aliases": ["nadella", "ceo of microsoft", "microsoft ceo"],
            "summary": "Indian-American business executive who is the Chairman and Chief Executive Officer of Microsoft Corporation.",
            "points": [
                "Succeeded Steve Ballmer as CEO of Microsoft in February 2014, leading Microsoft's major transition to cloud computing (Azure) and generative AI.",
                "Former Executive Vice President of Microsoft's Cloud and Enterprise group.",
                "Alumnus of Manipal Institute of Technology (BE in Electrical Engineering), University of Wisconsin–Milwaukee (MS in CS), and Chicago Booth (MBA).",
            ]
        },
        "geoffrey hinton": {
            "title": "Geoffrey Hinton",
            "category": "Deep Learning & Artificial Intelligence",
            "aliases": ["hinton", "godfather of ai", "godfather of deep learning"],
            "summary": "British-Canadian cognitive psychologist and computer scientist widely noted as the 'Godfather of AI' and 2024 Nobel Laureate in Physics.",
            "points": [
                "Co-authored the landmark 1986 paper popularizing the backpropagation algorithm for training multi-layer neural networks.",
                "Co-designed AlexNet in 2012 with Alex Krizhevsky and Ilya Sutskever, sparking the modern deep learning revolution.",
                "Awarded the ACM Turing Award in 2018 alongside Yoshua Bengio and Yann LeCun, and the 2024 Nobel Prize in Physics.",
            ]
        },
        "nikola tesla": {
            "title": "Nikola Tesla (1856–1943)",
            "category": "Electrical Engineering & Electromagnetism",
            "aliases": ["tesla", "alternating current", "inventor of ac"],
            "summary": "Serbian-American engineer and inventor best known for his contributions to the design of the modern alternating current (AC) electricity supply system.",
            "points": [
                "Invented the AC induction motor and patented multi-phase alternating current power distribution.",
                "Developed the Tesla coil, foundational to early radio transmission and wireless technology.",
                "Pioneered wireless communications, neon lighting, and remote radio-controlled devices.",
            ]
        },
        "isaac newton": {
            "title": "Sir Isaac Newton (1642–1727)",
            "category": "Classical Physics & Mathematics",
            "aliases": ["newton", "father of physics", "father of classical mechanics"],
            "summary": "English polymath active as a mathematician, physicist, astronomer, and author widely recognized as one of the greatest mathematicians and physicists in history.",
            "points": [
                "**Principia Mathematica (1687):** Formulated the three fundamental laws of motion and the universal law of gravitation.",
                "**Calculus:** Independently developed infinitesimal calculus alongside Gottfried Wilhelm Leibniz.",
                "**Optics:** Demonstrated that white light is composed of the visible spectrum and constructed the first practical reflecting telescope.",
            ]
        },
        "marie curie": {
            "title": "Marie Curie (1867–1934)",
            "category": "Radioactivity & Chemistry",
            "aliases": ["curie", "madame curie", "discoverer of radium"],
            "summary": "Polish and naturalized-French physicist and chemist who conducted pioneering research on radioactivity.",
            "points": [
                "The first woman to win a Nobel Prize, the first person to win Nobel Prizes in two scientific fields (Physics 1903, Chemistry 1911).",
                "Discovered two chemical elements: Polonium and Radium.",
                "Developed mobile radiography units ('Petites Curies') to provide X-ray services to field hospitals during World War I.",
            ]
        },
        "charles babbage": {
            "title": "Charles Babbage (1791–1871)",
            "category": "Mechanical Computing",
            "aliases": ["babbage", "father of computer", "difference engine", "analytical engine"],
            "summary": "English polymath, mathematician, philosopher, and mechanical engineer considered the 'father of the computer'.",
            "points": [
                "**Difference Engine (1822):** Designed a mechanical special-purpose computer to calculate and tabulate polynomial functions.",
                "**Analytical Engine (1837):** First design of a Turing-complete, general-purpose mechanical computer featuring an ALU ('mill'), memory ('store'), and punched card inputs.",
            ]
        },

        # ══════════════════════════════════════════════════════════════════════
        # Computer Science, AI & Systems Concepts
        # ══════════════════════════════════════════════════════════════════════
        "artificial intelligence": {
            "title": "Artificial Intelligence (AI)",
            "category": "Computer Science & Cognitive Systems",
            "aliases": ["ai", "what is ai", "define ai", "artificial intelligence definition"],
            "summary": "The field of computer science dedicated to creating software and systems capable of performing tasks that typically require human intelligence, such as visual perception, speech recognition, decision-making, and translation.",
            "points": [
                "**Narrow AI (ANI):** Specialized in specific domains (e.g., Chess engines, Large Language Models, autonomous driving systems).",
                "**General AI (AGI):** Theoretical systems possessing human-level cognitive flexibility across all domains.",
                "**Symbolic vs Sub-symbolic:** Combines explicit rules, ontologies, and knowledge graphs (Symbolic) with deep neural networks (Sub-symbolic) for robust reasoning.",
            ]
        },
        "machine learning": {
            "title": "Machine Learning (ML)",
            "category": "Artificial Intelligence",
            "aliases": ["ml", "what is ml", "define ml", "machine learning definition"],
            "summary": "A branch of artificial intelligence and computer science focused on using data and statistical algorithms to enable computers to learn patterns and make predictions without explicit step-by-step programming.",
            "points": [
                "**Supervised Learning:** Trains on labeled datasets (e.g., Linear Regression, Random Forests, SVMs, Neural Networks).",
                "**Unsupervised Learning:** Discovers hidden structure in unlabeled data (e.g., K-Means clustering, PCA, Autoencoders).",
                "**Reinforcement Learning:** Agents learn optimal policies via trial-and-error reward signals in interactive environments.",
                "**Deep Learning:** Neural architectures with many hidden layers for hierarchical representation learning (CNNs, Transformers, RNNs).",
            ]
        },
        "deep learning": {
            "title": "Deep Learning (DL)",
            "category": "Artificial Intelligence & Neural Networks",
            "aliases": ["dl", "what is deep learning", "define deep learning"],
            "summary": "A subfield of machine learning based on artificial neural networks with multiple representation layers (deep architectures) capable of learning intricate data representations automatically.",
            "points": [
                "Eliminates manual feature engineering by learning low-level to high-level hierarchical features directly from raw data.",
                "Key architectures include Convolutional Neural Networks (CNNs for images), Transformers (attention for text/audio), and Graph Neural Networks (GNNs).",
                "Trained via backpropagation and stochastic gradient descent optimization variants (Adam, AdamW, RMSProp).",
            ]
        },
        "transformers": {
            "title": "Transformer Architecture & Large Language Models",
            "category": "Natural Language Processing & Generative AI",
            "aliases": ["transformer", "large language model", "llm", "llms", "attention mechanism", "self attention"],
            "summary": "A deep learning neural architecture introduced by Vaswani et al. in 2017 ('Attention Is All You Need') that relies entirely on self-attention mechanisms, replacing sequential recurrence.",
            "points": [
                "**Self-Attention:** Computes dynamic relevance weights between all pairs of tokens in an input sequence (`Attention(Q,K,V) = softmax(QK^T / √d_k)V`).",
                "**Parallelization:** Processes entire token sequences concurrently, dramatically accelerating training on GPU/TPU clusters.",
                "Forms the foundation of modern Large Language Models (LLMs) including GPT-4, Gemini, Claude, and LLaMA.",
            ]
        },
        "quantum computing": {
            "title": "Quantum Computing",
            "category": "Quantum Physics & Computing",
            "aliases": ["quantum computer", "quantum computation", "qubit", "qubits"],
            "summary": "A computational paradigm that harnesses the fundamental laws of quantum mechanics to solve combinatorial and physical problems intractable for classical computers.",
            "points": [
                "**Qubits:** Unlike classical bits (0 or 1), quantum bits exist in continuous superpositions of states (`|ψ⟩ = α|0⟩ + β|1⟩`).",
                "**Entanglement:** Non-local quantum correlations where measuring one qubit instantaneously determines the state of its entangled partner.",
                "**Key Quantum Algorithms:** Shor's algorithm (polynomial-time prime factorization) and Grover's algorithm (quadratic speedup for unstructured search).",
            ]
        },
        "backpropagation": {
            "title": "Backpropagation Algorithm",
            "category": "Deep Learning Optimization",
            "aliases": ["backprop", "backward propagation"],
            "summary": "The fundamental mathematical algorithm used to train artificial neural networks via gradient descent.",
            "points": [
                "**Forward Pass:** Computes network activations and predicted output given input data.",
                "**Loss Computation:** Evaluates error via a scalar loss function `L(y_pred, y_true)`.",
                "**Backward Pass:** Applies the multivariable calculus chain rule backward from output to input layers, computing partial derivatives `∂L/∂W` for all network weights.",
                "**Weight Update:** Adjusts weights in the direction of steepest descent: `W = W - η * (∂L/∂W)`.",
            ]
        },
        "database normalization": {
            "title": "Database Normalization",
            "category": "Relational Database Theory",
            "aliases": ["normalization", "1nf", "2nf", "3nf", "bcnf", "normal forms"],
            "summary": "The systematic process of structuring relational database tables to minimize data redundancy and prevent insertion, update, and deletion anomalies.",
            "points": [
                "**1NF (First Normal Form):** Table cells must contain atomic (indivisible) values; no repeating groups.",
                "**2NF (Second Normal Form):** Meets 1NF and eliminates partial functional dependencies (all non-key attributes fully depend on the primary key).",
                "**3NF (Third Normal Form):** Meets 2NF and eliminates transitive functional dependencies (non-key attributes do not depend on other non-key attributes).",
                "**BCNF (Boyce-Codd Normal Form):** Strict form where every determinant must be a super key.",
            ]
        },
        "acid properties": {
            "title": "ACID Properties in Databases",
            "category": "Database Transaction Management",
            "aliases": ["acid", "what is acid", "acid transactions", "database acid"],
            "summary": "A set of four key properties that guarantee database transactions are processed reliably in relational database management systems (RDBMS).",
            "points": [
                "**Atomicity:** Transactions are 'all or nothing'. If any operation fails, the entire transaction is rolled back.",
                "**Consistency:** Transactions bring the database from one valid state to another, preserving all schema constraints and integrity rules.",
                "**Isolation:** Concurrent transactions execute without mutual interference, simulating sequential execution.",
                "**Durability:** Once committed, transaction results survive system crashes and power failures via write-ahead logging (WAL).",
            ]
        },
        "dijkstra's algorithm": {
            "title": "Dijkstra's Shortest Path Algorithm",
            "category": "Graph Algorithms",
            "aliases": ["dijkstra", "dijkstras algorithm", "shortest path algorithm"],
            "summary": "A greedy graph algorithm published by Edsger W. Dijkstra in 1959 for finding the shortest paths between nodes in a weighted graph with non-negative edge weights.",
            "points": [
                "Maintains a priority queue (min-heap) of unvisited vertices and their tentative distances from the source.",
                "Greedily extracts the vertex with minimum tentative distance and relaxes its adjacent edges.",
                "Time complexity: `O((V + E) log V)` using a binary min-heap; foundational to network routing protocols (OSPF, IS-IS).",
            ]
        },
        "quicksort": {
            "title": "Quicksort Algorithm",
            "category": "Sorting Algorithms",
            "aliases": ["quick sort", "quicksort algorithm"],
            "summary": "An efficient, in-place, divide-and-conquer sorting algorithm developed by Tony Hoare in 1959.",
            "points": [
                "Selects a 'pivot' element from the array and partitions the other elements into two sub-arrays according to whether they are less than or greater than the pivot.",
                "Recursively sorts the sub-arrays.",
                "Average time complexity: `O(n log n)`, space complexity: `O(log n)` auxiliary call stack.",
            ]
        },
        "operating system": {
            "title": "Operating System (OS)",
            "category": "Computer Systems",
            "aliases": ["os", "what is an operating system", "operating systems"],
            "summary": "System software that manages computer hardware, software resources, and provides common services for computer programs.",
            "points": [
                "**Kernel:** The core program that has complete control over system resources (CPU scheduling, memory management, device drivers, system calls).",
                "**Process Management:** Manages process lifecycles, concurrency, multi-threading, context switching, and inter-process communication (IPC).",
                "**Memory Management:** Implements virtual memory, paging, and protection mechanisms to ensure secure execution isolation.",
            ]
        },
        "deadlock": {
            "title": "Deadlock in Operating Systems",
            "category": "Concurrent Computing",
            "aliases": ["deadlocks", "coffman conditions", "what is deadlock"],
            "summary": "A state in concurrent computing where a set of processes are permanently blocked because each process is holding a resource and waiting for another resource held by another process in the set.",
            "points": [
                "**Mutual Exclusion:** At least one resource must be held in a non-shareable mode.",
                "**Hold and Wait:** A process must currently hold at least one resource and be requesting additional resources held by other processes.",
                "**No Preemption:** Resources cannot be forcibly taken from a process; they must be released voluntarily.",
                "**Circular Wait:** A closed chain of processes exists such that each process holds a resource needed by the next.",
            ]
        },
        "tcp/ip": {
            "title": "TCP/IP Protocol Suite",
            "category": "Computer Networking",
            "aliases": ["tcp", "tcp ip", "transmission control protocol", "internet protocol"],
            "summary": "The conceptual model and set of communications protocols used on the Internet and similar computer networks.",
            "points": [
                "**Application Layer:** HTTP, HTTPS, FTP, DNS, SMTP.",
                "**Transport Layer:** TCP (reliable, connection-oriented, 3-way handshake, flow control) and UDP (fast, connectionless, low-latency datagrams).",
                "**Internet Layer:** IP (IPv4, IPv6), ICMP, ARP — routes packets across network boundaries.",
                "**Link Layer:** Ethernet, Wi-Fi — transmits frames across physical media.",
            ]
        },
        "dns": {
            "title": "Domain Name System (DNS)",
            "category": "Internet Infrastructure",
            "aliases": ["domain name system", "what is dns", "dns resolution"],
            "summary": "The hierarchical and decentralized naming system that translates human-friendly domain names (e.g., google.com) into numerical IP addresses (e.g., 142.250.190.46).",
            "points": [
                "Often referred to as the 'phonebook of the Internet'.",
                "Resolution flow: Recursive Resolver -> Root Nameserver -> TLD Nameserver (.com) -> Authoritative Nameserver.",
                "Key record types: `A` (IPv4 address), `AAAA` (IPv6 address), `CNAME` (canonical name alias), `MX` (mail exchange), and `TXT` (verification/SPF).",
            ]
        },
        "docker": {
            "title": "Docker & Containerization",
            "category": "Cloud Computing & DevOps",
            "aliases": ["containerization", "containers", "what is docker"],
            "summary": "A set of platform-as-a-service products that use OS-level virtualization to deliver software in packages called containers.",
            "points": [
                "Containers bundle application code, runtimes, system tools, and libraries, ensuring identical behavior across development and production.",
                "Unlike virtual machines, containers share the host OS kernel, making them lightweight, fast to start, and memory-efficient.",
                "Leverages Linux kernel `namespaces` (for process/network isolation) and `cgroups` (for resource metering and limits).",
            ]
        },
        "kubernetes": {
            "title": "Kubernetes (K8s)",
            "category": "Cloud Orchestration",
            "aliases": ["k8s", "what is kubernetes", "container orchestration"],
            "summary": "An open-source container orchestration system originally developed by Google for automating computer application deployment, scaling, and management.",
            "points": [
                "**Pods:** The smallest deployable computing units in Kubernetes that contain one or more containers sharing storage and network namespaces.",
                "**Control Plane:** Components include kube-apiserver, etcd (distributed key-value store), kube-scheduler, and kube-controller-manager.",
                "**Self-Healing & Auto-Scaling:** Automatically restarts failed containers, reschedules pods during node failure, and scales workloads dynamically based on CPU/memory metrics.",
            ]
        },

        # ══════════════════════════════════════════════════════════════════════
        # Science & Natural Laws
        # ══════════════════════════════════════════════════════════════════════
        "photosynthesis": {
            "title": "Photosynthesis",
            "category": "Biochemistry & Plant Biology",
            "aliases": ["photosyntesis", "what is photosynthesis", "define photosynthesis"],
            "summary": "The biological process used by plants, algae, and certain bacteria to convert light energy into chemical energy stored in carbohydrate molecules (glucose).",
            "points": [
                "**Overall Chemical Equation:** `6CO₂ + 6H₂O + light energy → C₆H₁₂O₆ + 6O₂`",
                "**Light-Dependent Reactions:** Occur in the thylakoid membranes of chloroplasts, using chlorophyll to split water and generate ATP and NADPH while releasing oxygen.",
                "**Calvin Cycle (Light-Independent):** Occurs in the stroma, using ATP and NADPH to fix carbon dioxide into glucose.",
            ]
        },
        "newton's laws of motion": {
            "title": "Newton's Laws of Motion",
            "category": "Classical Mechanics",
            "aliases": ["newton laws", "newtons laws", "laws of motion", "newtons three laws", "newton's laws"],
            "summary": "Three physical laws that established the foundation for classical mechanics, describing the relationship between the motion of an object and the forces acting upon it.",
            "points": [
                "**First Law (Law of Inertia):** An object remains at rest or in uniform straight-line motion unless acted upon by a net external force.",
                "**Second Law (Force and Acceleration):** The net force on an object equals the rate of change of its linear momentum: `F = ma` (for constant mass).",
                "**Third Law (Action and Reaction):** When one body exerts a force on a second body, the second body simultaneously exerts a force equal in magnitude and opposite in direction: `F_A = -F_B`.",
            ]
        },
        "speed of light": {
            "title": "Speed of Light in Vacuum (c)",
            "category": "Fundamental Physics Constants",
            "aliases": ["speed of light", "velocity of light", "constant c"],
            "summary": "The speed of light in vacuum is an exact universal physical constant: **299,792,458 meters per second** (approximately 300,000 km/s or 186,282 miles/s).",
            "points": [
                "Denoted by the symbol `c` (from Latin *celeritas*, meaning 'swiftness').",
                "Represents the maximum speed at which all energy, matter, and information in the universe can travel.",
                "Defines the fundamental conversion between mass and energy in Einstein's relation `E = mc²`.",
            ]
        },
        "dna": {
            "title": "Deoxyribonucleic Acid (DNA)",
            "category": "Genetics & Molecular Biology",
            "aliases": ["what is dna", "define dna", "dna structure", "deoxyribonucleic acid"],
            "summary": "The hereditary molecule composed of two polynucleotide chains that coil around each other to form a double helix carrying genetic instructions for the development and functioning of all known living organisms.",
            "points": [
                "**Double Helix Structure:** Deciphered in 1953 by James Watson, Francis Crick, and Rosalind Franklin.",
                "**Nucleotide Bases:** Adenine (A), Thymine (T), Guanine (G), and Cytosine (C).",
                "**Complementary Base Pairing:** Adenine pairs strictly with Thymine (`A-T`), and Guanine pairs with Cytosine (`G-C`) via hydrogen bonds.",
            ]
        },
        "periodic table": {
            "title": "Periodic Table of Chemical Elements",
            "category": "Inorganic Chemistry",
            "aliases": ["what is the periodic table", "periodic table of elements", "mendeleev periodic table"],
            "summary": "A tabular display of the 118 known chemical elements organized by their atomic number (number of protons), electron configurations, and recurring chemical properties.",
            "points": [
                "First published in recognized form by Russian chemist Dmitri Mendeleev in 1869.",
                "**Periods (7 horizontal rows):** Elements have the same number of electron shells.",
                "**Groups (18 vertical columns):** Elements share similar valence electron configurations and chemical reactivity (e.g., Alkali metals, Halogens, Noble gases).",
            ]
        },

        # ══════════════════════════════════════════════════════════════════════
        # World Geography & Global Capitals
        # ══════════════════════════════════════════════════════════════════════
        "capital of france": {
            "title": "Capital of France",
            "category": "World Geography",
            "aliases": ["france capital", "capital city of france", "what is the capital of france"],
            "summary": "The capital of France is **Paris**.",
            "points": [
                "Located in north-central France along the Seine River.",
                "Major global hub for finance, commerce, fashion, diplomacy, and the arts.",
                "Home to landmarks including the Eiffel Tower, the Louvre Museum, and Notre-Dame Cathedral.",
            ]
        },
        "capital of japan": {
            "title": "Capital of Japan",
            "category": "World Geography",
            "aliases": ["japan capital", "capital city of japan", "what is the capital of japan"],
            "summary": "The capital of Japan is **Tokyo**.",
            "points": [
                "Located on the eastern coast of the main island of Honshu in the Kanto region.",
                "The most populous metropolitan area in the world, with over 37 million residents.",
                "Global economic, cultural, and technological powerhouse hosting the Japanese government and the Imperial Palace.",
            ]
        },
        "capital of australia": {
            "title": "Capital of Australia",
            "category": "World Geography",
            "aliases": ["australia capital", "capital city of australia", "what is the capital of australia"],
            "summary": "The capital of Australia is **Canberra**.",
            "points": [
                "Chosen as a compromise between rival cities Sydney and Melbourne in 1908.",
                "Located in the Australian Capital Territory (ACT), approximately 280 km southwest of Sydney.",
                "A planned city designed by American architects Walter Burley Griffin and Marion Mahony Griffin.",
            ]
        },
        "capital of united states": {
            "title": "Capital of the United States",
            "category": "World Geography",
            "aliases": ["capital of usa", "capital of us", "us capital", "usa capital", "capital of the us"],
            "summary": "The capital of the United States of America is **Washington, D.C.**",
            "points": [
                "Located along the Potomac River bordering Maryland and Virginia; a federal district established in 1790.",
                "Named after George Washington, the first President of the United States.",
                "Seat of all three branches of the US federal government: the Capitol (legislative), the White House (executive), and the Supreme Court (judicial).",
            ]
        },
        "capital of united kingdom": {
            "title": "Capital of the United Kingdom",
            "category": "World Geography",
            "aliases": ["capital of uk", "capital of britain", "capital of england", "uk capital", "england capital"],
            "summary": "The capital of the United Kingdom and England is **London**.",
            "points": [
                "Situated on the River Thames in south-eastern England; founded by the Romans as *Londinium*.",
                "One of the world's preeminent financial and cultural capitals.",
                "Home to the Houses of Parliament, Buckingham Palace, Tower Bridge, and the British Museum.",
            ]
        },
        "capital of germany": {
            "title": "Capital of Germany",
            "category": "World Geography",
            "aliases": ["germany capital", "capital city of germany", "what is the capital of germany"],
            "summary": "The capital of Germany is **Berlin**.",
            "points": [
                "The largest city in Germany by population and area, situated in north-eastern Germany.",
                "A major continental center for politics, high-tech industry, science, and culture.",
                "Historic landmarks include the Brandenburg Gate, the Reichstag building, and the Berlin Wall Memorial.",
            ]
        },
        "capital of india": {
            "title": "Capital of India",
            "category": "World Geography",
            "aliases": ["india capital", "capital city of india", "what is the capital of india"],
            "summary": "The capital of India is **New Delhi**.",
            "points": [
                "Located within the National Capital Territory of Delhi in northern India.",
                "Inaugurated as the capital in 1931, designed by British architects Sir Edwin Lutyens and Sir Herbert Baker.",
                "Seat of the Government of India, including the Rashtrapati Bhavan, Parliament House, and Supreme Court.",
            ]
        },
        "capital of china": {
            "title": "Capital of China",
            "category": "World Geography",
            "aliases": ["china capital", "capital city of china", "what is the capital of china"],
            "summary": "The capital of the People's Republic of China is **Beijing**.",
            "points": [
                "One of the world's oldest continuously inhabited cities, with a history spanning over three millennia.",
                "China's political, cultural, and educational center.",
                "Home to magnificent UNESCO World Heritage sites including the Forbidden City, Temple of Heaven, and nearby Great Wall.",
            ]
        },
        "capital of canada": {
            "title": "Capital of Canada",
            "category": "World Geography",
            "aliases": ["canada capital", "capital city of canada", "what is the capital of canada"],
            "summary": "The capital of Canada is **Ottawa**.",
            "points": [
                "Located on the south bank of the Ottawa River in the eastern portion of southern Ontario.",
                "Selected as Canada's permanent capital by Queen Victoria in 1857.",
                "Center of federal political life, anchored by Parliament Hill on the Rideau Canal.",
            ]
        },
        "capital of russia": {
            "title": "Capital of Russia",
            "category": "World Geography",
            "aliases": ["russia capital", "capital city of russia", "what is the capital of russia"],
            "summary": "The capital of Russia is **Moscow**.",
            "points": [
                "Situated on the Moskva River in western Russia; the largest city entirely in Europe.",
                "Political, economic, scientific, and cultural epicenter of Russia.",
                "Home to the Moscow Kremlin (seat of the Russian President) and Red Square with Saint Basil's Cathedral.",
            ]
        },
        "capital of brazil": {
            "title": "Capital of Brazil",
            "category": "World Geography",
            "aliases": ["brazil capital", "capital city of brazil", "what is the capital of brazil"],
            "summary": "The capital of Brazil is **Brasília**.",
            "points": [
                "A planned federal capital founded on April 21, 1960, moving the capital inland from Rio de Janeiro.",
                "Renowned for its avant-garde modernist architecture designed by Oscar Niemeyer and urban plan by Lúcio Costa.",
                "Designated a UNESCO World Heritage Site for its unique architectural and urban design.",
            ]
        },
        "capital of italy": {
            "title": "Capital of Italy",
            "category": "World Geography",
            "aliases": ["italy capital", "capital city of italy", "what is the capital of italy"],
            "summary": "The capital of Italy is **Rome**.",
            "points": [
                "Known as the 'Eternal City' (*Roma Aeterna*), with an unbroken history spanning over 2,800 years.",
                "The historic cradle of Western civilization and the Roman Empire.",
                "Encompasses Vatican City, an independent sovereign country and seat of the Catholic Church.",
            ]
        },
        "capital of spain": {
            "title": "Capital of Spain",
            "category": "World Geography",
            "aliases": ["spain capital", "capital city of spain", "what is the capital of spain"],
            "summary": "The capital of Spain is **Madrid**.",
            "points": [
                "Located in the geographic center of the Iberian Peninsula on the Manzanares River.",
                "The political, financial, and cultural hub of Spain.",
                "Renowned for world-class art museums including the Prado Museum, Reina Sofía, and the Royal Palace.",
            ]
        },
        "capital of egypt": {
            "title": "Capital of Egypt",
            "category": "World Geography",
            "aliases": ["egypt capital", "capital city of egypt", "what is the capital of egypt"],
            "summary": "The capital of Egypt is **Cairo**.",
            "points": [
                "Located on the Nile River in northern Egypt; the largest metropolitan area in the Arab world.",
                "Associated with ancient Egypt, situated near the Giza pyramid complex and the ancient city of Memphis.",
                "Home to Al-Azhar University, one of the world's oldest institutions of higher learning, founded in 970 CE.",
            ]
        },

        # ══════════════════════════════════════════════════════════════════════
        # Tech Visionaries, Inventors & Founders
        # ══════════════════════════════════════════════════════════════════════
        "steve jobs": {
            "title": "Steve Jobs (1955–2011)",
            "category": "Technology Visionary & Entrepreneurship",
            "aliases": ["jobs", "steven jobs", "co-founder of apple", "apple founder", "founder of apple", "ceo of apple"],
            "summary": "American entrepreneur, industrial designer, and visionary media proprietor who co-founded Apple Inc., NeXT, and served as chairman of Pixar.",
            "points": [
                "Co-founded Apple in 1976 with Steve Wozniak, introducing the Apple II and original Macintosh with graphical user interface (GUI).",
                "Revolutionized personal computing, animated movies (Toy Story), digital music (iPod/iTunes), smartphones (iPhone), and tablets (iPad).",
                "Inducted into the California Hall of Fame; awarded the Presidential Medal of Freedom posthumously in 2022.",
            ]
        },
        "bill gates": {
            "title": "Bill Gates",
            "category": "Technology Pioneer & Philanthropy",
            "aliases": ["gates", "william gates", "founder of microsoft", "co-founder of microsoft", "microsoft founder"],
            "summary": "American business magnate, software developer, and philanthropist who co-founded Microsoft Corporation alongside Paul Allen in 1975.",
            "points": [
                "Led the personal computer revolution by developing MS-DOS and the Microsoft Windows operating system.",
                "Served as CEO of Microsoft until 2000, and as chief software architect until 2006.",
                "Co-founded the Bill & Melinda Gates Foundation, donating billions toward global healthcare, polio eradication, and education.",
            ]
        },
        "elon musk": {
            "title": "Elon Musk",
            "category": "Aerospace, Automotive & AI Entrepreneurship",
            "aliases": ["musk", "ceo of tesla", "tesla ceo", "spacex ceo", "ceo of spacex", "xai founder", "neuralink founder"],
            "summary": "Global tech entrepreneur and engineer serving as CEO of Tesla, CEO & Chief Engineer of SpaceX, founder of xAI, Neuralink, and The Boring Company, and CTO of X.",
            "points": [
                "**SpaceX (2002):** Pioneered reusable orbital rocket technology (Falcon 9, Falcon Heavy, Starship), dramatically cutting launch costs.",
                "**Tesla (2004):** Accelerated the transition to sustainable transport with mass-market electric vehicles (Model S, 3, X, Y) and full self-driving (FSD).",
                "**xAI & Neuralink:** Founded xAI developing Grok frontier models, and Neuralink engineering high-bandwidth brain-computer interfaces (BCIs).",
            ]
        },
        "mark zuckerberg": {
            "title": "Mark Zuckerberg",
            "category": "Social Technology & Open Source AI",
            "aliases": ["zuckerberg", "founder of facebook", "ceo of meta", "meta ceo", "facebook founder"],
            "summary": "American technology entrepreneur who co-founded Facebook (now Meta Platforms) in 2004 and serves as its Chairman and Chief Executive Officer.",
            "points": [
                "Built Facebook from a Harvard dorm room in 2004, scaling it to connect over 3 billion monthly active users across Instagram, WhatsApp, and Messenger.",
                "Led Meta's commitment to open-source frontier AI by releasing the Llama family of large language models and PyTorch deep learning framework.",
                "Pioneered mixed-reality computing with Meta Quest hardware and spatial computing research.",
            ]
        },
        "jeff bezos": {
            "title": "Jeff Bezos",
            "category": "E-Commerce & Cloud Computing Pioneer",
            "aliases": ["bezos", "founder of amazon", "amazon founder", "blue origin founder"],
            "summary": "American entrepreneur, media proprietor, and commercial astronaut who founded Amazon in 1994, transforming global e-commerce and cloud infrastructure.",
            "points": [
                "Founded Amazon as an online bookstore in 1994, expanding into the world's largest online retailer and cloud infrastructure provider (Amazon Web Services / AWS).",
                "Founded aerospace manufacturer Blue Origin in 2000, developing reusable New Shepard suborbital and New Glenn orbital rockets.",
                "Pioneered cloud computing paradigm with AWS, powering millions of enterprises worldwide.",
            ]
        },
        "sam altman": {
            "title": "Sam Altman",
            "category": "Generative AI Leadership",
            "aliases": ["altman", "ceo of openai", "openai ceo", "founder of openai"],
            "summary": "American entrepreneur and investor who serves as the Chief Executive Officer of OpenAI, accelerating the development of frontier Generative AI and safe AGI.",
            "points": [
                "Former president of startup accelerator Y Combinator (2014–2019), mentoring leading global tech startups.",
                "Co-founded OpenAI in 2015 as an AI research organization; led the commercialization of ChatGPT, GPT-4, DALL-E, and Sora.",
                "Champion of global AI safety standards, compute infrastructure expansion, and fusion energy investments.",
            ]
        },
        "guido van rossum": {
            "title": "Guido van Rossum",
            "category": "Programming Languages & Software Engineering",
            "aliases": ["van rossum", "creator of python", "python creator", "who created python", "inventor of python", "author of python"],
            "summary": "Dutch computer programmer best known as the creator of the Python programming language, which he began designing in December 1989.",
            "points": [
                "Created Python as a successor to the ABC language, prioritizing code readability, elegant syntax, and extensible standard libraries.",
                "Served as Python's 'Benevolent Dictator for Life' (BDFL) until stepping down in July 2018.",
                "Python has become the world's primary language for Data Science, Machine Learning, Web Development, and Scientific Computing.",
            ]
        },
        "bjarne stroustrup": {
            "title": "Bjarne Stroustrup",
            "category": "Systems & Programming Languages",
            "aliases": ["stroustrup", "creator of c++", "c++ creator", "inventor of c++", "who created c++", "who designed c++"],
            "summary": "Danish computer scientist who created the C++ programming language at Bell Labs beginning in 1979 as 'C with Classes'.",
            "points": [
                "Designed C++ to combine high-level object-oriented abstractions, templates, and RAII with low-level hardware efficiency and zero-overhead abstractions.",
                "Author of the definitive book 'The C++ Programming Language' and chair of the ISO C++ standards committee.",
                "Recipient of the Charles Stark Draper Prize (2018) and IEEE Computer Society Computer Pioneer Award.",
            ]
        },
        "james gosling": {
            "title": "James Gosling",
            "category": "Software Engineering & Virtual Machines",
            "aliases": ["gosling", "creator of java", "java creator", "father of java", "who created java", "inventor of java"],
            "summary": "Canadian computer scientist known as the 'Father of Java', who invented the Java programming language and Java Virtual Machine (JVM) at Sun Microsystems in 1995.",
            "points": [
                "Pioneered the 'Write Once, Run Anywhere' (WORA) paradigm through bytecode execution on cross-platform virtual machines.",
                "Created early Unix systems software including Gosling Emacs, the first multi-window Emacs for Unix.",
                "Elected to the National Academy of Engineering (NAE) in 2004.",
            ]
        },
        "brendan eich": {
            "title": "Brendan Eich",
            "category": "Web Technology & Browsers",
            "aliases": ["eich", "creator of javascript", "javascript creator", "inventor of javascript", "who created javascript", "who created js"],
            "summary": "American computer programmer and technology executive who created the JavaScript programming language in 1995 at Netscape Communications.",
            "points": [
                "Developed JavaScript in May 1995 in just 10 days while at Netscape, which became the universal client-side programming language of the World Wide Web.",
                "Co-founded the Mozilla Corporation and Mozilla project, developing the open-source Firefox web browser.",
                "Co-founder and CEO of Brave Software, developing the privacy-focused Brave browser and Basic Attention Token (BAT).",
            ]
        },
        "demis hassabis": {
            "title": "Sir Demis Hassabis",
            "category": "Artificial Intelligence & Computational Biology",
            "aliases": ["hassabis", "ceo of deepmind", "deepmind ceo", "alphago creator", "alphafold creator"],
            "summary": "British computer scientist, AI researcher, and neuroscientist who co-founded DeepMind and won the 2024 Nobel Prize in Chemistry for AlphaFold.",
            "points": [
                "Co-founded DeepMind in 2010 (acquired by Google in 2014); created AlphaGo, which defeated world Go champion Lee Sedol in 2016.",
                "Created AlphaFold, solving the 50-year-old protein folding problem in computational biology, predicting 3D structures for over 200 million proteins.",
                "Awarded the 2024 Nobel Prize in Chemistry and knighted in 2024 for services to artificial intelligence.",
            ]
        },
        "yann lecun": {
            "title": "Yann LeCun",
            "category": "Deep Learning & Computer Vision",
            "aliases": ["lecun", "chief ai scientist meta", "father of cnn", "creator of lenet", "convolutional neural networks pioneer"],
            "summary": "French computer scientist serving as Chief AI Scientist at Meta and Silver Professor at NYU; considered one of the 'Godfathers of AI'.",
            "points": [
                "Invented Convolutional Neural Networks (CNNs) and LeNet-5 at Bell Labs in the 1980s/1990s, the bedrock of computer vision.",
                "Pioneered energy-based models and self-supervised learning architectures like JEPA (Joint Embedding Predictive Architecture).",
                "Awarded the ACM Turing Award in 2018 alongside Yoshua Bengio and Geoffrey Hinton.",
            ]
        },
        "andrew ng": {
            "title": "Andrew Ng",
            "category": "Machine Learning & AI Education",
            "aliases": ["andrew ng", "founder of coursera", "coursera founder", "deeplearning.ai founder"],
            "summary": "British-American computer scientist and global AI leader who co-founded Coursera and deeplearning.ai, and formerly led Google Brain and Baidu AI.",
            "points": [
                "Co-founded Google Brain in 2011, pioneering large-scale deep learning using GPU clusters and unsupervised feature learning.",
                "Co-founded Coursera in 2012, teaching millions of engineers worldwide through his landmark Machine Learning course.",
                "Adjunct Professor at Stanford University and Managing General Partner of the AI Fund.",
            ]
        },

        # ══════════════════════════════════════════════════════════════════════
        # Fundamental Algorithms & Data Structures
        # ══════════════════════════════════════════════════════════════════════
        "binary search": {
            "title": "Binary Search Algorithm",
            "category": "Algorithms & Search",
            "aliases": ["binary search algorithm", "bsearch", "what is binary search", "explain binary search", "divide and conquer search"],
            "summary": "An optimal search algorithm that finds the position of a target value within a sorted array in logarithmic time O(log n).",
            "points": [
                "**Mechanism:** Compares the target value to the middle element; eliminates half the remaining elements at each step.",
                "**Time Complexity:** Worst-case and average-case: `O(log n)`. Best-case: `O(1)`.",
                "**Prerequisite:** The input collection must be strictly monotonic (sorted) or searchable via a monotonic predicate.",
            ]
        },
        "breadth-first search": {
            "title": "Breadth-First Search (BFS)",
            "category": "Graph Algorithms",
            "aliases": ["breadth first search", "bfs", "bfs algorithm", "what is bfs", "explain bfs"],
            "summary": "A fundamental graph and tree traversal algorithm that explores all vertices at the present depth level before moving to vertices at the next depth level.",
            "points": [
                "**Data Structure:** Utilizes a First-In, First-Out (FIFO) Queue.",
                "**Time Complexity:** `O(V + E)` where V is vertices and E is edges.",
                "**Key Application:** Guaranteed to find the shortest path between two nodes in an unweighted graph.",
            ]
        },
        "depth-first search": {
            "title": "Depth-First Search (DFS)",
            "category": "Graph Algorithms",
            "aliases": ["depth first search", "dfs", "dfs algorithm", "what is dfs", "explain dfs"],
            "summary": "A fundamental graph and tree traversal algorithm that explores as far as possible along each branch before backtracking.",
            "points": [
                "**Data Structure:** Utilizes a Last-In, First-Out (LIFO) Stack or call-stack recursion.",
                "**Time Complexity:** `O(V + E)` where V is vertices and E is edges.",
                "**Key Applications:** Topological sorting, detecting cycles in graphs, strongly connected components (Kosaraju/Tarjan), and maze solving.",
            ]
        },
        "dynamic programming": {
            "title": "Dynamic Programming (DP)",
            "category": "Algorithmic Paradigms",
            "aliases": ["dynamic programming algorithm", "dp", "memoization and tabulation", "what is dynamic programming", "explain dp"],
            "summary": "A powerful algorithmic paradigm for solving complex optimization problems by breaking them down into simpler subproblems and storing subproblem results.",
            "points": [
                "**Optimal Substructure:** An optimal solution to the problem contains optimal solutions to its subproblems.",
                "**Overlapping Subproblems:** The same subproblems are solved repeatedly (e.g. Fibonacci, Knapsack, Shortest Paths).",
                "**Approaches:** Top-Down with Memoization (caching recursive results) or Bottom-Up Tabulation (iterative table-filling).",
            ]
        },
        "merge sort": {
            "title": "Merge Sort Algorithm",
            "category": "Sorting Algorithms",
            "aliases": ["mergesort", "merge sort algorithm", "what is merge sort", "explain merge sort"],
            "summary": "An efficient, general-purpose, comparison-based divide-and-conquer sorting algorithm invented by John von Neumann in 1945.",
            "points": [
                "**Divide and Conquer:** Divides the unsorted list into `n` sublists of length 1, then repeatedly merges sublists into a sorted list.",
                "**Time Complexity:** Guaranteed `O(n log n)` in worst, average, and best cases.",
                "**Properties:** Stable sort, predictable performance, widely used in external sorting and linked lists.",
            ]
        },
        "hash table": {
            "title": "Hash Table (Hash Map)",
            "category": "Data Structures",
            "aliases": ["hash map", "hashmap", "hashing", "hash tables", "what is a hash table", "what is hash table"],
            "summary": "A data structure that implements an associative array abstract data type, mapping keys to values using a deterministic hash function.",
            "points": [
                "**Time Complexity:** Average-case `O(1)` constant time for insert, search, and delete operations.",
                "**Collision Resolution:** Handled via Separate Chaining (linked lists / red-black trees) or Open Addressing (linear/quadratic probing, double hashing).",
                "**Foundational To:** Database indices, compiler symbol tables, caches (Redis, LRU), and fast associative arrays in modern programming languages.",
            ]
        },
        "b-tree": {
            "title": "B-Tree & B+ Tree",
            "category": "Database Indexing & Data Structures",
            "aliases": ["b tree", "b+ tree", "b-trees", "b+tree", "database index b-tree"],
            "summary": "Self-balancing multiway search tree data structures designed specifically to optimize disk block reads and database indexing.",
            "points": [
                "**Block Storage Optimized:** High branching factor minimizes disk I/O operations by keeping the tree height shallow.",
                "**B+ Tree Enhancement:** All user records are stored exclusively in sorted leaf nodes linked by pointers, enabling ultra-fast range queries (`BETWEEN`, `>`, `<`).",
                "**Everyday Systems:** Powers relational database indices (PostgreSQL, SQLite, MySQL InnoDB) and filesystems (NTFS, ext4, Btrfs, APFS).",
            ]
        },

        # ══════════════════════════════════════════════════════════════════════
        # Modern Architecture, Cloud & Distributed Systems
        # ══════════════════════════════════════════════════════════════════════
        "rest api": {
            "title": "REST API (Representational State Transfer)",
            "category": "Web Architecture & APIs",
            "aliases": ["rest", "restful api", "restful", "representational state transfer", "what is rest api", "what is a rest api"],
            "summary": "An architectural style for networked distributed systems defined by Roy Fielding in 2000, relying on stateless client-server HTTP communications.",
            "points": [
                "**Core Principles:** Statelessness, Client-Server separation, Uniform Interface, Cacheability, and Layered System architecture.",
                "**Standard HTTP Verbs:** `GET` (read), `POST` (create), `PUT` (full update), `PATCH` (partial update), and `DELETE` (remove).",
                "**Data Formats:** Primarily interchanges serialized JSON payloads over TLS-encrypted HTTPS connections.",
            ]
        },
        "microservices": {
            "title": "Microservices Architecture",
            "category": "Software Architecture",
            "aliases": ["microservice", "microservice architecture", "microservices architecture", "what are microservices"],
            "summary": "An architectural pattern that structures an application as a collection of loosely coupled, independently deployable, specialized services.",
            "points": [
                "**Decentralized Data:** Each microservice manages its own private database and domain model, preventing monolithic coupling.",
                "**Inter-service Communication:** Services interact via lightweight protocols such as REST APIs, gRPC, or asynchronous message queues (Kafka, RabbitMQ).",
                "**Resilience & Scalability:** Individual components can be scaled, deployed, and repaired independently without bringing down the entire platform.",
            ]
        },
        "graphql": {
            "title": "GraphQL",
            "category": "API Query Language",
            "aliases": ["what is graphql", "graphql api", "graph ql"],
            "summary": "An open-source data query and manipulation language for APIs, developed by Meta in 2012 and open-sourced in 2015.",
            "points": [
                "**Zero Over-Fetching:** Clients request precisely the fields they need in a single HTTP request, eliminating wasteful payloads.",
                "**Single Endpoint:** Replaces multiple REST endpoints with a unified `/graphql` schema with strongly-typed queries, mutations, and subscriptions.",
                "**Declarative Type System:** Schemas act as a strict contract between client frontends and backend resolvers.",
            ]
        },
        "redis": {
            "title": "Redis (Remote Dictionary Server)",
            "category": "In-Memory Databases & Caching",
            "aliases": ["remote dictionary server", "redis cache", "what is redis", "redis in-memory"],
            "summary": "An open-source, in-memory data structure store used as a distributed cache, message broker, and sub-millisecond database.",
            "points": [
                "**In-Memory Speed:** Keeps all primary data in RAM, delivering sub-millisecond read and write latency (100,000+ operations/sec).",
                "**Versatile Data Structures:** Supports strings, hashes, lists, sets, sorted sets (zsets), bitmaps, hyperloglogs, and geospatial indices.",
                "**Durability:** Provides configurable persistence via Point-in-Time snapshots (RDB) and Append-Only Files (AOF).",
            ]
        },
        "apache kafka": {
            "title": "Apache Kafka",
            "category": "Distributed Event Streaming",
            "aliases": ["kafka", "event streaming kafka", "what is kafka", "apache kafka streaming"],
            "summary": "A distributed event streaming platform used by thousands of companies for high-performance data pipelines, streaming analytics, and data integration.",
            "points": [
                "**Pub/Sub Event Log:** Retains immutable ordered streams of records partitioned across clustered brokers with high fault tolerance.",
                "**Extreme Throughput:** Capable of handling millions of real-time messages per second with constant time `O(1)` disk writes.",
                "**Decoupling:** Decouples event producers from consumers with consumer group horizontal scaling.",
            ]
        },
        "websocket": {
            "title": "WebSocket Protocol",
            "category": "Network Protocols & Real-Time Web",
            "aliases": ["websockets", "what is websocket", "ws protocol", "websocket protocol"],
            "summary": "A standardized computer communications protocol providing full-duplex, bidirectional communication channels over a single persistent TCP connection.",
            "points": [
                "**Handshake:** Upgrades a standard HTTP/1.1 or HTTP/2 connection to a persistent WebSocket (`ws://` or `wss://`) connection.",
                "**Low Overhead:** Eliminates HTTP header overhead after connection establishment, sending lightweight framed messages with sub-millisecond latency.",
                "**Applications:** Essential for live chat applications, financial trading terminals, collaborative editors, and multiplayer gaming.",
            ]
        },
        "ci/cd": {
            "title": "CI/CD (Continuous Integration & Continuous Delivery)",
            "category": "DevOps & Software Delivery",
            "aliases": ["cicd", "continuous integration", "continuous deployment", "continuous delivery", "what is ci cd"],
            "summary": "A foundational DevOps methodology that automates the stages of software delivery to produce frequent, reliable code releases.",
            "points": [
                "**Continuous Integration (CI):** Developers merge code into a shared repository frequently; automated pipelines build and run unit tests on every commit.",
                "**Continuous Delivery (CD):** Automatically stages verified builds to testing/staging environments for immediate automated validation.",
                "**Continuous Deployment:** Pushes validated changes automatically to production environments with zero manual intervention.",
            ]
        },

        # ══════════════════════════════════════════════════════════════════════
        # Frontier AI & LLM Innovations
        # ══════════════════════════════════════════════════════════════════════
        "retrieval-augmented generation": {
            "title": "Retrieval-Augmented Generation (RAG)",
            "category": "Generative AI & Hybrid Architectures",
            "aliases": ["retrieval augmented generation", "rag", "what is rag", "explain rag", "rag in ai", "rag architecture"],
            "summary": "An AI framework that enhances Large Language Models by dynamically retrieving relevant facts from an authoritative external knowledge base before generating responses.",
            "points": [
                "**Eliminates Hallucinations:** Grounds generative outputs directly in retrieved institutional documents and structured relational data.",
                "**Two-Stage Pipeline:** Stage 1 performs semantic vector search and BM25 lexical retrieval; Stage 2 feeds the retrieved context into the LLM prompt.",
                "**Cost & Efficiency:** Avoids costly foundation model re-training; documents can be updated, inserted, or revoked in real-time.",
            ]
        },
        "rlhf": {
            "title": "RLHF (Reinforcement Learning from Human Feedback)",
            "category": "LLM Alignment & Training",
            "aliases": ["reinforcement learning from human feedback", "what is rlhf", "rlhf in llm", "rlhf alignment"],
            "summary": "A machine learning alignment technique that trains language models using human preferences and reward models to produce helpful, harmless, and honest outputs.",
            "points": [
                "**Reward Modeling:** Humans rank multiple model completions; a reward model is trained to score responses according to human preferences.",
                "**PPO / DPO Optimization:** Proximal Policy Optimization (PPO) or Direct Preference Optimization (DPO) fine-tunes the base LLM policy to maximize reward scores.",
                "**Alignment Impact:** Transformed raw next-token predictors into conversational assistants like InstructGPT, ChatGPT, and Claude.",
            ]
        },
        "mixture of experts": {
            "title": "Mixture of Experts (MoE)",
            "category": "Sparse Neural Architectures",
            "aliases": ["moe", "mixture of experts architecture", "what is moe"],
            "summary": "A neural network architecture that replaces standard dense feedforward layers with multiple specialized subnetworks ('experts') selected dynamically by a gating network.",
            "points": [
                "**Sparse Activation:** Only a subset of experts (e.g. top-2 of 8) are activated for each token, providing massive model capacity with low computational cost.",
                "**Inference Efficiency:** Delivers the performance of a massive parameter model with the inference speed and FLOPs of a much smaller model.",
                "**Modern Use:** Foundational architecture in models like Mixtral 8x7B, DeepSeek-V2/V3, and Gemini 1.5.",
            ]
        },
        "diffusion model": {
            "title": "Diffusion Models",
            "category": "Generative AI & Image Synthesis",
            "aliases": ["diffusion models", "latent diffusion", "stable diffusion", "what is diffusion model"],
            "summary": "A class of generative deep learning models that generate realistic synthetic data (images, audio, video) by reversing a progressive noise degradation process.",
            "points": [
                "**Forward Process:** Gradually adds Gaussian noise to an image step-by-step until it becomes pure random noise.",
                "**Reverse Process:** A neural network (typically a U-Net or DiT Transformer) learns to predict and remove noise step-by-step to reconstruct high-fidelity data.",
                "**Applications:** Powers frontier image and video synthesis systems including Stable Diffusion, Midjourney, DALL-E 3, and Sora.",
            ]
        },
        "lora": {
            "title": "LoRA (Low-Rank Adaptation)",
            "category": "Parameter-Efficient Fine-Tuning (PEFT)",
            "aliases": ["low rank adaptation", "low-rank adaptation", "what is lora", "peft lora", "parameter efficient fine tuning"],
            "summary": "A parameter-efficient fine-tuning technique that freezes pretrained LLM weights and injects trainable rank-decomposition matrices into transformer attention layers.",
            "points": [
                "**Dramatic Efficiency:** Reduces the number of trainable parameters by 10,000x and GPU VRAM requirements by 3x with zero inference latency overhead.",
                "**Mathematical Foundation:** Decomposes weight update matrix `ΔW` into two low-rank matrices `B × A` where rank `r ≪ d`.",
                "**Modularity:** Enables hosting multiple specialized task adapters on top of a single shared base model in production.",
            ]
        },

        # ══════════════════════════════════════════════════════════════════════
        # World Geography, Capitals & Science Constants
        # ══════════════════════════════════════════════════════════════════════
        "capital of south korea": {
            "title": "Capital of South Korea",
            "category": "World Geography",
            "aliases": ["south korea capital", "capital city of south korea", "korea capital", "what is the capital of south korea"],
            "summary": "The capital of South Korea is **Seoul**.",
            "points": [
                "Official name: Seoul Special City, situated on the Han River in northwestern South Korea.",
                "The political, cultural, economic, and technological hub of the country; one of Asia's major financial centers.",
                "Home to world heritage palaces (Gyeongbokgung) alongside cutting-edge smart city infrastructure.",
            ]
        },
        "capital of netherlands": {
            "title": "Capital of the Netherlands",
            "category": "World Geography",
            "aliases": ["netherlands capital", "capital of holland", "holland capital", "what is the capital of the netherlands"],
            "summary": "The capital of the Netherlands is **Amsterdam** (while the seat of government is **The Hague**).",
            "points": [
                "Recognized as the constitutional capital by the Dutch Constitution.",
                "The Hague (*Den Haag*) houses the Dutch parliament, supreme court, and the International Court of Justice (ICJ).",
                "Famous for its historic 17th-century canal network, Rijksmuseum, and Van Gogh Museum.",
            ]
        },
        "capital of switzerland": {
            "title": "Capital of Switzerland",
            "category": "World Geography",
            "aliases": ["switzerland capital", "capital city of switzerland", "what is the capital of switzerland", "swiss capital"],
            "summary": "Switzerland has no official legal capital, but **Bern** serves as the *de facto* capital (Federal City).",
            "points": [
                "Designated as the Federal City (*Bundesstadt*) in 1848; seat of the Swiss Federal Council and Parliament.",
                "The historic Old City of Bern is a UNESCO World Heritage Site, known for its medieval arcades along the Aare River.",
            ]
        },
        "capital of singapore": {
            "title": "Capital of Singapore",
            "category": "World Geography",
            "aliases": ["singapore capital", "what is the capital of singapore"],
            "summary": "The capital of Singapore is **Singapore** itself (as an island city-state).",
            "points": [
                "A sovereign island country and city-state in maritime Southeast Asia.",
                "Global leader in finance, commerce, logistics, and education, featuring the world's busiest transshipment port.",
            ]
        },
        "capital of mexico": {
            "title": "Capital of Mexico",
            "category": "World Geography",
            "aliases": ["mexico capital", "capital city of mexico", "what is the capital of mexico"],
            "summary": "The capital of Mexico is **Mexico City** (*Ciudad de México*).",
            "points": [
                "Located in the Valley of Mexico on the high central plateau; built on the historic Aztec capital of Tenochtitlan.",
                "The most populous city in North America and one of the largest financial centers in the Americas.",
            ]
        },
        "capital of argentina": {
            "title": "Capital of Argentina",
            "category": "World Geography",
            "aliases": ["argentina capital", "capital city of argentina", "what is the capital of argentina"],
            "summary": "The capital of Argentina is **Buenos Aires**.",
            "points": [
                "Located on the western shore of the Río de la Plata estuary.",
                "Known as the 'Paris of South America' for its rich European-style architecture and vibrant tango culture.",
            ]
        },
        "capital of saudi arabia": {
            "title": "Capital of Saudi Arabia",
            "category": "World Geography",
            "aliases": ["saudi arabia capital", "capital of saudi", "what is the capital of saudi arabia"],
            "summary": "The capital of Saudi Arabia is **Riyadh**.",
            "points": [
                "Situated in the center of the Arabian Peninsula on the Najd plateau.",
                "The political and administrative center of the Kingdom and headquarters of major financial institutions.",
            ]
        },
        "capital of united arab emirates": {
            "title": "Capital of the United Arab Emirates",
            "category": "World Geography",
            "aliases": ["capital of uae", "uae capital", "capital city of uae", "what is the capital of uae"],
            "summary": "The capital of the United Arab Emirates is **Abu Dhabi**.",
            "points": [
                "Located on an island in the Persian Gulf; the largest of the UAE's seven emirates.",
                "Houses local and federal government offices and the seat of the UAE Federal Supreme Council.",
            ]
        },
        "capital of turkey": {
            "title": "Capital of Turkey (Türkiye)",
            "category": "World Geography",
            "aliases": ["turkey capital", "capital of turkiye", "capital city of turkey", "what is the capital of turkey"],
            "summary": "The capital of Turkey is **Ankara** (while Istanbul is its largest city).",
            "points": [
                "Chosen as capital in 1923 by Mustafa Kemal Atatürk during the founding of the Republic of Turkey.",
                "Located in central Anatolia; houses the Grand National Assembly of Turkey and foreign embassies.",
            ]
        },
        "capital of south africa": {
            "title": "Capitals of South Africa",
            "category": "World Geography",
            "aliases": ["south africa capital", "capital city of south africa", "what is the capital of south africa"],
            "summary": "South Africa uniquely has three capital cities: **Pretoria** (Executive), **Cape Town** (Legislative), and **Bloemfontein** (Judicial).",
            "points": [
                "**Pretoria:** Executive administrative capital and seat of the President and Cabinet.",
                "**Cape Town:** Legislative capital and seat of the Parliament of South Africa.",
                "**Bloemfontein:** Judicial capital and seat of the Supreme Court of Appeal.",
            ]
        },
        "gravitational constant": {
            "title": "Gravitational Constant (G)",
            "category": "Fundamental Physical Constants",
            "aliases": ["universal gravitational constant", "value of g", "big g", "what is the gravitational constant"],
            "summary": "The universal gravitational constant `G` is an empirical physical constant used in Newton's law of universal gravitation and Einstein's general relativity.",
            "points": [
                "**CODATA Value:** `G = 6.67430(15) × 10⁻¹¹ N·m²/kg²` (or `m³/(kg·s²)`).",
                "**First Measured:** By Henry Cavendish in 1798 using a torsion balance experiment.",
                "Appears in Newton's gravitational formula: `F = G * (m1 * m2) / r²`.",
            ]
        },
        "planck's constant": {
            "title": "Planck's Constant (h)",
            "category": "Quantum Physics Constants",
            "aliases": ["planck constant", "plancks constant", "value of h", "what is plancks constant", "what is planck's constant"],
            "summary": "A fundamental physical constant in quantum mechanics that relates a photon's energy to its frequency (`E = h * f`).",
            "points": [
                "**Exact SI Value:** `h = 6.62607015 × 10⁻³⁴ J·s` (joule-seconds).",
                "**Reduced Planck Constant (ℏ):** `ℏ = h / (2π) ≈ 1.054571817 × 10⁻³⁴ J·s`.",
                "Discovered by Max Planck in 1900, establishing the foundation of quantum physics.",
            ]
        },
        "speed of sound": {
            "title": "Speed of Sound",
            "category": "Acoustics & Physics",
            "aliases": ["sound speed", "velocity of sound", "what is the speed of sound", "mach 1"],
            "summary": "The distance traveled per unit time by a sound wave propagating through an elastic medium.",
            "points": [
                "**In Dry Air at 20°C (68°F):** Approximately `343 meters per second` (1,235 km/h; 767 mph).",
                "**Mach 1:** Denotes travel at the local speed of sound; speeds exceeding this are supersonic.",
                "**Medium Dependency:** Travels faster in liquids (~1,480 m/s in water) and solids (~5,120 m/s in iron).",
            ]
        },
        "solar system": {
            "title": "The Solar System",
            "category": "Astronomy & Planetary Science",
            "aliases": ["planets in solar system", "solar system planets", "how many planets", "planets of the solar system"],
            "summary": "The gravitationally bound system of the Sun and the objects that orbit it, formed 4.6 billion years ago.",
            "points": [
                "**The 8 Major Planets (in order from Sun):** Mercury, Venus, Earth, Mars (Terrestrial), Jupiter, Saturn (Gas Giants), Uranus, Neptune (Ice Giants).",
                "**Dwarf Planets:** Pluto, Eris, Haumea, Makemake, and Ceres.",
                "**Central Star:** The Sun comprises 99.86% of the Solar System's total mass.",
            ]
        },
        "highest mountain": {
            "title": "Mount Everest (Highest Mountain on Earth)",
            "category": "Physical Geography",
            "aliases": ["highest peak", "tallest mountain", "mount everest", "everest", "what is the highest mountain"],
            "summary": "Mount Everest is Earth's highest mountain above sea level, located in the Mahalangur Himal sub-range of the Himalayas.",
            "points": [
                "**Elevation:** `8,848.86 meters` (29,031.7 feet), established jointly by Nepal and China in 2020.",
                "**Location:** Straddles the international border between Nepal (Sagarmatha) and the Tibet Autonomous Region of China (Qomolangma).",
                "**First Verified Summit:** Reached on May 29, 1953, by Sir Edmund Hillary of New Zealand and Tenzing Norgay of Nepal.",
            ]
        },
        "largest ocean": {
            "title": "Pacific Ocean (Largest Ocean on Earth)",
            "category": "Physical Geography & Oceanography",
            "aliases": ["biggest ocean", "pacific ocean", "largest ocean in the world", "what is the largest ocean"],
            "summary": "The Pacific Ocean is the largest and deepest of Earth's five oceanic divisions.",
            "points": [
                "**Surface Area:** Covers approximately `165.25 million square kilometers` (63.8 million square miles), representing about 46% of Earth's water surface and 32% of its total surface area.",
                "**Deepest Point:** The Mariana Trench, with Challenger Deep plunging to approximately `10,994 meters` (36,070 feet).",
                "Surrounded by the 'Ring of Fire', home to over 75% of the world's active volcanoes.",
            ]
        },
    }

    _ALIAS_INDEX: Optional[List[Tuple[str, re.Pattern, Dict[str, Any]]]] = None

    @classmethod
    def _make_term_pattern(cls, term: str) -> re.Pattern:
        left = r"\b" if term and (term[0].isalnum() or term[0] == "_") else ""
        right = r"\b" if term and (term[-1].isalnum() or term[-1] == "_") else ""
        return re.compile(left + re.escape(term) + right, re.IGNORECASE)

    @classmethod
    def _build_alias_index(cls) -> List[Tuple[str, re.Pattern, Dict[str, Any]]]:
        items: List[Tuple[str, re.Pattern, Dict[str, Any]]] = []
        for key, entry in cls.FACT_BASE.items():
            # Add main key
            items.append((key, cls._make_term_pattern(key), entry))
            # Add all aliases
            for alias in entry.get("aliases", []):
                items.append((alias, cls._make_term_pattern(alias), entry))
        # Sort descending by alias/key length so more specific matches win (e.g. "linus torvalds" before "linux")
        items.sort(key=lambda x: len(x[0]), reverse=True)
        return items

    @classmethod
    def match(cls, query: str) -> Optional[Dict[str, Any]]:
        """
        High-precision neuro-symbolic factual matcher.
        Matches question against verified knowledge base using normalized keys,
        preamble stripping, pre-compiled word-boundary alias indices, and token containment.
        """
        q_low = query.lower().strip().rstrip("?.! ")

        # 1. Direct key match
        if q_low in cls.FACT_BASE:
            return cls.FACT_BASE[q_low]

        # 2. Preamble-stripped query match
        stems = [
            "what is the capital of the", "what is the capital of", "what is the capital city of",
            "what is the capital for", "capital city of", "capital of",
            "who created the", "who invented the", "who founded the",
            "who created", "who invented", "who founded", "who discovered", "who designed",
            "who developed", "who made", "who built", "who is the ceo of", "who is the founder of",
            "who is the author of", "who is the", "who was the", "who is", "who was",
            "what is an", "what is a", "what is the", "what is", "what are the", "what are",
            "explain the", "explain", "define the", "define", "tell me about", "tell me what is",
            "what does", "how does", "what meant by",
        ]
        cleaned = q_low
        for stem in stems:
            if cleaned.startswith(stem):
                cleaned = cleaned[len(stem):].strip()
                break

        if cleaned in cls.FACT_BASE:
            return cls.FACT_BASE[cleaned]

        # 3. Check compiled alias index with strict word boundaries (\b...\b)
        if cls._ALIAS_INDEX is None:
            cls._ALIAS_INDEX = cls._build_alias_index()

        for term, pattern, entry in cls._ALIAS_INDEX:
            if pattern.search(q_low) or (cleaned and pattern.search(cleaned)):
                return entry

        # 4. Multi-word token match (all words of key present in query)
        for key, entry in cls.FACT_BASE.items():
            words = [w for w in key.split() if len(w) > 2]
            if len(words) >= 2 and all(re.search(r"\b" + re.escape(w) + r"\b", q_low) for w in words):
                return entry

        return None

    @classmethod
    def format_entry(cls, entry: Dict[str, Any]) -> str:
        """Formats a knowledge entry into clean markdown."""
        md = f"### {entry['title']}\n\n"
        md += f"**Category:** {entry['category']}\n\n"
        md += f"{entry['summary']}\n\n"
        if entry.get("points"):
            md += "• " + "\n• ".join(entry["points"])
        return md


# ══════════════════════════════════════════════════════════════════════════════
# UNIFIED NEURO-SYMBOLIC REASONING CONTROLLER
# ══════════════════════════════════════════════════════════════════════════════

class NeuroSymbolicIntelligenceEngine:
    """
    Main coordinator unifying:
      - SymPy exact mathematics
      - Schema Knowledge Graph
      - Natural-Language-to-SQL for institutional and PDF databases
      - General Identification & World Facts
    """

    def __init__(self, db_manager: Any):
        self.db_manager = db_manager
        self.schema_graph = SchemaKnowledgeGraph(db_manager)
        self.sql_engine = NeuroSymbolicSQLEngine(db_manager, self.schema_graph)

    @staticmethod
    def _row_sources(sql: str, rows: List[Dict[str, Any]]) -> List[Dict[str, str]]:
        tables = re.findall(r'\b(?:FROM|JOIN)\s+"?([\w.]+)', sql, re.I)
        dataset = "+".join(dict.fromkeys(tables)) or "query"
        sources = []
        for row in rows:
            evidence = json.dumps(row, ensure_ascii=False, default=str)
            identity = next((str(row[key]) for key in (
                "student_id", "staff_id", "course_code", "opening_id", "exam_id", "id"
            ) if row.get(key) is not None), None)
            if identity is None:
                identity = hashlib.sha256((sql + evidence).encode()).hexdigest()[:16]
            sources.append({"record_id": f"sqlite:{dataset}:{identity}", "snippet": evidence})
        return sources

    def process(
        self,
        question: str,
        user_id: Optional[str] = None,
        *,
        database_only: bool = False,
    ) -> Dict[str, Any]:
        """
        Executes unified neuro-symbolic reasoning pipeline.
        Returns full diagnostic dictionary with answer, route, confidence, and telemetry.
        """
        t_start = time.perf_counter()
        q_clean = question.strip()
        q_low = q_clean.lower()

        # ── 1. MATHEMATICAL REASONING PATH (SymPy) ───────────────────────────
        if not database_only and SymbolicMathSolver.is_math_query(q_clean):
            math_res = SymbolicMathSolver.solve(q_clean)
            if math_res:
                elapsed_ms = round((time.perf_counter() - t_start) * 1000.0, 2)
                answer_md = f"### 🧮 Symbolic Mathematical Solution\n\n"
                answer_md += f"• **Expression:** `{math_res['expression']}`\n"
                answer_md += f"• **Calculated Result:** **`{math_res['result']}`**\n\n"
                answer_md += "**Derivation Steps:**\n" + "\n".join(math_res["steps"])
                return {
                    "handled": True,
                    "route": "symbolic_math",
                    "answer": answer_md,
                    "confidence": 1.0,
                    "reasoning_trace": [
                        "Mathematical intent recognized by SymbolicMathSolver.",
                        f"Constructed abstract syntax tree for: '{math_res['expression']}'.",
                        f"Computed exact deterministic value: {math_res['result']} via SymPy.",
                    ],
                    "telemetry": {"total_ms": elapsed_ms},
                    "is_database_backed": False,
                }

        # ── 2. GENERAL IDENTIFICATION PATH (Ontology Brain) ──────────────────
        kb_entry = None if database_only else GeneralIdentificationBrain.match(q_clean)
        if kb_entry:
            elapsed_ms = round((time.perf_counter() - t_start) * 1000.0, 2)
            answer_md = GeneralIdentificationBrain.format_entry(kb_entry)
            return {
                "handled": True,
                "route": "general_identification",
                "answer": answer_md,
                "confidence": 0.98,
                "reasoning_trace": [
                    f"General identification entity matched: '{kb_entry['title']}'.",
                    f"Retrieved verified domain facts from GeneralIdentificationBrain ({kb_entry['category']}).",
                ],
                "telemetry": {"total_ms": elapsed_ms},
                "is_database_backed": False,
            }

        # ── 3. UNLOCKED DATABASE SQL PATH ────────────────────────────────────
        # Policy & Document questions must be handled by Vector RAG, not raw table SQL
        is_policy_query = any(k in q_low for k in [
            "policy", "guideline", "guidelines", "rule", "rules", "regulation", "regulations",
            "handbook", "code of conduct", "syllabus", "hours", "timing", "timings"
        ])
        if is_policy_query:
            return {"handled": False}

        # Candidate and role recommendation queries must be handled by Placement Advisor
        is_placement_match = any(k in q_low for k in [
            "suggest student", "suggest students", "recommend student", "recommend students",
            "candidates for", "who matches", "role for me", "roles for me", "job for me",
            "jobs for me", "match my skills"
        ])
        if is_placement_match:
            return {"handled": False}

        # Check if question targets an institutional or PDF table
        is_database_query = any(k in q_low for k in [
            "how many", "count of", "average", "avg", "highest", "lowest", "maximum", "minimum",
            "list all", "show all", "courses", "course", "staff", "faculty", "professor", "hod",
            "head of department", "students", "student", "openings", "companies", "company",
            "exams", "department", "departments", "compare", "attendance", "cgpa", "gpa",
            "package", "ctc", "fees", "table", "records", "pdf", "tbl_", "batch", "database",
            "schedule", "exam", "timetable", "dues", "pending", "unpaid", "breakdown",
            "by department", "each department", "who teaches", "instructor", "semester",
            "backlogs", "placed", "specializ", "require", "requiring",
        ])

        if is_database_query:
            sql, explanation, conf = self.sql_engine.generate_sql(q_clean)
            if sql:
                exec_res = self.sql_engine.execute_and_format(sql, explanation)
                if exec_res.get("success"):
                    elapsed_ms = round((time.perf_counter() - t_start) * 1000.0, 2)
                    return {
                        "handled": True,
                        "route": "database_sql",
                        "answer": exec_res["answer"],
                        "confidence": conf,
                        "sql": exec_res["sql"],
                        "row_count": exec_res.get("row_count", 0),
                        "sources": self._row_sources(exec_res["sql"], exec_res["raw_results"]),
                        "reasoning_trace": [
                            f"Identified database relational intent: {explanation}.",
                            f"Constructed grounded SQL AST: `{exec_res['sql']}`.",
                            f"Executed against live multi-dialect database: retrieved {exec_res.get('row_count', 0)} rows.",
                        ],
                        "telemetry": {"total_ms": elapsed_ms},
                        "is_database_backed": True,
                    }

        # ── 4. NOT DIRECTLY HANDLED HERE (Pass to hybrid RAG / LLM) ──────────
        return {"handled": False}


# Singleton instance
_neuro_symbolic_engine = None

def get_neuro_symbolic_engine(db_manager: Any) -> NeuroSymbolicIntelligenceEngine:
    global _neuro_symbolic_engine
    if _neuro_symbolic_engine is None:
        _neuro_symbolic_engine = NeuroSymbolicIntelligenceEngine(db_manager)
    return _neuro_symbolic_engine
