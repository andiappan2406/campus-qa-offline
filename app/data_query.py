"""Validated, read-only queries over the final database handover."""

from dataclasses import dataclass
from pathlib import Path
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.institutional import STUDENT_FIELDS, connect
from app.llm_engine import generate_query_plan
from app.models import Source
from app.student_context import connect_context


@dataclass(frozen=True)
class Dataset:
    database: str
    table: str
    fields: str
    numeric: str = ""
    private: bool = False


DATASETS = {
    "profile": Dataset("student", "v_student_profile", " ".join(field for field, _, _ in STUDENT_FIELDS if field != "email") + " tenth_pct twelfth_pct", "admission_year batch_year current_semester cgpa credits_earned current_arrears history_arrears current_sem_attendance_pct tenth_pct twelfth_pct education_gap_years", True),
    "semester": Dataset("student", "semester_summary", "semester sgpa credits_registered credits_earned pending_arrears", "semester sgpa credits_registered credits_earned pending_arrears", True),
    "results": Dataset("student", "results", "course_code semester academic_year exam_session attempt_no attempt_type internal_marks external_marks total_marks grade grade_point result", "semester attempt_no internal_marks external_marks total_marks grade_point", True),
    "attendance": Dataset("student", "attendance", "course_code semester classes_held classes_attended attendance_pct as_of_date", "semester classes_held classes_attended attendance_pct", True),
    "timetable": Dataset("student", "v_student_timetable", "course_code day_of_week period_no start_time end_time activity slot_type room", "period_no", True),
    "exams": Dataset("student", "v_student_exams", "course_code semester exam_type exam_date session start_time end_time", "semester", True),
    "student_skills": Dataset("student", "v_student_skill_matrix", "skill_name level source", "level", True),
    "offers": Dataset("student", "v_placement_outcomes", "offer_id company_name role_title category ctc_lpa offer_date offer_status", "ctc_lpa", True),
    "roles": Dataset("placement", "v_role_overview", "role_id company_name sector company_type company_tier role_title role_family category job_type ctc_min_lpa ctc_max_lpa work_location openings min_cgpa min_10th_pct min_12th_pct max_current_arrears max_history_arrears max_education_gap_years min_attendance_pct drive_date registration_deadline drive_mode drive_status", "ctc_min_lpa ctc_max_lpa openings min_cgpa min_10th_pct min_12th_pct max_current_arrears max_history_arrears max_education_gap_years min_attendance_pct"),
    "companies": Dataset("placement", "companies", "company_id company_name sector company_type tier hq_city"),
    "policies": Dataset("knowledge", "documents", "doc_id title category version effective_date summary"),
}

DATASET_TERMS = {
    "profile": r"profile|cgpa|school marks",
    "semester": r"sgpa|semester summary|credits earned|credits registered",
    "results": r"marks?|grades?|results?|attempts?",
    "attendance": r"attendance|classes held|classes attended",
    "timetable": r"timetable|rooms?|periods?",
    "exams": r"exam schedule|exams?|exam dates",
    "student_skills": r"skills?|proficiency",
    "offers": r"offers?",
    "roles": r"roles?|openings?|drives?|placements?",
    "companies": r"companies|employers",
    "policies": r"polic(?:y|ies)|documents",
}

FIELD_PHRASES = {
    "min_cgpa": "minimum cgpa",
    "min_attendance_pct": "minimum attendance percentage",
    "ctc_max_lpa": "maximum ctc",
    "ctc_min_lpa": "minimum ctc",
    "attendance_pct": "attendance percentage",
    "current_sem_attendance_pct": "current semester attendance percentage",
    "hq_city": "headquarters",
}


