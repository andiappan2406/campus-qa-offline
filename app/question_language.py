"""Normalize complete, unambiguous profile requests before database routing."""
import re
import unicodedata

from app.institutional import STUDENT_FIELDS

# Only consume known words. An unfamiliar qualifier must reach the full router.
FRAME = re.compile(
    r"\b(?:please|kindly|could|can|would|you|tell|show|give|provide|display|fetch|"
    r"share|let|know|me|my|mine|i|want|to|see|what|whats|is|are|was|were|"
    r"the|of|in|for|at|on|did|get|got|obtain|obtained|achieve|achieved|"
    r"how|much|have|had|do|recorded|secured|secure|as|records?)\b"
)
SCHOOL = {
    "tenth_pct": r"10\s*th|tenth|sslc|ssc|matriculation|tenth_pct|(?:class|grade|std|standard)\s*(?:10|ten|x)|(?:10|x)\s*(?:grade|std|standard)",
    "twelfth_pct": r"12\s*th|twelfth|twelth|hsc|hssc|plus\s*two|\+2|twelfth_pct|(?:class|grade|std|standard)\s*(?:12|twelve|xii)|(?:12|xii)\s*(?:grade|std|standard)",
}
SCORE = re.compile(r"\b(?:per cent|percent(?:age)?s?|pct|marks?|scores?|scored|result|aggregate)\b|%")
ORDINALS = "first second third fourth fifth sixth seventh eighth ninth tenth".split()
ALIASES = {
    "current cgpa": "cgpa", "total credits": "credits_earned",
    "department name": "branch_name", "year joining": "admission_year",
    "current sem": "current_semester", "registered credits": "credits_registered",
    "c g p a": "cgpa", "overall gpa": "cgpa", "cumulative gpa": "cgpa",
    "total credits earned": "credits_earned", "registration number": "student_id",
    "roll no": "student_id", "email address": "email", "full name": "full_name",
    "active backlogs": "current_arrears", "standing arrears": "current_arrears",
    "year admission": "admission_year", "year graduation": "batch_year",
    "overall attendance": "What is my overall attendance percentage?",
    "attendance percentage": "What is my attendance percentage?",
}


def _one_edit(left: str, right: str) -> bool:
    """Distance <= 1, including adjacent swaps, as in RapidFuzz OSA."""
    if len(left) > len(right):
        left, right = right, left
    if len(right) - len(left) > 1:
        return False
    for i, char in enumerate(left):
        if char != right[i]:
            if len(left) != len(right):
                return left[i:] == right[i + 1:]
            return (left[i + 1:] == right[i + 1:] or
                    (left[i:i + 2][::-1] == right[i:i + 2] and left[i + 2:] == right[i + 2:]))
    return True


def _school_word(match: re.Match) -> str:
    # Restrict correction to long metric words. Never guess a grade, ID or number.
    word = match[0]
    for metric in ("percentage", "percent", "aggregate"):
        if _one_edit(word, metric):
            return metric
    return word


def conversational_question(question: str) -> str:
    text = unicodedata.normalize("NFKC", question).replace("’", "'")
    text = " ".join(text.split())
    text = re.sub(r"^(?:(?:hey|hi|please|kindly|can you|could you|would you)[, ]+)+", "", text, flags=re.I)
    text = re.sub(r"[, ]+(?:please|thanks)[?.!]*$", "", text, flags=re.I)
    return text or question


def definition_term(question: str) -> str | None:
    text = question.casefold().strip(" ?!.")
    if re.search(r"\b(?:my|mine|i|our|me personally)\b", text):
        return None
    text = re.sub(r" (?:in simple (?:terms|words)|to me|with an example)$", "", text)
    match = re.fullmatch(
        r"(?:(?:what (?:is|are)|what's|define|explain|describe|tell me about|"
        r"(?:tell me |give me )?(?:the )?(?:definition|meaning|full form) of|what is meant by) "
        r"(?:(?:the )?(?:meaning|definition|full form) of )?(.+?)|"
        r"what (?:does|do) (.+?) (?:mean|stand for)|(.+?) (?:meaning|definition|full form)|"
        r"how (?:is|are) (.+?) calculated)", text,
    )
    if not match:
        return None
    term = next(group for group in match.groups() if group)
    return re.sub(r"^(?:the|an?|a) ", "", term).replace("_", " ")


