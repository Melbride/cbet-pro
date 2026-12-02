"""Builds templates/assessment_bundle_template.docx."""
from docx import Document
from docx.shared import Pt, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH

doc = Document()
s = doc.sections[0]
s.page_width, s.page_height = Cm(21), Cm(29.7)
s.left_margin = s.right_margin = Cm(1.8)
s.top_margin = s.bottom_margin = Cm(1.5)
doc.styles["Normal"].font.name = "Calibri"
doc.styles["Normal"].font.size = Pt(10.5)


def para(text, bold=False, size=None, center=False):
    p = doc.add_paragraph()
    if center:
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(text)
    r.bold = bold
    if size:
        r.font.size = Pt(size)
    return p


def loop_table(headers, widths, row_cells, loop_tag):
    """Table with a header row and one repeating row."""
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = "Table Grid"
    for i, h in enumerate(headers):
        t.rows[0].cells[i].text = h
        t.rows[0].cells[i].paragraphs[0].runs[0].bold = True
    t.add_row().cells[0].text = "{%tr for " + loop_tag + " %}"
    body = t.add_row().cells
    for i, text in enumerate(row_cells):
        body[i].text = text
    t.add_row().cells[0].text = "{%tr endfor %}"
    t.autofit = False
    for col, w in zip(t.columns, widths):
        col.width = Cm(w)
    for row in t.rows:
        for cell, w in zip(row.cells, widths):
            cell.width = Cm(w)
    return t


# ---------------- Cover + Part A: written test ----------------
para("{{ institution }}", bold=True, size=15, center=True)
para("ASSESSMENT BUNDLE", bold=True, size=14, center=True)
para("{{ unit_title }} ({{ unit_code }})", center=True)
para("Level / Cycle: {{ level }} / {{ cycle }}  |  Trainer: {{ trainer_name }}", center=True)
para("")
para("PART A: WRITTEN ASSESSMENT", bold=True, size=12)

t = doc.add_table(rows=0, cols=4)
t.style = "Table Grid"
for a, b in (("Trainee name:", "Registration no:"), ("Date:", "Time allowed:")):
    cells = t.add_row().cells
    cells[0].text, cells[2].text = a, b
    cells[0].paragraphs[0].runs[0].bold = True
    cells[2].paragraphs[0].runs[0].bold = True
para("")
para("Answer ALL questions.  Total marks: {{ total_marks }}", bold=True)
loop_table(["No.", "Question", "Marks"], (1.5, 14, 1.9),
           ["{{ q.no }}", "{{ q.question }}", "{{ q.marks }}"], "q in written")

# ---------------- Part B: marking scheme ----------------
doc.add_page_break()
para("PART B: MARKING SCHEME", bold=True, size=12)
loop_table(["No.", "Expected answer", "Marks"], (1.5, 14, 1.9),
           ["{{ q.no }}", "{{ q.answer }}", "{{ q.marks }}"], "q in written")

# ---------------- Part C: practical assessment ----------------
doc.add_page_break()
para("PART C: PRACTICAL ASSESSMENT (OBSERVATION CHECKLIST)", bold=True, size=12)
doc.add_paragraph("{%p for pr in practicals %}")
para("Practical task {{ pr.no }}: {{ pr.outcome }}", bold=True)
para("Task: {{ pr.task }}")
pt = doc.add_table(rows=1, cols=4)
pt.style = "Table Grid"
for i, h in enumerate(["Performance criteria", "Competent", "Not yet competent", "Comments"]):
    pt.rows[0].cells[i].text = h
    pt.rows[0].cells[i].paragraphs[0].runs[0].bold = True
pt.add_row().cells[0].text = "{%tr for c in pr.criteria %}"
b = pt.add_row().cells
b[0].text = "{{ c }}"
pt.add_row().cells[0].text = "{%tr endfor %}"
pt.autofit = False
for col, w in zip(pt.columns, (8, 2.4, 3, 4)):
    col.width = Cm(w)
for row in pt.rows:
    for cell, w in zip(row.cells, (8, 2.4, 3, 4)):
        cell.width = Cm(w)
para("")
para("Assessor's decision:   [   ] Competent     [   ] Not yet competent")
para("Assessor's name and signature: ____________________________   Date: ______________")
para("")
doc.add_paragraph("{%p endfor %}")

# ---------------- Part D: oral questions ----------------
doc.add_page_break()
para("PART D: ORAL QUESTIONS", bold=True, size=12)
loop_table(["No.", "Question", "Expected answer"], (1.5, 7.5, 8.4),
           ["{{ o.no }}", "{{ o.question }}", "{{ o.answer }}"], "o in orals")

doc.save("templates/assessment_bundle_template.docx")
print("Template saved: templates/assessment_bundle_template.docx")
