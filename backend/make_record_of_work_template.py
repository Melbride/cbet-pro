"""Builds templates/record_of_work_template.docx (KSTVET/TP/RWC/FO1 layout)."""
from docx import Document
from docx.shared import Pt, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH

doc = Document()

section = doc.sections[0]
section.page_width, section.page_height = Cm(21), Cm(29.7)
section.left_margin = section.right_margin = Cm(1.8)
section.top_margin = section.bottom_margin = Cm(1.5)

style = doc.styles["Normal"]
style.font.name = "Calibri"
style.font.size = Pt(10.5)

ref = doc.add_paragraph("REF: KSTVET/TP/RWC/FO1")
ref.runs[0].bold = True

inst = doc.add_paragraph()
inst.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = inst.add_run("{{ institution }}")
r.bold = True
r.font.size = Pt(14)

title = doc.add_paragraph()
title.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = title.add_run("RECORD OF WORK COVERED")
r.bold = True
r.font.size = Pt(13)

for line in ("NAME OF TEACHER/TRAINER: {{ trainer_name }}",
             "ADM NO: ____________________",
             "SUBJECT NAME: {{ unit_title }} ({{ unit_code }})"):
    doc.add_paragraph(line)

table = doc.add_table(rows=1, cols=4)
table.style = "Table Grid"
for i, h in enumerate(["DATE", "TOPIC/UNIT", "SUB-TOPIC/ELEMENT", "REMARKS"]):
    table.rows[0].cells[i].text = h
    table.rows[0].cells[i].paragraphs[0].runs[0].bold = True

start = table.add_row().cells
start[0].text = "{%tr for r in rows %}"
body = table.add_row().cells
body[0].text = ""
body[1].text = "{{ r.outcome }}"
body[2].text = "{{ r.topic }}"
body[3].text = ""
end = table.add_row().cells
end[0].text = "{%tr endfor %}"

table.autofit = False
for col, w in zip(table.columns, (2.5, 4.5, 7.0, 3.4)):
    col.width = Cm(w)
for row in table.rows:
    for cell, w in zip(row.cells, (2.5, 4.5, 7.0, 3.4)):
        cell.width = Cm(w)

doc.save("templates/record_of_work_template.docx")
print("Template saved: templates/record_of_work_template.docx")