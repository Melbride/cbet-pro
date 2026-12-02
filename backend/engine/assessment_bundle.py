from engine.llm_client import ask_json, LLMError

MAX_UNIT_CHARS = 12000

SYSTEM_PROMPT = """You are an experienced Kenyan TVET assessor who writes assessment tools
under Competency-Based Education and Training (CBET) for TVET CDACC curricula.

You are given ONE learning outcome, the topics taught for it, and the unit text.

Rules:
1. Use ONLY facts from the unit text. Never invent content.
2. written: 4 or 5 questions (mix recall and application). Each has: question,
   marks (a whole number from 1 to 6), answer (the marking points, under 40 words).
3. practical: one realistic task the trainee performs ("task", under 40 words) and
   4 to 8 "criteria". Each criterion is one observable action the assessor ticks,
   starting with a verb (e.g. "Sorts items by fabric type").
4. oral: 3 questions, each with the expected answer (under 30 words).
5. Write every question the way it would appear in a real exam. NEVER mention "the unit",
   "the text", "the curriculum" or a section number. A trainee must be able to answer it
   without having seen the unit document.
6. Plain British English.

Reply with JSON only, in exactly this shape:
{"written": [{"question": "...", "marks": 3, "answer": "..."}],
 "practical": {"task": "...", "criteria": ["..."]},
 "oral": [{"question": "...", "answer": "..."}]}"""


def _t(value) -> str:
    if isinstance(value, list):
        value = ", ".join(str(v) for v in value)
    return str(value).replace("\u2011", "-").strip()


def check_outcome(data):
    if not isinstance(data, dict):
        return "the answer must be a JSON object"
    written = data.get("written")
    if not isinstance(written, list) or not (4 <= len(written) <= 5):
        return "'written' must be 4 or 5 questions"
    for i, q in enumerate(written, start=1):
        if not isinstance(q, dict):
            return f"written question {i} is not an object"
        if not str(q.get("question", "")).strip() or not str(q.get("answer", "")).strip():
            return f"written question {i} needs a question and an answer"
        try:
            if not (1 <= int(q.get("marks")) <= 10):
                return f"written question {i} needs marks from 1 to 10"
        except (TypeError, ValueError):
            return f"written question {i} needs whole-number marks"
    practical = data.get("practical")
    if not isinstance(practical, dict) or not str(practical.get("task", "")).strip():
        return "'practical' needs a task"
    criteria = practical.get("criteria")
    if (not isinstance(criteria, list) or not (4 <= len(criteria) <= 8)
            or any(not str(c).strip() for c in criteria)):
        return "'practical.criteria' must be 4 to 8 non-empty items"
    oral = data.get("oral")
    if not isinstance(oral, list) or not (3 <= len(oral) <= 4):
        return "'oral' must be 3 or 4 questions"
    for i, q in enumerate(oral, start=1):
        if (not isinstance(q, dict) or not str(q.get("question", "")).strip()
                or not str(q.get("answer", "")).strip()):
            return f"oral question {i} needs a question and an answer"
    return None


def _prompt(unit, outcome, topics, note) -> str:
    return f"""Unit title: {unit['unit_title']}
Unit code: {unit['unit_code']}

Learning outcome: {outcome}
Topics taught for this outcome: {topics}

{note}

UNIT TEXT:
\"\"\"
{unit['text'][:MAX_UNIT_CHARS]}
\"\"\""""


def _generate_one(unit, outcome, topics):
    note, problem = "", "unknown"
    for _ in range(3):
        data = ask_json(SYSTEM_PROMPT, _prompt(unit, outcome, topics, note), temperature=0.3)
        problem = check_outcome(data)
        if problem is None:
            return data
        note = f"YOUR PREVIOUS ANSWER WAS REJECTED because {problem}. Fix this."
    raise LLMError(f"Could not get a valid assessment for '{outcome}': {problem}")


def generate_assessment_bundle(unit: dict, learning_plan: dict) -> dict:
    # Group the Learning Plan lessons by learning outcome, keeping their order
    outcomes: dict[str, list[str]] = {}
    for lesson in learning_plan["lessons"]:
        outcomes.setdefault(lesson["learning_outcome"], []).append(lesson["topic"])

    written, practicals, orals = [], [], []
    q_no = o_no = 0
    for p_no, (outcome, topic_list) in enumerate(outcomes.items(), start=1):
        print(f"    Assessment {p_no} of {len(outcomes)}: {outcome[:50]}")
        data = _generate_one(unit, outcome, "; ".join(topic_list))
        for q in data["written"]:
            q_no += 1
            written.append({"no": q_no, "outcome": outcome,
                            "question": _t(q["question"]),
                            "marks": int(q["marks"]),
                            "answer": _t(q["answer"])})
        practicals.append({"no": p_no, "outcome": outcome,
                           "task": _t(data["practical"]["task"]),
                           "criteria": [_t(c) for c in data["practical"]["criteria"]]})
        for q in data["oral"]:
            o_no += 1
            orals.append({"no": o_no, "outcome": outcome,
                          "question": _t(q["question"]),
                          "answer": _t(q["answer"])})

    return {
        "institution": learning_plan["institution"],
        "trainer_name": learning_plan["trainer_name"],
        "unit_title": learning_plan["unit_title"],
        "unit_code": learning_plan["unit_code"],
        "level": learning_plan["level"],
        "cycle": learning_plan["cycle"],
        "total_marks": sum(q["marks"] for q in written),
        "written": written,
        "practicals": practicals,
        "orals": orals,
    }