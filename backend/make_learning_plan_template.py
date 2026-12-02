"""
Builds templates/learning_plan_template.docx with Jinja2 tags for docxtpl.
"""
from docx import Document
from docx.shared import Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.section import WD_ORIENT

doc = Document()

# Landscape page: learning plans are wide tables
section = doc.sections[0]
section.orientation = WD_ORIENT.LANDSCAPE
section.page_width, section.page_height = section.page_height, section.page_width

# Base font 
style = doc.styles["Normal"]
style.font.name = "Calibri"
style.font.size = Pt(10)

# Title block 
title = doc.add_paragraph()
title.alignment = WD_ALIGN_PARAGRAPH.CENTER
run = title.add_run("{{ institution }}")
run.bold = True
run.font.size = Pt(16)
# run.underline = True
sub = doc.add_paragraph()
sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
run = sub.add_run("LEARNING PLAN")
run.bold = True
run.font.size = Pt(14)

# Details table (2 columns x 4 rows) 
details = [
    ("Unit of Competency:", "{{ unit_title }}"),
    ("Unit Code:", "{{ unit_code }}"),
    ("Trainer:", "{{ trainer_name }}"),
    ("Level / Cycle:", "{{ level }} / {{ cycle }}"),
]
t = doc.add_table(rows=0, cols=2)
t.style = "Table Grid"
for label, tag in details:
    cells = t.add_row().cells
    cells[0].text = label
    cells[0].paragraphs[0].runs[0].bold = True
    cells[1].text = tag
doc.add_paragraph()  

# Weekly schedule table
headers = ["Week", "Lesson", "Learning Outcome", "Topic / Sub-topic",
           "Learning Activities", "Resources", "Assessment", "Remarks"]
# Create table
table = doc.add_table(rows=1, cols=len(headers))
table.style = "Table Grid"
for i, h in enumerate(headers):
    table.rows[0].cells[i].text = h
    table.rows[0].cells[i].paragraphs[0].runs[0].bold = True

# Loop row:  {%tr for ... %}  starts the repeat,  {%tr endfor %}  ends it.
# Each of these tag-only rows is deleted from the final output;
# only the middle row repeats, once per item in `lessons`.
start = table.add_row().cells
start[0].text = "{%tr for l in lessons %}"

body = table.add_row().cells
body[0].text = "{{ l.week }}"
body[1].text = "{{ l.lesson }}"
body[2].text = "{{ l.learning_outcome }}"
body[3].text = "{{ l.topic }}"
body[4].text = "{{ l.activities }}"
body[5].text = "{{ l.resources }}"
body[6].text = "{{ l.assessment }}"
body[7].text = "{{ l.remarks }}"
# end repeat
end = table.add_row().cells
end[0].text = "{%tr endfor %}"
# save to file
doc.save("templates/learning_plan_template.docx")
print("Template saved: templates/learning_plan_template.docx")