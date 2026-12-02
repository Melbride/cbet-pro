import re
import pymupdf

from engine.unit_detector import build_units, clean_lines

# A page that holds only "MODULE I", "MODULE II", ... is a divider with no content
MODULE_DIVIDER_RE = re.compile(r"^MODULE\s+[IVXLC\d]+$", re.IGNORECASE)


def slice_pages(pdf_path: str, start_page: int, end_page: int) -> str:
    """Return the cleaned text of a page range (page numbers start at 1)."""
    doc = pymupdf.open(pdf_path)

    if start_page < 1 or end_page > len(doc) or start_page > end_page:
        doc.close()
        raise ValueError(
            f"Invalid page range {start_page}-{end_page} for a {len(doc)}-page PDF"
        )

    chunks = []
    for page_number in range(start_page, end_page + 1):
        lines = clean_lines(doc[page_number - 1].get_text())   # doc counts from 0
        if not lines:
            continue                                            # blank page
        if len(lines) == 1 and MODULE_DIVIDER_RE.match(lines[0]):
            continue                                            # "MODULE II" divider
        chunks.append("\n".join(lines))

    doc.close()
    return "\n\n".join(chunks)


def slice_unit(pdf_path: str, unit_code: str) -> dict:
    """Find one unit by its code and return its details plus its cleaned text."""
    result = build_units(pdf_path)
    unit = next((u for u in result["units"] if u["unit_code"] == unit_code), None)

    if unit is None:
        available = [u["unit_code"] for u in result["units"]]
        raise ValueError(f"Unit {unit_code} not found. Units found: {available}")

    text = slice_pages(pdf_path, unit["start_page"], unit["end_page"])
    return {**unit, "text": text}


if __name__ == "__main__":
    # Self-check:  python -m engine.pdf_slicer samples\Curriculum.pdf HOS/CU/ACO/CR/02/4/MA
    import sys
    unit = slice_unit(sys.argv[1], sys.argv[2])
    text = unit["text"]
    print(unit["unit_code"], "|", unit["unit_title"],
          "| pages", unit["start_page"], "to", unit["end_page"])
    print("Characters:", len(text))
    print("Page header left in the text:", "©2025" in text)
    print("\n--- FIRST 300 CHARACTERS ---")
    print(text[:300])
    print("\n--- LAST 300 CHARACTERS ---")
    print(text[-300:])