import re
from engine.unit_detector import build_units
from engine.pdf_slicer import slice_unit
from engine.db import save_unit

MIN_CHARS = 1000        # less text than this: probably a broken cut
MAX_CHARS = 150_000     # more text than this: the unit's end was probably missed

# Curricula have "Learning Outcome" headers; Occupational Standards have "Elements"
OUTCOMES_RE = re.compile(r"learning\s+outcomes?|elements?\s+and\s+performance",
                         re.IGNORECASE)


def check_unit(unit: dict):
    """Return the reason a unit should NOT be saved, or None if it looks fine."""
    title = unit["unit_title"].strip()
    if not title:
        return "no title found"
    if len(title) > 120:
        return "the title looks wrong (too long)"
    text = unit["text"]
    if len(text) < MIN_CHARS:
        return "too little text was found for this unit"
    if len(text) > MAX_CHARS:
        return "too much text; the unit's boundaries may be wrong"
    if not OUTCOMES_RE.search(text):
        return "no learning outcomes or elements were found in the text"
    return None


def ingest_pdf(pdf_path: str, level=None, cycle=None, source_file=None) -> dict:
    """Find every unit in a PDF, check each one, and save the good ones to the catalog."""
    found = build_units(pdf_path)
    report = {
        "added": [],
        "already_there": [],
        "skipped": [],
        "warnings": found["warnings"],
    }

    for item in found["units"]:
        entry = {"unit_code": item["unit_code"], "unit_title": item["unit_title"]}

        try:
            unit = slice_unit(pdf_path, item["unit_code"])
        except ValueError as error:                       # e.g. an invalid page range
            report["skipped"].append({**entry, "reason": str(error)})
            continue

        reason = check_unit(unit)
        if reason:
            report["skipped"].append({**entry, "reason": reason})
            continue

        row, created = save_unit(unit, level=level, cycle=cycle,
                                 source_file=source_file)
        report["added" if created else "already_there"].append(entry)

    return report