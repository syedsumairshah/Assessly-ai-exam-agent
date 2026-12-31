from io import BytesIO
import fitz
from docx import Document
from docx.table import Table
from pptx import Presentation

def row_text(row):
    """Join the cells of one table row. A merged cell repeats, so skip repeats."""
    cells = []
    for cell in row.cells:
        text = " ".join(cell.text.split())
        if text and (not cells or cells[-1] != text):
            cells.append(text)
    return " | ".join(cells)

def extract_text(filename, data):
    ext = filename.lower().rsplit(".", 1)[-1]
    if ext == "pdf":
        doc = fitz.open(stream=data, filetype="pdf")
        return "\n".join(page.get_text() for page in doc)
    if ext == "docx":
        doc = Document(BytesIO(data))
        lines = []
        for block in doc.iter_inner_content():  # paragraphs and tables, in order
            if isinstance(block, Table):
                lines += [row_text(row) for row in block.rows]
            else:
                lines.append(block.text)
        return "\n".join(lines)
    if ext == "pptx":
        prs = Presentation(BytesIO(data))
        lines = []
        for slide in prs.slides:
            for shape in slide.shapes:
                if shape.has_text_frame:
                    lines.append(shape.text_frame.text)
                elif shape.has_table:
                    lines += [row_text(row) for row in shape.table.rows]
        return "\n".join(lines)
    if ext == "txt":
        return data.decode("utf-8", errors="ignore")
    raise ValueError("Unsupported file type")
