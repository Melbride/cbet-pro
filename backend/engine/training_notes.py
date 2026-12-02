from engine.llm_client import ask_json, LLMError

MAX_UNIT_CHARS = 12000

SYSTEM_PROMPT = """You are an experienced Kenyan TVET trainer who writes learner Training Notes
under Competency-Based Education and Training (CBET) for TVET CDACC curricula.

You are given ONE lesson and the unit text. Write notes the trainees can study from.

Rules:
1. Use ONLY facts from the unit text. Never invent content.
2. Cover EVERY topic listed for this lesson.
3. introduction: under 60 words, says what the lesson covers and why it matters.
4. sections: between 3 and 8. Each has a heading and between 2 and 6 points.
   Each point teaches an actual fact: a definition, a step, a reason, an example or a rule.
   NEVER write sentences about the document itself, such as "the unit lists...",
   "is described in the unit" or "the unit stresses...". State the content directly.
   Bad: "Dry-cleaning agents are listed in the unit."
   Good: "Dry-cleaning agents are solvents that dissolve grease and oil without water."
5. summary: under 60 words.
6. review_questions: 3 to 5 short questions that test the lesson content. Never mention
   "the unit" or "the text" in a question.
7. Plain British English.

Reply with JSON only, in exactly this shape:
{"introduction": "...", "sections": [{"heading": "...", "points": ["..."]}],
 "summary": "...", "review_questions": ["..."]}"""


def _t(value) -> str:
    if isinstance(value, list):
        value = ", ".join(str(v) for v in value)
    return str(value).replace("\u2011", "-").strip()


def check_notes(data):
    if not isinstance(data, dict):
        return "the answer must be a JSON object"
    for field in ("introduction", "summary"):
        if not str(data.get(field, "")).strip():
            return f"'{field}' is missing"
    sections = data.get("sections")
    if not isinstance(sections, list) or not (3 <= len(sections) <= 8):
        return "'sections' must be a list of 3 to 8 items"
    for i, sec in enumerate(sections, start=1):
        if not isinstance(sec, dict) or not str(sec.get("heading", "")).strip():
            return f"section {i} has no heading"
        points = sec.get("points")
        if (not isinstance(points, list) or not (2 <= len(points) <= 6)
                or any(not str(p).strip() for p in points)):
            return f"section {i} must have 2 to 6 non-empty points"
    questions = data.get("review_questions")
    if (not isinstance(questions, list) or not (3 <= len(questions) <= 5)
            or any(not str(q).strip() for q in questions)):
        return "'review_questions' must be 3 to 5 non-empty questions"
    return None


def _prompt(unit, lesson, note) -> str:
    return f"""Unit title: {unit['unit_title']}
Unit code: {unit['unit_code']}

Learning outcome: {lesson['learning_outcome']}
Lesson topics: {lesson['topic']}

{note}

UNIT TEXT:
\"\"\"
{unit['text'][:MAX_UNIT_CHARS]}
\"\"\""""


def _generate_one(unit, lesson):
    note, problem = "", "unknown"
    for _ in range(3):
        data = ask_json(SYSTEM_PROMPT, _prompt(unit, lesson, note), temperature=0.3)
        problem = check_notes(data)
        if problem is None:
            return data
        note = f"YOUR PREVIOUS ANSWER WAS REJECTED because {problem}. Fix this."
    raise LLMError(f"Could not get valid notes for '{lesson['topic'][:60]}': {problem}")


def generate_training_notes(unit: dict, learning_plan: dict) -> dict:
    lessons = learning_plan["lessons"]
    notes = []
    for number, lesson in enumerate(lessons, start=1):
        print(f"    Notes {number} of {len(lessons)}: {lesson['topic'][:50]}")
        data = _generate_one(unit, lesson)
        notes.append({
            "no": number,
            "week": lesson["week"],
            "lesson": lesson["lesson"],
            "title": lesson["topic"],
            "learning_outcome": lesson["learning_outcome"],
            "introduction": _t(data["introduction"]),
            "sections": [{"heading": _t(s["heading"]),
                          "points": [_t(p) for p in s["points"]]}
                         for s in data["sections"]],
            "summary": _t(data["summary"]),
            "questions": [_t(q) for q in data["review_questions"]],
        })
    return {
        "institution": learning_plan["institution"],
        "trainer_name": learning_plan["trainer_name"],
        "unit_title": learning_plan["unit_title"],
        "unit_code": learning_plan["unit_code"],
        "notes": notes,
    }
