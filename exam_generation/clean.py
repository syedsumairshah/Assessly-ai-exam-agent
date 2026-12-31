"""Makes the AI's exam safe to use: text stays text and marks stay whole numbers."""
import re

def as_text(value):
    if value is None: return ""
    if isinstance(value, dict): return "; ".join(f"{k}: {as_text(v)}" for k, v in value.items())
    if isinstance(value, (list, tuple)): return "\n".join(as_text(v) for v in value)
    return str(value).strip()

def as_marks(value):
    """Turn 5, "5" or "5 marks" into 5."""
    match = re.search(r"-?\d+", str(value))
    return int(match.group()) if match else 0

def as_options(value):
    if not value: return []
    if isinstance(value, dict): return [f"{k}. {as_text(v)}" for k, v in value.items()]
    if isinstance(value, str): return [line.strip() for line in value.splitlines() if line.strip()]
    return [as_text(v) for v in value]

def clean_exam(exam):
    questions = [q for q in exam.get("questions") or [] if isinstance(q, dict)]
    return {**exam, "title": as_text(exam.get("title")) or "Generated Examination", "questions": [{
        "type": as_text(q.get("type")) or "Question",
        "question": as_text(q.get("question")),
        "options": as_options(q.get("options")),
        "answer": as_text(q.get("answer")),
        "marks": as_marks(q.get("marks")),
        "clo": as_text(q.get("clo")),
        "bloom_level": as_text(q.get("bloom_level")),
        "rubric": as_text(q.get("rubric")),
    } for q in questions]}

def sections(questions):
    """Group the questions under headings and keep their numbers: [(heading, [(number, question), ...]), ...]"""
    headings = {"MCQ": "Multiple choice questions", "Short": "Short questions", "Long": "Long questions"}
    groups = {}
    for n, q in enumerate(questions, 1):
        groups.setdefault(headings.get(q["type"], "Questions"), []).append((n, q))
    return list(groups.items())

def marks_text(marks):
    return "1 mark" if marks == 1 else f"{marks} marks"
