import re
from engine.llm_client import ask_json, LLMError

LESSON_MINUTES = 120
FIXED_MINUTES = 10          # bridge in, pre-assessment, post-assessment, summary
MAX_UNIT_CHARS = 12000      # keeps each request small

SYSTEM_PROMPT = """You are an experienced Kenyan TVET trainer who writes Session Plans
under Competency-Based Education and Training (CBET) for TVET CDACC curricula.

You are given ONE lesson from a Learning Plan, plus the unit text.

Rules:
1. Teach ONLY the topic given for this lesson. Use the unit text for facts. Never invent content.
2. objectives: 2 to 4 items. Each starts with an action verb (Define, Identify, Demonstrate,
   Perform, Explain...). Do NOT write "By the end of the session": the document prints it once above the list.
3. bridge_in: how the trainer opens the lesson. Link it ONLY to the "Previous lesson topic" you are given.
   If it says "none", link it to the trainees' everyday experience. Never mention any other lesson.
    Never say "yesterday" or "last week": the lessons may be on the same day.
4. pre_assessment: a short check of what trainees already know.
5. steps: the participatory learning table. Give between 4 and 6 steps in teaching order.
   Each step has: minutes (a whole number, multiple of 5), trainer (what the trainer does),
   trainee (what trainees do), aids (learning aids or materials used).
   The step minutes MUST add up to exactly the number of minutes you are told.
6. post_assessment: how the trainer checks that the objectives were achieved.
7. summary: how the trainer closes the lesson.
8. Keep every text field under 40 words. Use plain British English.

Reply with JSON only, in exactly this shape:
{"objectives": ["..."], "bridge_in": "...", "pre_assessment": "...",
 "steps": [{"minutes": 20, "trainer": "...", "trainee": "...", "aids": "..."}],
 "post_assessment": "...", "summary": "..."}"""

TEXT_FIELDS = ["bridge_in", "pre_assessment", "post_assessment", "summary"]


def _as_text(value) -> str:
    """Make any AI value a clean single string."""
    if isinstance(value, list):
        value = ", ".join(str(v) for v in value)
    return str(value).replace("\u2011", "-").strip()


def _clean_objective(value) -> str:
    """Remove the 'By the end of the session...' lead-in if the AI added it anyway."""
    text = re.sub(r"by the end of the session,?\s*(the )?trainee (should|will) be able to",
                  "", _as_text(value), flags=re.IGNORECASE)
    return text.strip(" ,.")


def check_session(data, step_minutes: int):
    """Return a description of the problem, or None if the session is fine."""
    if not isinstance(data, dict):
        return "the answer must be a JSON object"
    objectives = data.get("objectives")
    if not isinstance(objectives, list) or not (2 <= len(objectives) <= 4):
        return "'objectives' must be a list of 2 to 4 items"
    for field in TEXT_FIELDS:
        if not str(data.get(field, "")).strip():
            return f"'{field}' is missing"
    steps = data.get("steps")
    if not isinstance(steps, list) or not (4 <= len(steps) <= 6):
        return "'steps' must be a list of 4 to 6 items"
    total = 0
    for i, step in enumerate(steps, start=1):
        if not isinstance(step, dict):
            return f"step {i} is not an object"
        for field in ("trainer", "trainee", "aids"):
            if not str(step.get(field, "")).strip():
                return f"step {i} is missing '{field}'"
        try:
            minutes = int(step.get("minutes"))
        except (TypeError, ValueError):
            return f"step {i} has no whole-number 'minutes'"
        if minutes <= 0:
            return f"step {i} has zero or negative minutes"
        total += minutes
    if total != step_minutes:
        return f"the step minutes add up to {total} but must add up to exactly {step_minutes}"
    return None


def build_user_prompt(unit, lesson, step_minutes, previous, note) -> str:
    return f"""Unit title: {unit['unit_title']}
Unit code: {unit['unit_code']}

Learning outcome: {lesson['learning_outcome']}
Lesson topic: {lesson['topic']}
Previous lesson topic: {previous}
Learning activities planned: {lesson['activities']}
Resources planned: {lesson['resources']}
Assessment planned: {lesson['assessment']}

The participatory learning steps must add up to exactly {step_minutes} minutes.

{note}

UNIT TEXT:
\"\"\"
{unit['text'][:MAX_UNIT_CHARS]}
\"\"\""""


def _generate_one(unit, lesson, step_minutes, previous):
    note = ""
    problem = "unknown"
    for attempt in range(3):
        prompt = build_user_prompt(unit, lesson, step_minutes, previous, note)
        data = ask_json(SYSTEM_PROMPT, prompt)
        problem = check_session(data, step_minutes)
        if problem is None:
            return data
        note = f"YOUR PREVIOUS ANSWER WAS REJECTED because {problem}. Fix this."
    raise LLMError(f"Could not get a valid session plan for '{lesson['topic']}': {problem}")


def generate_session_plans(unit: dict, learning_plan: dict,
                           lesson_minutes: int = LESSON_MINUTES) -> dict:
    """Return the data the Session Plans Word template needs (one session per lesson)."""
    step_minutes = lesson_minutes - 4 * FIXED_MINUTES
    sessions = []
    lessons = learning_plan["lessons"]

    for number, lesson in enumerate(lessons, start=1):
        print(f"    Session {number} of {len(lessons)}: {lesson['topic'][:50]}")
        previous = (lessons[number - 2]["topic"] if number > 1
                    else "none (first lesson of the unit)")
        data = _generate_one(unit, lesson, step_minutes, previous)
        sessions.append({
            "session_no": number,
            "week": lesson["week"],
            "lesson": lesson["lesson"],
            "title": lesson["topic"],                        # copied, not generated
            "learning_outcome": lesson["learning_outcome"],  # copied
            "resources": lesson["resources"],                # copied
            "duration": lesson_minutes,
            "objectives": [_clean_objective(o) for o in data["objectives"]],
            "bridge_in": {"minutes": FIXED_MINUTES, "text": _as_text(data["bridge_in"])},
            "pre_assessment": {"minutes": FIXED_MINUTES, "text": _as_text(data["pre_assessment"])},
            "steps": [{
                "minutes": int(s["minutes"]),
                "trainer": _as_text(s["trainer"]),
                "trainee": _as_text(s["trainee"]),
                "aids": _as_text(s["aids"]),
            } for s in data["steps"]],
            "post_assessment": {"minutes": FIXED_MINUTES, "text": _as_text(data["post_assessment"])},
            "summary": {"minutes": FIXED_MINUTES, "text": _as_text(data["summary"])},
        })

    return {
        "institution": learning_plan["institution"],
        "trainer_name": learning_plan["trainer_name"],
        "unit_title": learning_plan["unit_title"],
        "unit_code": learning_plan["unit_code"],
        "level": learning_plan["level"],
        "cycle": learning_plan["cycle"],
        "lesson_minutes": lesson_minutes,
        "sessions": sessions,
    }