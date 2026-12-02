"""
Builds templates/session_plan_template.docx with Jinja2 tags for docxtpl.
One page per session (Kisumu-style header + Nachu-style lesson body).
"""
from docx import Document
from docx.shared import Pt, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH

doc = Document()

# A4 portrait with slightly smaller margins
section = doc.sections[0]
section.page_width, section.page_height = Cm(21), Cm(29.7)
section.left_margin = section.right_margin = Cm(1.8)
section.top_margin = section.bottom_margin = Cm(1.5)

style = doc.styles["Normal"]
style.font.name = "Calibri"
style.font.size = Pt(9.5)


def label_value_table(rows):
    """A 2-column table: bold label on the left, value on the right."""
    t = doc.add_table(rows=0, cols=2)
    t.style = "Table Grid"
    for label, value in rows:
        cells = t.add_row().cells
        cells[0].text = label
        cells[0].paragraphs[0].runs[0].bold = True
        cells[1].text = value
    t.autofit = False
    t.columns[0].width = Cm(4.5)
    t.columns[1].width = Cm(12.9)
    for row in t.rows:
        row.cells[0].width = Cm(4.5)
        row.cells[1].width = Cm(12.9)
    return t


# ---- start of the per-session loop (one page per session) ----
doc.add_paragraph("{%p for s in sessions %}")

doc.add_paragraph("{%p if not loop.first %}")
doc.add_page_break()
doc.add_paragraph("{%p endif %}")

title = doc.add_paragraph()
title.alignment = WD_ALIGN_PARAGRAPH.CENTER
run = title.add_run("{{ institution }}")
run.bold = True
run.font.size = Pt(15)

sub = doc.add_paragraph()
sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
run = sub.add_run("SESSION PLAN {{ s.session_no }}")
run.bold = True
run.font.size = Pt(13)

# ---- header block (Kisumu fields) + bridge in / pre-assessment (Nachu) ----
label_value_table([
    ("Trainer name:", "{{ trainer_name }}"),
    ("Unit code:", "{{ unit_code }}"),
    ("Unit of competence:", "{{ unit_title }}"),
    ("Level / Cycle:", "{{ level }} / {{ cycle }}"),
    ("Class:", ""),
    ("Date:", ""),
    ("Time:", ""),
    ("Session title:", "{{ s.title }} ({{ s.duration }} min)"),
    ("LLN or other requirements of trainees:", "No special needs identified."),
    ("Learning outcome:",
     "{{ s.learning_outcome }}\nBy the end of the session, the trainee should be able to:\n{{ s.objectives_text }}"),
    ("Resources (references and learning aids):", "{{ s.resources }}"),
    ("Bridge in ({{ s.bridge_in.minutes }} min):", "{{ s.bridge_in.text }}"),
    ("Pre-assessment ({{ s.pre_assessment.minutes }} min):", "{{ s.pre_assessment.text }}"),
])

p = doc.add_paragraph()
r = p.add_run("Participatory learning")
r.bold = True

# ---- participatory learning table (Nachu columns) ----
headers = ["Time", "Trainer Activities", "Trainee Activities", "Learning Aids / Materials"]
table = doc.add_table(rows=1, cols=4)
table.style = "Table Grid"
for i, h in enumerate(headers):
    table.rows[0].cells[i].text = h
    table.rows[0].cells[i].paragraphs[0].runs[0].bold = True

start = table.add_row().cells
start[0].text = "{%tr for st in s.steps %}"
body = table.add_row().cells
body[0].text = "{{ st.minutes }} min"
body[1].text = "{{ st.trainer }}"
body[2].text = "{{ st.trainee }}"
body[3].text = "{{ st.aids }}"
end = table.add_row().cells
end[0].text = "{%tr endfor %}"

table.autofit = False
for row in table.rows:
    for cell, w in zip(row.cells, (1.8, 6, 5.2, 4.4)):
        cell.width = Cm(w)

doc.add_paragraph()

# ---- closing rows ----
label_value_table([
    ("Post-assessment ({{ s.post_assessment.minutes }} min):", "{{ s.post_assessment.text }}"),
    ("Summary / closure ({{ s.summary.minutes }} min):", "{{ s.summary.text }}"),
])

# ---- end of the per-session loop ----
doc.add_paragraph("{%p endfor %}")

doc.save("templates/session_plan_template.docx")
print("Template saved: templates/session_plan_template.docx")