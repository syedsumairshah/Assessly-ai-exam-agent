from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak, Table, KeepTogether
from exam_generation.clean import clean_exam, marks_text, sections

# These fonts can print maths signs, which the default PDF fonts cannot.
FONTS = Path(__file__).parent / "fonts"
pdfmetrics.registerFont(TTFont("Serif", FONTS / "DejaVuSerif.ttf"))
pdfmetrics.registerFont(TTFont("SerifBold", FONTS / "DejaVuSerif-Bold.ttf"))
pdfmetrics.registerFontFamily("Serif", normal="Serif", bold="SerifBold", italic="Serif", boldItalic="SerifBold")

BODY = ParagraphStyle("body", fontName="Serif", fontSize=10, leading=15)
RIGHT = ParagraphStyle("right", parent=BODY, fontName="SerifBold", alignment=TA_RIGHT)
CENTER = ParagraphStyle("center", parent=BODY, alignment=TA_CENTER, spaceAfter=16)
TITLE = ParagraphStyle("title", parent=BODY, fontName="SerifBold", fontSize=17, leading=23, alignment=TA_CENTER)
HEADING = ParagraphStyle("heading", parent=BODY, fontName="SerifBold", fontSize=12.5, leading=17, spaceBefore=14, spaceAfter=7, keepWithNext=1)
SMALL = ParagraphStyle("small", parent=HEADING, fontSize=10, leading=15, spaceBefore=9, spaceAfter=2)

def text(value, style=BODY):
    return Paragraph(escape(value).replace("\n", "<br/>"), style)

def build_pdf(exam, answers=True):
    """answers=False makes the student paper: no CLOs, answers or rubrics."""
    exam = clean_exam(exam)
    story = [text(exam["title"], TITLE), text(f"Total marks: {sum(q['marks'] for q in exam['questions'])}", CENTER),
             text("Name: ______________________________   Roll no: __________________"), Spacer(1, 8),
             text("Attempt all questions. Marks are shown on the right.")]
    for heading, questions in sections(exam["questions"]):
        story.append(text(heading, HEADING))
        for n, q in questions:
            row = [[text(f"{n}."), [text(q["question"])] + [text(o) for o in q["options"]], text(str(q["marks"]), RIGHT)]]
            story += [KeepTogether(Table(row, colWidths=[1 * cm, 14.4 * cm, 1.2 * cm], splitInRow=1,
                            style=[("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0)])),
                      Spacer(1, 5)]
    if answers:
        story += [PageBreak(), text("Answer key and rubrics", HEADING)]
        for n, q in enumerate(exam["questions"], 1):
            story.append(text(f"Question {n} ({q['clo']}, {q['bloom_level']}, {marks_text(q['marks'])})", SMALL))
            for label in ("Answer", "Rubric"):
                value = escape(q[label.lower()] or "Missing").replace("\n", "<br/>")
                story.append(Paragraph(f"<b>{label}:</b> {value}", BODY))
    buf = BytesIO()
    SimpleDocTemplate(buf, pagesize=A4, leftMargin=2.2 * cm, rightMargin=2.2 * cm, topMargin=2 * cm, bottomMargin=2 * cm, title=exam["title"]).build(story)
    return buf.getvalue()
