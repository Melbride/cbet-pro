import re
import pymupdf

# One flexible pattern for CDACC unit codes, e.g.
#   HOS/CU/ACO/CR/01/4/MA    ENG/OS/WEF/BC/01/4/A    IT/CU/ICT/BC/01/5 A
# Parts: sector / OS-or-CU / area / BC-CC-CR / number / level / version
# \s* lets stray spaces or line breaks appear around the slashes.
CODE_RE = re.compile(
    r"\b([A-Z]{2,4})\s*/\s*(OS|CU)\s*/\s*([A-Z]{2,5})\s*/\s*(BC|CC|CR)"
    r"\s*/\s*(\d{1,2})\s*/\s*(\d)\s*[/ ]\s*([A-Z]{1,2})\b"
)

# A running page header: starts with the copyright sign and mentions TVET CDACC
# e.g. "©2025, TVET CDACC 5", "©TVETCDACC 2019 4", "© TVET CDACC 2018 VII"
HEADER_LINE_RE = re.compile(r"^©.*TVET\s*CDACC.*$", re.IGNORECASE)

# The label just below a unit title: "UNIT CODE", "UNITCODE", "ISCED UNITCODE" ...
UNIT_CODE_LABEL_RE = re.compile(r"UNIT\s*CODE", re.IGNORECASE)


def normalize_code(match) -> str:
    """Rewrite a matched code in one standard form, e.g. 'HOS/CU/ACO/CR/01/4/MA'."""
    sector, doctype, area, ctype, number, level, version = match.groups()
    return f"{sector}/{doctype}/{area}/{ctype}/{int(number):02d}/{level}/{version}"


def has_text_layer(doc) -> bool:
    """False if more than half the pages have no selectable text (a scan)."""
    empty = sum(1 for page in doc if not page.get_text().strip())
    return empty <= len(doc) * 0.5


def clean_lines(page_text: str) -> list[str]:
    """Non-empty lines of a page, with the running header removed."""
    lines = [ln.strip() for ln in page_text.splitlines() if ln.strip()]
    return [ln for ln in lines if not HEADER_LINE_RE.match(ln)]


def find_title(page_text: str) -> str:
    """The unit title is the line just above the first 'UNIT CODE' label."""
    lines = clean_lines(page_text)
    for i, line in enumerate(lines):
        if UNIT_CODE_LABEL_RE.search(line):
            return lines[i - 1] if i > 0 else ""
    return ""


def find_code_mentions(pdf_path: str) -> dict:
    """Report, for each page, which unit codes appear on it."""
    doc = pymupdf.open(pdf_path)
    result = {"pages": len(doc), "has_text": has_text_layer(doc), "mentions": []}

    for page_index, page in enumerate(doc):
        codes = [normalize_code(m) for m in CODE_RE.finditer(page.get_text())]
        if codes:
            result["mentions"].append({"page": page_index + 1, "codes": codes})

    doc.close()
    return result


def classify_pages(pdf_path: str) -> dict:
    """Split code pages into overview/list pages and unit-start pages."""
    info = find_code_mentions(pdf_path)

    overview_pages = []   # pages that list several units
    listed_codes = []     # every code those pages say exists
    starts = {}           # code -> first page where it appears alone

    for item in info["mentions"]:
        distinct = list(dict.fromkeys(item["codes"]))

        if len(distinct) >= 2:
            overview_pages.append(item["page"])
            for code in distinct:
                if code not in listed_codes:
                    listed_codes.append(code)
        else:
            code = distinct[0]
            if code not in starts:
                starts[code] = item["page"]

    missing = [c for c in listed_codes if c not in starts]

    return {
        "pages": info["pages"],
        "has_text": info["has_text"],
        "overview_pages": overview_pages,
        "starts": starts,
        "missing": missing,
    }


def build_units(pdf_path: str) -> dict:
    """Turn detected starts into unit records (code, title, page range) + warnings."""
    found = classify_pages(pdf_path)
    doc = pymupdf.open(pdf_path)

    # Order the units by where they start in the PDF
    ordered = sorted(found["starts"].items(), key=lambda item: item[1])

    units = []
    for i, (code, start) in enumerate(ordered):
        # A unit ends on the page before the next one starts;
        # the last unit runs to the end of the PDF.
        end = ordered[i + 1][1] - 1 if i + 1 < len(ordered) else found["pages"]
        title = find_title(doc[start - 1].get_text())   # doc pages count from 0
        units.append({
            "unit_code": code,
            "unit_title": title,
            "start_page": start,
            "end_page": end,
        })
    doc.close()

    # Report every problem instead of hiding it
    warnings = []
    if not found["has_text"]:
        warnings.append("This PDF looks scanned (no text layer). OCR is needed.")
    for u in units:
        if not u["unit_title"]:
            warnings.append(f"No title found for {u['unit_code']}")
        if u["end_page"] < u["start_page"]:
            warnings.append(f"Odd page range for {u['unit_code']}")
    for code in found["missing"]:
        warnings.append(f"{code} is listed in the overview but has no pages of its own")

    return {"units": units, "warnings": warnings}


if __name__ == "__main__":
    import sys
    result = build_units(sys.argv[1])
    print("Units found:")
    for u in result["units"]:
        print("  ", u["unit_code"], "|", u["unit_title"],
              "| pages", u["start_page"], "to", u["end_page"])
    print("Warnings:")
    for w in result["warnings"]:
        print("  -", w)