"""Qwen 2.5 fallback: builds a small prompt from the profile card and checks the answer before it is shown.
The rules (Engine) answer first. This is used only when no rule fits.

    from llm_prompt import build_messages, verify, ask_ollama
    msgs, tags = build_messages(profiles, student_id, question)
    text = ask_ollama(msgs)                 # local Ollama server, model qwen2.5:3b (no internet needed after the model is pulled)
    ok, why = verify(text, msgs)            # False -> refuse instead of showing it
"""
import json, re, urllib.request
import profile_cards as pc

SYSTEM = """You are the college assistant for one student. Answer ONLY from the CONTEXT below.
Rules:
1. Use only facts and numbers that appear in the CONTEXT. Never guess or use outside knowledge.
2. If the CONTEXT does not contain the answer, reply exactly: I don't have that information in the college records.
3. Copy numbers exactly as written. Do not round, add up or invent numbers.
4. Course codes (like CSE301) and role IDs (like ROL0001) are written exactly in the CONTEXT; use them as keys.
5. End the answer with the tags of the lines you used, like (Source: [sql:results:2023CSE127]).
6. Answer about this student only. Keep the answer short and in simple words.

FIELD MEANINGS:
{dictionary}
"""


def build_messages(profiles, student_id, question, max_chars=3200):
    card = profiles.card(student_id, question, max_chars=max_chars)
    extra = []
    for m in re.finditer(r"\bROL\d{4}\b", question, re.I):
        extra.append(profiles.role_card(m.group(0).upper()))
        extra.append(profiles.match_text(student_id, m.group(0).upper()))
    for m in re.finditer(r"\b[A-Za-z]{2,4}[ -]?\d{3}\b", question):
        c = profiles.course_card(re.sub(r"[ -]", "", m.group(0)).upper())
        if c:
            extra.append(c)
    pol = profiles.policy_text(question)
    context = "\n".join([card] + [e for e in extra if e] + ([pol] if pol else []))
    system = SYSTEM.format(dictionary=profiles.dictionary())
    msgs = [{"role": "system", "content": system},
            {"role": "user", "content": f"CONTEXT:\n{context}\n\nQUESTION: {question}"}]
    return msgs, re.findall(r"\[[a-z_]+:[^\]]+\]", context)


def verify(answer, msgs):
    """Every number and every [tag] in the answer must appear in the context. Returns (ok, reason)."""
    context = msgs[-1]["content"]
    for t in re.findall(r"\[[a-z_]+:[^\]]+\]", answer):
        if t not in context:
            return False, f"unknown source tag {t}"
    body = re.sub(r"\[[^\]]*\]", " ", answer)
    for n in re.findall(r"\d+(?:\.\d+)?", body):
        if n not in context and n.rstrip("0").rstrip(".") not in context:
            return False, f"number {n} is not in the records"
    return True, "ok"


def ask_ollama(msgs, model="qwen2.5:3b", url="http://localhost:11434/api/chat", timeout=120):
    body = json.dumps({"model": model, "messages": msgs, "stream": False,
                       "options": {"temperature": 0, "num_ctx": 4096, "num_predict": 300}}).encode()
    req = urllib.request.Request(url, body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)["message"]["content"].strip()