class Filter(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    field: str
    op: Literal["eq", "contains", "gt", "gte", "lt", "lte"]
    value: str | int | float


class QueryPlan(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    dataset: str
    operation: Literal["list", "count", "avg", "min", "max", "sum"]
    fields: list[str] = Field(default_factory=list, max_length=5)
    filters: list[Filter] = Field(default_factory=list, max_length=5)
    order: str | None = None
    descending: bool = False
    limit: int = Field(ge=1, le=25, default=10)


def answer_data_query(root: Path, question: str, *, student_id: str | None = None, use_llm: bool = True):
    available = {name: data.fields for name, data in DATASETS.items() if data.private == bool(student_id)}
    matches = {name: fields for name, fields in available.items()
               if re.search(rf"\b(?:{DATASET_TERMS[name]})\b", question, re.I)}
    if matches:
        available = matches
    plan = compile_explicit_query(question, available)
    try:
        if plan is None:
            if not use_llm:
                return None
            schema = QueryPlan.model_json_schema()
            schema["properties"]["dataset"] = {"type": "string", "enum": list(available)}
            raw = generate_query_plan(question, available, schema)
            if raw is None:
                return None
            plan = QueryPlan.model_validate_json(raw)
        if plan.dataset not in available:
            return None
        expected_operation = requested_operation(question)
        if expected_operation and plan.operation != expected_operation:
            return None
        return execute_plan(root, plan, question, student_id=student_id)
    except (ValidationError, ValueError):
        return None


def compile_explicit_query(question: str, available: dict[str, str]) -> QueryPlan | None:
    """Compile clear aggregate wording directly to avoid an unnecessary model call."""
    text = re.sub(r"\s+", " ", question.casefold().strip(" ?."))
    names = {
        "placement roles": "roles", "roles": "roles", "companies": "companies",
        "policy documents": "policies", "policies": "policies",
    }
    count = re.fullmatch(
        r"(?:how many |count (?:the )?)(placement roles|roles|companies|policy documents|policies)"
        r"(?: are recorded| are there| exist)?",
        text,
    )
    if count and names[count[1]] in available:
        return QueryPlan(dataset=names[count[1]], operation="count")

    listing = re.fullmatch(
        r"(?:list|show)(?: me)? (?:the )?(?:(\d+) )?(placement roles|roles|companies|policy documents|policies)",
        text,
    )
    if listing and names[listing[2]] in available:
        dataset = names[listing[2]]
        fields = {
            "roles": ["role_id", "role_title", "company_name"],
            "companies": ["company_id", "company_name", "hq_city"],
            "policies": ["doc_id", "title", "category"],
        }[dataset]
        limit = max(1, min(25, int(listing[1]))) if listing[1] else 10
        return QueryPlan(dataset=dataset, operation="list", fields=fields, order=fields[0], limit=limit)

    metric_aliases = {"minimum cgpa": "min_cgpa", "maximum ctc": "ctc_max_lpa",
                      "minimum ctc": "ctc_min_lpa", "attendance percentage": "attendance_pct"}
    operators = {"below": "lt", "less than": "lt", "above": "gt", "more than": "gt",
                 "at most": "lte", "at least": "gte"}
    count_filtered = re.fullmatch(
        r"how many (placement roles|roles) have (?:a |an )?([\w ]+?) "
        r"(below|less than|above|more than|at most|at least) (\d+(?:\.\d+)?)", text,
    )
    if count_filtered and "roles" in available:
        name, comparison, value = count_filtered.group(2, 3, 4)
        field = metric_aliases.get(name, name.replace(" ", "_"))
        if field in DATASETS["roles"].numeric.split():
            return QueryPlan(dataset="roles", operation="count", filters=[
                Filter(field=field, op=operators[comparison], value=float(value)),
            ])

    aggregate = re.fullmatch(
        r"what (?:is|are|was|were) (?:my |the )?(highest|lowest|average|maximum|minimum|total) "
        r"([\w ]+?)(?: (?:in|for) sem(?:ester)? (\d+))?", text,
    )
    if aggregate:
        metric, label, semester = aggregate.groups()
        field = metric_aliases.get(label, label.replace(" ", "_"))
        choices = [name for name in available if field in DATASETS[name].numeric.split()
                   and (not semester or "semester" in available[name].split())]
        if len(choices) == 1:
            operations = {"highest": "max", "maximum": "max", "lowest": "min", "minimum": "min",
                          "average": "avg", "total": "sum"}
            filters = [Filter(field="semester", op="eq", value=int(semester))] if semester else []
            return QueryPlan(dataset=choices[0], operation=operations[metric], fields=[field], filters=filters)
    return None


def requested_operation(question: str) -> str | None:
    if re.search(r"\b(?:top\s+\d+|list|which|show)\b", question, re.I):
        return None
    for words, operation in (
        (r"how many|count", "count"),
        (r"average|mean", "avg"),
        (r"highest|maximum", "max"),
        (r"lowest|minimum", "min"),
    ):
        if re.search(rf"\b(?:{words})\b", question, re.I):
            return operation
    return None


def execute_plan(root: Path, plan: QueryPlan, question: str, *, student_id: str | None = None):
    data = DATASETS.get(plan.dataset)
    if data is None or data.private != bool(student_id):
        raise ValueError("Dataset is outside the authorized scope")
    fields = set(data.fields.split())
    numeric = set(data.numeric.split())
    if not set(plan.fields) <= fields or plan.order and plan.order not in fields:
        raise ValueError("Unknown field")
    aggregate = plan.operation != "list"
    if plan.operation == "list":
        if not plan.fields:
            raise ValueError("A list requires fields")
        projection = ", ".join(plan.fields)
        if plan.dataset == "roles" and "role_id" in plan.fields and all(
            not field.startswith(("drive_", "registration_")) for field in (*plan.fields, plan.order or "")
        ):
            projection = "DISTINCT " + projection
    elif plan.operation == "count":
        if plan.fields:
            raise ValueError("Count expects no fields")
        projection = "COUNT(DISTINCT role_id) AS value" if plan.dataset == "roles" else "COUNT(*) AS value"
    else:
        if len(plan.fields) != 1 or plan.fields[0] not in numeric:
            raise ValueError("A numeric calculation requires one numeric field")
        projection = f"{plan.operation.upper()}({plan.fields[0]}) AS value"

    covered_fields = set(plan.fields) | {predicate.field for predicate in plan.filters}
    if plan.order:
        covered_fields.add(plan.order)
    # Preserve explicitly named, multiword parameters. For example, an answer
    # about internal and external marks must account for both metrics.
    question_words = " ".join(re.findall(r"[a-z0-9]+", question.casefold()))
    field_phrases = sorted(
        ((phrase, field) for field in fields
         for phrase in {field.replace("_", " "), FIELD_PHRASES.get(field, field)}
         if " " in phrase),
        key=lambda entry: (-len(entry[0]), entry[0], entry[1]),
    )
    for phrase, field in field_phrases:
        pattern = rf"\b{re.escape(phrase)}\b"
        if re.search(pattern, question_words):
            if field not in covered_fields:
                raise ValueError(f"The requested field {field} was omitted")
            question_words = re.sub(pattern, " ", question_words)

    semester = re.search(r"\bsem(?:ester)?\s+(\d+)\b", question, re.I)
    if semester and data.private and "semester" not in fields:
        raise ValueError("Dataset cannot represent the requested semester")
    if semester and "semester" in fields and not any(
        predicate.field == "semester" and predicate.op == "eq" and predicate.value == int(semester[1])
        for predicate in plan.filters
    ):
        raise ValueError("The requested semester was omitted")
    comparators = {"below": "lt", "less than": "lt", "above": "gt", "more than": "gt",
                   "at least": "gte", "at most": "lte"}
    for comparison, value in re.findall(
        r"\b(below|less than|above|more than|at least|at most)\s+(\d+(?:\.\d+)?)", question.casefold(),
    ):
        if not any(p.op == comparators[comparison] and p.value == float(value) for p in plan.filters):
            raise ValueError("The requested comparison was omitted")

    conditions = []
    params = []
    evidence_filters = []
    if data.private:
        conditions.append("student_id = ?")
        params.append(student_id)

    question_tokens = re.findall(r"[\w.]+", question.casefold().rstrip("?.! "))
    normalized = " ".join(question_tokens)
    operators = {"eq": "=", "gt": ">", "gte": ">=", "lt": "<", "lte": "<="}
    for predicate in plan.filters:
        if predicate.field not in fields:
            raise ValueError("Unknown filter field")
        value = predicate.value
        display = f"{value:g}" if isinstance(value, (int, float)) else value
        phrase = " ".join(re.findall(r"[\w.]+", display.casefold()))
        numeric_literal = isinstance(value, (int, float)) and any(
            float(token) == value for token in question_tokens if re.fullmatch(r"\d+(?:\.\d+)?", token)
        )
        if not numeric_literal and (not phrase or not re.search(rf"(?<![\w.]){re.escape(phrase)}(?![\w.])", normalized)):
            raise ValueError("Filter value was not expressed in the question")
        if predicate.field in numeric:
            if not isinstance(value, (int, float)) or predicate.op == "contains":
                raise ValueError("Invalid numeric comparison")
            condition = f"{predicate.field} {operators[predicate.op]} ?"
        elif not isinstance(value, str) or len(value) > 100 or predicate.op not in {"contains", "eq"}:
            raise ValueError("Invalid text comparison")
        elif predicate.op == "contains":
            condition = f"instr(lower({predicate.field}), lower(?)) > 0"
        else:
            condition = f"{predicate.field} = ? COLLATE NOCASE"
        conditions.append(condition)
        params.append(value)
        evidence_filters.append(f"{predicate.field.replace('_', ' ')} {predicate.op} {value}")

    sql = f"SELECT {projection} FROM {data.table}"
    if conditions:
        sql += " WHERE " + " AND ".join(conditions)
    if not aggregate:
        if plan.order:
            sql += f" ORDER BY {plan.order} {'DESC' if plan.descending else 'ASC'}"
        sql += " LIMIT ?"
        params.append(plan.limit + 1)
    context_tables = {
        "v_student_profile": "student_profile", "semester_summary": "semester_summary",
        "v_student_skill_matrix": "v_student_skill_matrix", "v_placement_outcomes": "v_placement_outcomes",
        "results": "results", "attendance": "attendance",
        "v_student_timetable": "v_student_timetable", "v_student_exams": "v_student_exams",
    }
    table = context_tables.get(data.table)
    if table:
        sql = sql.replace(f" FROM {data.table}", f" FROM {table}", 1)
    connection = connect_context(root) if table else connect(root, data.database)
    with connection as db:
        rows = db.execute(sql, params).fetchall()

    scope = f"{data.database}.db · {data.table}"
    if evidence_filters:
        scope += " · " + ", ".join(evidence_filters)
    if aggregate:
        value = rows[0]["value"]
        if value is None:
            return None
        label = {"count": "Matching rows", "avg": "Average", "min": "Minimum", "max": "Maximum", "sum": "Total"}[plan.operation]
        field = f" {plan.fields[0].replace('_', ' ')}" if plan.fields else ""
        answer = f"{label}{field}: {value:g}."
    elif rows:
        answer = "\n".join(
            "- " + " · ".join(f"{key.replace('_', ' ')}: {row[key] if row[key] is not None else 'unavailable'}"
                              for key in row.keys())
            for row in rows[:plan.limit]
        )
        if len(rows) > plan.limit:
            answer += f"\n\nShowing the first {plan.limit} matching rows."
    else:
        answer = "No records matched these filters."
    citation = f"student:{student_id}:query:{plan.dataset}" if data.private else f"{data.database}:query:{plan.dataset}"
    return answer, [Source(record_id=citation, snippet=f"{scope}\n{answer}")], "database_sql"