def canonical_question(question: str) -> str:
    text = unicodedata.normalize("NFKC", question).casefold().replace("’", "'")
    text = re.sub(r"\bwhat's\b", "what is", text)
    text = re.sub(r"[.,?!:;\-]+", " ", text)
    phrasing = " ".join(text.split())
    if re.fullmatch(r"(?:what is |show )?my (?:current )?(?:arrears?|backlogs?) count", phrasing):
        return "current_arrears"
    # Keep words such as "in", "and" and "of" inside actual course titles.
    attendance = re.sub(r"\b(?:attendence|attandance|attendace)\b", "attendance", text)
    attendance = re.sub(r"^(?:(?:what is|show|tell me|please|my|the)\s+)+", "", attendance.strip())
    if not re.search(r"\b(?:rules?|policy|minimum|eligib\w*|exams?|required|enough|condonation|above|below|average|overall|percentage of students)\b", attendance):
        match = re.fullmatch(r"attendance(?: percentage)?\s+(?:in|for|of|is)\s+(.+)|(.+?)\s+attendance(?: percentage)?", attendance)
        if match:
            title = (match[1] or match[2]).strip()
            if title not in {"current", "my", "the"}:
                rewritten = f"my attendance in {title}"
                return question if rewritten == question.casefold() else rewritten
    core = " ".join(FRAME.sub(" ", text).split())
    core = re.sub(r"^(?:list|check|find|retrieve|view|showing) ", "", core)
    core = re.sub(r"\b(?:attendence|attandance|attendace)\b", "attendance", core)
    if not core:
        return question
    # Bare numbers are grades only alongside a score word. "10%" is a quantity.
    if re.fullmatch(r"(?:10|12|ten|twelve) (?:marks?|percentage|percent|pct|scores?|results?)|(?:marks?|percentage|percent|pct|scores?|results?) (?:10|12|ten|twelve)", core):
        return "tenth_pct" if re.search(r"\b(?:10|ten)\b", core) else "twelfth_pct"
    remainder = core
    fields = []
    for field, pattern in SCHOOL.items():
        remainder, count = re.subn(rf"(?<!\w)(?:{pattern})(?!\w)", " ", remainder)
        if count:
            fields.append(field)
    if fields:
        remainder = re.sub(r"\b[a-z]{6,11}\b", _school_word, remainder)
        # A score verb can be followed by a board name without an explicit unit.
        rest = SCORE.sub(" ", remainder)
        rest = re.sub(r"\b(?:class|grade|std|standard|boards?|exams?|examinations?|and|both|overall|final|academic|profile|listed|shown|according|from|outcome)\b|[&/]", " ", rest)
        if not rest.strip() and (SCORE.search(remainder) or core in fields):
            if len(fields) == 2:
                return "What are my 10th and 12th marks?"
            return fields[0]

    # Extract semester and metric independently, in either order.
    term = core
    if re.search(r"\bsem(?:ester)?(?=\b|\d)", term):
        for number, word in enumerate(ORDINALS, 1):
            term = re.sub(rf"\b{word}\b", str(number), term)
        term = re.sub(r"(?<=\d)(?:st|nd|rd|th)\b", "", term)
        match = re.search(r"\b(?:sem(?:ester)?\s*(\d{1,2})|(\d{1,2})\s*sem(?:ester)?)\b", term)
        if match:
            number = match[1] or match[2]
            metric = " ".join((term[:match.start()] + " " + term[match.end():]).split())
            if re.fullmatch(r"report card|mark ?sheet|scorecard|transcript", metric):
                return f"my semester {number} results"
            if re.fullmatch(r"semester grade point average|s g p a|sgpa|gpa|grade point average", metric):
                return f"What is my SGPA in semester {number}?"
            if re.fullmatch(r"(?:overall |final )?(?:results?|grades?|marks?)", metric):
                return f"my semester {number} " + re.sub(r"^(?:overall|final) ", "", metric)
            if re.fullmatch(r"(?:(?:exam|examination|subject wise|course wise|internal|external|total) )?(?:marks?|grades?|results?|grade points?)", metric):
                return f"my semester {number} {metric}"
            if re.fullmatch(r"credits(?: earned| registered)?|(?:earned|registered) credits|(?:pending )?arrears|backlogs|summary", metric):
                return f"my semester {number} " + ("semester summary" if metric == "summary" else metric)
    if core in ALIASES:
        return ALIASES[core]
    for field, label, pattern in STUDENT_FIELDS:
        if core in (field, field.replace("_", " "), label.casefold()) or re.fullmatch(pattern, core):
            return field
    scoped = _scoped_request(core)
    return scoped if scoped and scoped != question.casefold() else question


