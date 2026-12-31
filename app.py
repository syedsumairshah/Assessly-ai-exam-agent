import os, uuid
from io import BytesIO
from flask import Flask, render_template, request, jsonify, session, send_file
from dotenv import load_dotenv
from document_processing.parser import extract_text
from document_processing.extractor import extract_course_structure
from exam_generation.blueprint import make_blueprint
from exam_generation.clean import clean_exam
from agent.workflow import run_generation, check_exam
from database.db import init_db, save_exam, update_exam, get_exam, list_exams
from export.word_export import build_docx
from export.pdf_export import build_pdf

load_dotenv()
app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY") or "change-this-local-development-key"
app.config["MAX_CONTENT_LENGTH"] = 25 * 1024 * 1024
ALLOWED = {"pdf", "docx", "pptx", "txt"}
WORKSPACES = {}  # the work of each user, kept in memory while the server runs
init_db()

def workspace():
    sid = session.get("sid")
    if not sid:
        sid = str(uuid.uuid4())
        session["sid"] = sid
    return WORKSPACES.setdefault(sid, {"course_text": "", "filename": "", "structure": None, "approved": False, "title": "",
                                       "blueprint": [], "exam": None, "exam_id": None, "old_papers": {}})

def old_text(w):
    return "\n".join(w["old_papers"].values())

def record(w):
    return {"exam": w["exam"], "structure": w["structure"], "blueprint": w["blueprint"]}

def read_upload():
    """Return (file name, text) of the uploaded file, or raise ValueError with a clear message."""
    file = request.files.get("file")
    if not file or not file.filename: raise ValueError("Choose a file first.")
    ext = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
    if ext not in ALLOWED: raise ValueError("This file type is not supported. Use PDF, DOCX, PPTX or TXT.")
    try:
        content = extract_text(file.filename, file.read()).strip()
    except Exception as error:
        raise ValueError(f"Could not read this file: {error}")
    if len(content) < 40: raise ValueError("Very little text was found. If this is a scanned file, run OCR on it first.")
    return file.filename, content

@app.get("/")
def index():
    return render_template("index.html")

@app.get("/api/status")
def status():
    w = workspace()
    return jsonify(filename=w["filename"], characters=len(w["course_text"]), structure=w["structure"], approved=w["approved"],
                   title=w["title"], blueprint=w["blueprint"], exam=w["exam"], old_papers=list(w["old_papers"]),
                   history=list_exams(), ai_ready=bool(os.getenv("GROQ_API_KEY")))

# ---------- Step 1: files ----------
@app.post("/api/upload")
def upload():
    try: name, content = read_upload()
    except ValueError as error: return jsonify(error=str(error)), 400
    workspace().update(course_text=content, filename=name, structure=None, approved=False, blueprint=[], exam=None, exam_id=None)
    return jsonify(filename=name, characters=len(content))

@app.post("/api/old-paper")
def add_old_paper():
    try: name, content = read_upload()
    except ValueError as error: return jsonify(error=str(error)), 400
    w = workspace()
    w["old_papers"][name] = content
    return jsonify(old_papers=list(w["old_papers"]))

@app.post("/api/old-paper/remove")
def remove_old_paper():
    w = workspace()
    w["old_papers"].pop((request.get_json(silent=True) or {}).get("name"), None)
    return jsonify(old_papers=list(w["old_papers"]))

# ---------- Step 2: learning outcomes ----------
@app.post("/api/extract")
def extract():
    w = workspace()
    if not w["course_text"]: return jsonify(error="Upload the course file first."), 400
    w.update(structure=extract_course_structure(w["course_text"]), approved=False, blueprint=[], exam=None, exam_id=None)
    return jsonify(structure=w["structure"])

