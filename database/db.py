import sqlite3, json
from contextlib import closing
from datetime import datetime
from pathlib import Path
DB_PATH = Path(__file__).resolve().parent / "exam_agent.db"

def run(sql, values=()):
    """Run one SQL command, save it, and return (rows, new id)."""
    with closing(sqlite3.connect(DB_PATH)) as con, con:
        cursor = con.execute(sql, values)
        return cursor.fetchall(), cursor.lastrowid

def init_db():
    run("""CREATE TABLE IF NOT EXISTS exams (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        exam_json TEXT NOT NULL,
        created_at TEXT NOT NULL
    )""")

def save_exam(title, record):
    """record holds the exam, its CLOs (structure) and its marks plan (blueprint)."""
    return run("INSERT INTO exams(title, exam_json, created_at) VALUES(?,?,?)",
               (title, json.dumps(record), datetime.now().isoformat(timespec="seconds")))[1]

def update_exam(exam_id, record):
    run("UPDATE exams SET exam_json = ? WHERE id = ?", (json.dumps(record), exam_id))

def get_exam(exam_id):
    """Return (title, record), or None if there is no such exam."""
    rows, _ = run("SELECT title, exam_json FROM exams WHERE id = ?", (exam_id,))
    return (rows[0][0], json.loads(rows[0][1])) if rows else None

def list_exams():
    return run("SELECT id, title, created_at FROM exams ORDER BY id DESC LIMIT 10")[0]