def _scoped_request(core: str) -> str | None:
    """Keep the subject intact when moving a metric before a course name."""
    if re.search(r"\b(?:10|12|10th|12th|tenth|twelfth|sslc|hsc|ssc)\b", core):
        return None
    for pattern, target in (
        (r"(?:current |enrolled |registered )?(?:courses?|subjects?|modules?)", "my current courses"),
        (r"(?:overall |current )?attendance(?: percentage| %)?", "What is my attendance percentage?"),
        (r"(?:placement )?offers?", "my placement offers"),
        (r"placement eligibility", "am I eligible for placements"),
        (r"(?:technical )?skills?", "my skills"),
        (r"(?:exam )?(?:time ?table|schedule)", "my " + core.replace("time table", "timetable")),
        (r"(?:latest )?(?:results|grades|marks)", "my latest results"),
        (r"(?:current |active )?(?:backlogs?|arrears?)", "current_arrears"),
        (r"(?:academic |student )?profile", "my student profile"),
    ):
        if re.fullmatch(pattern, core):
            return target
    timetable = re.fullmatch(r"(monday|tuesday|wednesday|thursday|friday|saturday|sunday) (?:schedule|time ?table)", core)
    if timetable:
        return f"my timetable on {timetable[1]}"
    # Preserve policy, comparisons and qualified requests for the full router.
    if re.search(r"\b(?:minimum|required|policy|rules?|exam|eligible|above|below|cutoff|placement|average|sem(?:ester)?|previous|last|next|low|enough|and|or)\b", core):
        return None
    metric = r"attendance(?: percentage| %)?|(?:(?:internal|external|total) )?(?:marks?|grades?|results?)"
    for pattern in (rf"(?P<metric>{metric}) (?P<name>.+)", rf"(?P<name>.+?) (?P<metric>{metric})"):
        match = re.fullmatch(pattern, core)
        if match:
            name = match["name"]
            if re.fullmatch(r"\d+|(?:10|12)th|tenth|twelfth|class\s+\w+", name):
                return None
            return f"my {match['metric'].replace(' %', ' percentage')} in {name}"
    return None


def normalize_semesters(text: str) -> str:
    """Keep explicit semester constraints consistent across rule and model paths."""
    numbers = {word: str(i) for i, word in enumerate(ORDINALS, 1)}
    number = r"(?:\d{1,2}(?:st|nd|rd|th)?|" + "|".join(numbers) + ")"
    def replace(match):
        token = (match[1] or match[2]).lower()
        return "semester " + numbers.get(token, re.sub(r"\D", "", token))
    return re.sub(rf"\b(?:sem(?:ester)?\.?\s*({number})|({number})\s*sem(?:ester)?)\b",
                  replace, text, flags=re.I)


# The model only selects a metric. A separate check requires supporting words
# and preserves the exact semester supplied by the user.
TERM_INTENTS = {
    "results": ("course-by-course results, report card, marksheet or how the student performed",
                r"report card|mark ?sheet|transcript|perform(?:ance|ed)?|how did i do|scorecard|how did i fare"),
    "sgpa": ("semester GPA or grade point average", r"gpa|sgpa|grade point average"),
    "credits": ("credits earned or completed", r"credits? (?:earned|completed)|(?:earned|completed) credits?"),
    "backlogs": ("pending arrears or backlogs", r"backlogs?|arrears?"),
}


def term_candidates(question: str) -> dict[str, str]:
    if re.fullmatch(r"(?:what is my sgpa in semester \d+\?|my semester \d+ .+)", question, re.I):
        return {}
    if len(re.findall(r"\bsemester \d+\b", question, re.I)) != 1 or re.search(
        r"\b(?:policy|rules?|eligibility|attendance|placements?|exam dates?|schedule|highest|lowest|"
        r"failed|passed|internal|external|attempt|only|compare|above|below|without|except|and|or|"
        r"[a-z]{2,5}\d{3})\b", question, re.I
    ):
        return {}
    return {key: desc for key, (desc, pattern) in TERM_INTENTS.items()
            if re.search(rf"\b(?:{pattern})\b", question, re.I)}
