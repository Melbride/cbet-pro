from pathlib import Path
from docxtpl import DocxTemplate

TEMPLATE_DIR = Path(__file__).resolve().parent.parent / "templates"

REPLACEMENTS = {
     "\u2011": "-",   
    "\u2010": "-",   
    "\u00a0": " ",   
    "\u200b": "",   
}


def clean_text(value):
    """Clean every piece of text inside strings, lists and dictionaries."""
    if isinstance(value, str):
        for bad, good in REPLACEMENTS.items():
            value = value.replace(bad, good)
        return value
    if isinstance(value, list):
        return [clean_text(item) for item in value]
    if isinstance(value, dict):
        return {key: clean_text(item) for key, item in value.items()}
    return value


def render_learning_plan(data: dict, output_path: str) -> str:
    """Fill the Learning Plan template with data and save it as a .docx."""
    template = DocxTemplate(TEMPLATE_DIR / "learning_plan_template.docx")
    template.render(clean_text(data), autoescape=True)

    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    template.save(output)
    return output_path


def _roman(n: int) -> str:
    numerals = ["i", "ii", "iii", "iv", "v", "vi"]
    return numerals[n] if n < len(numerals) else str(n + 1)


def _short_title(title: str) -> str:
    """First topic only; 'and more' if the lesson has several topics."""
    parts = [p.strip() for p in title.split(";") if p.strip()]
    if len(parts) <= 1:
        return title
    return f"{parts[0]} and more"


def render_session_plans(data: dict, output_path: str) -> str:
    """Fill the Session Plans template (one page per session) and save a .docx."""
    data = clean_text(data)
    for s in data["sessions"]:
        s["objectives_text"] = "\n".join(
            f"{_roman(i)}) {o}" for i, o in enumerate(s["objectives"])
        )
        s["title"] = _short_title(s["title"])
    template = DocxTemplate(TEMPLATE_DIR / "session_plan_template.docx")
    template.render(data, autoescape=True)

    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    template.save(output)
    return output_path

def render_record_of_work(data: dict, output_path: str) -> str:
    """Fill the Record of Work template and save it as a .docx."""
    template = DocxTemplate(TEMPLATE_DIR / "record_of_work_template.docx")
    template.render(clean_text(data), autoescape=True)

    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    template.save(output)
    return output_path

def render_training_notes(data: dict, output_path: str) -> str:
    template = DocxTemplate(TEMPLATE_DIR / "training_notes_template.docx")
    template.render(clean_text(data), autoescape=True)
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    template.save(output)
    return output_path

def render_assessment_bundle(data: dict, output_path: str) -> str:
    template = DocxTemplate(TEMPLATE_DIR / "assessment_bundle_template.docx")
    template.render(clean_text(data), autoescape=True)
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    template.save(output)
    return output_path





