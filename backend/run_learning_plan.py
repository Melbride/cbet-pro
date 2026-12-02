import argparse
from pathlib import Path

from engine.pdf_slicer import slice_unit
from engine.learning_plan import generate_learning_plan
from engine.doc_renderer import render_learning_plan
from engine.llm_client import LLMError

parser = argparse.ArgumentParser(description="Generate a Learning Plan (.docx) for one unit.")
parser.add_argument("pdf", help="path to the curriculum PDF")
parser.add_argument("unit_code", help="e.g. HOS/CU/ACO/CR/02/4/MA")
parser.add_argument("--institution", default="Test Technical Institute")
parser.add_argument("--trainer", default="J. Mwangi")
parser.add_argument("--level", default="Level 4")
parser.add_argument("--cycle", default="Cycle 3")
parser.add_argument("--weeks", type=int, default=4)
parser.add_argument("--lessons-per-week", type=int, default=2)
args = parser.parse_args()

settings = {
    "institution": args.institution,
    "trainer_name": args.trainer,
    "level": args.level,
    "cycle": args.cycle,
    "weeks": args.weeks,
    "lessons_per_week": args.lessons_per_week,
}

try:
    print("1/3 Cutting the unit out of the PDF...")
    unit = slice_unit(args.pdf, args.unit_code)
    print(f"    Found: {unit['unit_title']} (pages {unit['start_page']}-{unit['end_page']})")

    print("2/3 Asking the AI to write the plan (this can take up to a minute)...")
    plan = generate_learning_plan(unit, settings)

    print("3/3 Filling the Word template...")
    safe_name = args.unit_code.replace("/", "-")
    path = render_learning_plan(plan, f"output/Learning_Plan_{safe_name}.docx")
    print("Done! Saved:", path)

except ValueError as error:      # wrong unit code or bad page range
    print("Problem with the PDF or unit code:", error)
except LLMError as error:        # the AI could not give a valid plan
    print("The AI step failed:", error)