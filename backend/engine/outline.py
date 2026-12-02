from engine.llm_client import ask_json, LLMError

OUTLINE_PROMPT = """You read one unit of a Kenyan TVET CDACC curriculum and list its learning outcomes.

Rules:
1. Use ONLY the unit text. List EVERY learning outcome, in the order they appear.
2. For each, give the outcome wording from the unit text and the number of hours the unit
   text assigns to it (look for "Summary of Learning Outcomes" or similar).
   If no hours are given for an outcome, use null.

Reply with JSON only, in exactly this shape:
{"outcomes": [{"title": "...", "hours": 60}]}"""


def get_outcomes(unit: dict) -> list[dict]:
    """Ask the AI for the unit's learning outcomes and hours, then tidy the answer."""
    data = ask_json(OUTLINE_PROMPT, f'UNIT TEXT:\n"""\n{unit["text"]}\n"""')
    raw = data.get("outcomes")
    if not isinstance(raw, list) or not raw:
        raise LLMError("The AI did not return any learning outcomes")

    outcomes = []
    for item in raw:
        title = str(item.get("title", "")).strip() if isinstance(item, dict) else ""
        if not title:
            continue
        try:
            hours = float(item.get("hours"))
        except (TypeError, ValueError):
            hours = None
        outcomes.append({"title": title, "hours": hours})

    if not outcomes:
        raise LLMError("The AI did not return any usable learning outcomes")

    # If any outcome has no usable hours, share the lessons equally instead
    if any(o["hours"] is None or o["hours"] <= 0 for o in outcomes):
        for o in outcomes:
            o["hours"] = 1.0
    return outcomes


def allocate_lessons(outcomes: list[dict], total: int) -> list[int]:
    """Share `total` lessons between the outcomes in proportion to their hours."""
    n = len(outcomes)
    if total < n:
        raise ValueError(f"{total} lessons are too few for {n} learning outcomes")

    weights = [o["hours"] for o in outcomes]
    rest = total - n                          # every outcome gets 1; share the rest
    raw = [rest * w / sum(weights) for w in weights]
    counts = [1 + int(r) for r in raw]        # whole-number part first

    leftover = total - sum(counts)            # a few lessons are still unassigned
    by_fraction = sorted(range(n), key=lambda i: raw[i] - int(raw[i]), reverse=True)
    for i in by_fraction[:leftover]:          # give them to the biggest remainders
        counts[i] += 1
    return counts