from io import BytesIO
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm, Pt
from exam_generation.clean import clean_exam, marks_text, sections

def build_docx(exam, answers=True):
    """answers=False makes the student paper: no CLOs, answers or rubrics."""
    exam = clean_exam(exam)
    doc = Document()
    page = doc.sections[0]
    page.page_width, page.page_height = Cm(21), Cm(29.7)
    page.left_margin = page.right_margin = Cm(2.2)
    doc.styles["Normal"].font.name = "Cambria"
    doc.styles["Normal"].font.size = Pt(11.5)

    title = doc.add_heading(exam["title"], 0)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    total = doc.add_paragraph(f"Total marks: {sum(q['marks'] for q in exam['questions'])}")
    total.alignment = WD_ALIGN_PARAGRAPH.CENTER
    doc.add_paragraph("Name: ______________________________    Roll no: ____________________")
    doc.add_paragraph("Attempt all questions. Marks are shown in brackets.")

    for heading, questions in sections(exam["questions"]):
        doc.add_heading(heading, level=1)
        for n, q in questions:
            line = doc.add_paragraph()
            line.paragraph_format.left_indent = Cm(1)
            line.paragraph_format.first_line_indent = Cm(-1)
            line.paragraph_format.tab_stops.add_tab_stop(Cm(1))
            line.paragraph_format.keep_with_next = bool(q["options"])
            line.add_run(f"{n}.\t").bold = True
            line.add_run(q["question"] + "  ")
            line.add_run(f"({q['marks']})").bold = True
            if q["options"]: line.paragraph_format.space_after = Pt(3)
            for i, option in enumerate(q["options"]):
                choice = doc.add_paragraph(option)
                choice.paragraph_format.left_indent = Cm(1.6)
                choice.paragraph_format.space_after = Pt(2 if i < len(q["options"]) - 1 else 10)

    if answers:
        doc.add_page_break()
        doc.add_heading("Answer key and rubrics", level=1)
        for n, q in enumerate(exam["questions"], 1):
            doc.add_heading(f"Question {n} ({q['clo']}, {q['bloom_level']}, {marks_text(q['marks'])})", level=2)
            for label in ("Answer", "Rubric"):
                line = doc.add_paragraph()
                line.add_run(label + ": ").bold = True
                line.add_run(q[label.lower()] or "Missing")
    buf = BytesIO()
    doc.save(buf)
    return buf.getvalue()