@app.post("/api/structure")
def save_structure():
    structure = (request.get_json(silent=True) or {}).get("structure")
    if not isinstance(structure, dict) or not structure.get("clos"): return jsonify(error="Add at least one CLO before saving."), 400
    workspace().update(structure=structure, approved=True, blueprint=[], exam=None, exam_id=None)
    return jsonify(message="Outcomes approved.")

# ---------- Step 3: marks plan ----------
@app.post("/api/blueprint")
def blueprint():
    w = workspace()
    data = request.get_json(silent=True) or {}
    if not w["approved"]: return jsonify(error="Approve the outcomes first."), 400
    try:
        total, mcq, short, long = (int(data.get(key) or 0) for key in ("total_marks", "mcq_count", "short_count", "long_count"))
        if min(total, mcq, short, long) < 0: raise ValueError("Numbers cannot be below zero.")
        rows = make_blueprint(w["structure"], total, mcq, short, long)
    except ValueError as error: return jsonify(error=str(error)), 400
    w.update(blueprint=rows, exam=None, exam_id=None, title=str(data.get("title") or "").strip())
    return jsonify(blueprint=rows, total=total)

# ---------- Step 4: questions ----------
@app.post("/api/generate")
def generate():
    w = workspace()
    if not w["course_text"]: return jsonify(error="Upload the course file first. The questions are written from it."), 400
    if not w["approved"] or not w["blueprint"]: return jsonify(error="Approve the outcomes and plan the marks first."), 400
    title = str((request.get_json(silent=True) or {}).get("title") or "").strip() or "Generated Examination"
    try: exam = run_generation(w["course_text"], w["structure"], w["blueprint"], title, old_text(w))
    except Exception as error: return jsonify(error=f"The questions could not be written. {error}"), 502
    w.update(exam=exam, title=title)
    w["exam_id"] = save_exam(title, record(w))
    return jsonify(exam=exam)

@app.post("/api/exam")
def save_edits():
    w = workspace()
    exam = (request.get_json(silent=True) or {}).get("exam")
    if not w["exam"] or not isinstance(exam, dict) or not exam.get("questions"): return jsonify(error="There is no exam to save."), 400
    w["exam"] = check_exam(clean_exam(exam), w["structure"], w["blueprint"], old_text(w))
    update_exam(w["exam_id"], record(w))
    return jsonify(exam=w["exam"])

# ---------- Step 5: history and download ----------
@app.post("/api/open/<int:exam_id>")
def open_exam(exam_id):
    found = get_exam(exam_id)
    if not found: return jsonify(error="This exam was not found."), 404
    title, saved = found
    if "exam" not in saved:  # exams saved by an older version have no CLOs or plan with them
        exam = clean_exam(saved)
        rows = [{"question_no": n, **{k: q[k] for k in ("type", "marks", "clo", "bloom_level")}} for n, q in enumerate(exam["questions"], 1)]
        clos = [{"id": c, "description": "", "bloom_level": "Not specified"} for c in dict.fromkeys(q["clo"] for q in exam["questions"])]
        saved = {"structure": {"clos": clos}, "blueprint": rows, "exam": check_exam(exam, {"clos": clos}, rows)}
    workspace().update(course_text="", filename="", approved=True, title=title, exam_id=exam_id, **saved)
    return jsonify(message="Exam opened.")

@app.get("/download/<copy>/<kind>")
def download(copy, kind):
    exam = workspace()["exam"]
    makers = {"docx": (build_docx, "application/vnd.openxmlformats-officedocument.wordprocessingml.document"), "pdf": (build_pdf, "application/pdf")}
    if copy not in ("student", "teacher") or kind not in makers: return jsonify(error="Unknown file."), 404
    if not exam: return jsonify(error="Make an exam first."), 400
    build, mimetype = makers[kind]
    return send_file(BytesIO(build(exam, answers=copy == "teacher")), mimetype=mimetype, as_attachment=True, download_name=f"exam-{copy}-copy.{kind}")

if __name__ == "__main__":
    app.run(debug=True)
