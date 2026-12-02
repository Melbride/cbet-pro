import re
from engine.llm_client import ask_json, LLMError
from engine.outline import get_outcomes, allocate_lessons

MAX_PER_CALL = 10   # the most lessons we ask the AI to write in one request

SYSTEM_PROMPT = """You are an experienced Kenyan TVET trainer who prepares Learning Plans
under Competency-Based Education and Training (CBET) from TVET CDACC curricula.

Rules:
1. Use ONLY the unit text you are given. Topics must come from the "Content" column for the
   learning outcome you are asked to cover. Never invent topics.
2. You are given ONE learning outcome. Spread its Content across ALL of its lessons, in the
   order the Content appears, so the lessons together cover it from start to finish.
3. Do not repeat a topic that is listed as already covered.
4. Return EXACTLY the number of lessons requested, one item per lesson.
5. Fields for every lesson:
   - topic: the topic or sub-topic from the Content column for this lesson
   - activities: learning activities (demonstration, practical, group work, projects, ...)
   - resources: items taken from the unit's recommended resources
   - assessment: methods taken from the unit's suggested assessment methods
6. Keep each field under 25 words. Use plain British English.
7. Write topics without any numbering such as 1.1 or 2.3.

Reply with JSON only, in exactly this shape:
{"lessons": [{"topic": "...", "activities": "...", "resources": "...", "assessment": "..."}]}"""

AI_FIELDS = ["topic", "activities", "resources", "assessment"]


def build_user_prompt(unit, settings, outcome_title, count, done, outcome_total,
                      covered, note) -> str:
    """The part of the prompt that changes for every request."""
    covered_text = "; ".join(covered) if covered else "none yet"
    return f"""Unit title: {unit['unit_title']}
Unit code: {unit['unit_code']}
Training cycle: {settings['cycle']}

Learning outcome to cover: {outcome_title}
This outcome has {outcome_total} lessons in total. Write lessons {done + 1} to {done + count}.
Topics already covered in earlier lessons of this outcome (do not repeat): {covered_text}
Number of lessons required now: {count}

{note}

UNIT TEXT:
\"\"\"
{unit['text']}
\"\"\""""


def _strip_numbering(text: str) -> str:
    """Remove curriculum numbering like '1.4 ' or '2.10 ' from the start of a topic."""
    return re.sub(r"^\s*\d+\.\d+(\.\d+)*[.)]?\s+", "", text)


def _as_text(value) -> str:
    """The AI sometimes returns a list instead of a sentence; make it one string."""
    if isinstance(value, list):
        return ", ".join(str(v) for v in value)
    return str(value).strip()


def check_rows(rows, rows_needed: int):
    """Return a description of the problem, or None if the rows are fine."""
    if not isinstance(rows, list):
        return '"lessons" must be a list'
    if len(rows) != rows_needed:
        return f"it had {len(rows)} lessons but exactly {rows_needed} are required"
    for i, row in enumerate(rows, start=1):
        for field in AI_FIELDS:
            if not isinstance(row, dict) or not str(row.get(field, "")).strip():
                return f"lesson {i} is missing '{field}'"
    return None


def _generate_chunk(unit, settings, outcome_title, count, done, outcome_total, covered):
    """Ask the AI for `count` lessons of one outcome, checking and retrying."""
    note = ""
    for attempt in range(3):
        prompt = build_user_prompt(unit, settings, outcome_title, count, done,
                                   outcome_total, covered, note)
        rows = ask_json(SYSTEM_PROMPT, prompt).get("lessons")
        problem = check_rows(rows, count)
        if problem is None:
            return rows
        note = f"YOUR PREVIOUS ANSWER WAS REJECTED because {problem}. Fix this."
    raise LLMError(f"Could not get valid lessons for '{outcome_title}': {problem}")


def generate_learning_plan(unit: dict, settings: dict) -> dict:
    """Return the data the Learning Plan Word template needs."""
    per_week = settings["lessons_per_week"]
    total_rows = settings["weeks"] * per_week

    outcomes = get_outcomes(unit)                    # AI: outcomes and hours
    counts = allocate_lessons(outcomes, total_rows)  # code: lessons per outcome

    rows = []
    for outcome, outcome_total in zip(outcomes, counts):
        print(f"    {outcome['title']}: {outcome_total} lessons")
        done, covered = 0, []
        while done < outcome_total:
            count = min(MAX_PER_CALL, outcome_total - done)
            chunk = _generate_chunk(unit, settings, outcome["title"], count,
                                    done, outcome_total, covered)
            for row in chunk:
                entry = {"learning_outcome": outcome["title"]}   # exact wording, from code
                for field in AI_FIELDS:
                    entry[field] = _as_text(row[field])
                entry["topic"] = _strip_numbering(entry["topic"])
                rows.append(entry)
                covered.append(entry["topic"])
            done += count

    # We number the rows ourselves, so the numbering is always right
    lessons = []
    for i, entry in enumerate(rows):
        entry["week"] = i // per_week + 1
        entry["lesson"] = i % per_week + 1
        entry["remarks"] = ""
        lessons.append(entry)

    return {
        "institution": settings["institution"],
        "unit_title": unit["unit_title"],
        "unit_code": unit["unit_code"],
        "trainer_name": settings["trainer_name"],
        "level": settings["level"],
        "cycle": settings["cycle"],
        "lessons": lessons,
    }