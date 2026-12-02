"""Builds templates/training_notes_template.docx (one lesson per page)."""
from docx import Document
from docx.shared import Pt, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH

doc = Document()
s = doc.sections[0]
s.page_width, s.page_height = Cm(21), Cm(29.7)
s.left_margin = s.right_margin = Cm(2)
s.top_margin = s.bottom_margin = Cm(1.8)
doc.styles["Normal"].font.name = "Calibri"
doc.styles["Normal"].font.size = Pt(11)


def para(text, bold=False, size=None, center=False):
    p = doc.add_paragraph()
    if center:
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(text)
    r.bold = bold
    if size:
        r.font.size = Pt(size)
    return p


doc.add_paragraph("{%p for n in notes %}")
doc.add_paragraph("{%p if not loop.first %}")
doc.add_page_break()
doc.add_paragraph("{%p endif %}")

para("{{ institution }}", bold=True, size=14, center=True)
para("TRAINING NOTES", bold=True, size=13, center=True)
para("{{ unit_title }} ({{ unit_code }})", center=True)
para("Trainer: {{ trainer_name }}", center=True)
para("")
para("Lesson {{ n.no }}  (Week {{ n.week }}, Lesson {{ n.lesson }})", bold=True, size=13)
para("Topics: {{ n.title }}")
para("Learning outcome: {{ n.learning_outcome }}")
para("Introduction", bold=True)
para("{{ n.introduction }}")

doc.add_paragraph("{%p for sec in n.sections %}")
para("{{ sec.heading }}", bold=True)
doc.add_paragraph("{%p for pt in sec.points %}")
para("\u2022 {{ pt }}")
doc.add_paragraph("{%p endfor %}")
doc.add_paragraph("{%p endfor %}")

para("Summary", bold=True)
para("{{ n.summary }}")
para("Review questions", bold=True)
doc.add_paragraph("{%p for q in n.questions %}")
para("{{ loop.index }}. {{ q }}")
doc.add_paragraph("{%p endfor %}")

doc.add_paragraph("{%p endfor %}")

doc.save("templates/training_notes_template.docx")
print("Template saved: templates/training_notes_template.docx")