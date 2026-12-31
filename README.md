# Assessly: AI Exam Generation Agent

Assessly is a web application that helps teachers draft exam papers. The teacher uploads a course file, approves the Course Learning Outcomes (CLOs) and sets the marks. An AI agent then writes the questions, answers and marking rubrics, and checks the draft for mistakes. The teacher reviews the exam and downloads it as a Word or PDF file.

**Course:** Artificial Intelligence
**Submitted to:** Sir Abdul Rehman

## Group members and tasks

| Member | Roll number | Task | Files |
|---|---|---|---|
| Ayesha Khan | 25SP-014-AI | **Server and API routes:** runs the Flask server and connects all parts of the project | `app.py`, `requirements.txt` |
| Marium Syeda | 25SP-025-AI | **Database and API keys:** saves exams in SQLite and connects the project to the Groq AI | `database/db.py`, `ai/gemini.py`, `.env.example` |
| Syed Sumair Shah | 25SP-021-AI | **AI agent:** finds the CLOs, writes the exam, checks it and rewrites questions with mistakes | `agent/workflow.py`, `ai/prompts.py`, `document_processing/extractor.py`, `document_processing/search.py` |
| Inshrah Kamran | 25SP-012-AI | **File reading, marks and export:** reads course files, divides the marks, compares questions with old papers, and makes the Word and PDF files | `document_processing/parser.py`, `exam_generation/`, `export/` |

## Key features

- Reads course material in PDF, DOCX, PPTX and TXT format (up to 25 MB)
- Lets the teacher edit, add, remove and approve CLOs before any question is written
- Shows a live exam paper that fills in as the teacher works
- Builds an exam blueprint with marks, a CLO and a Bloom's level for every question
- Generates MCQs, short questions and long questions with answers and rubrics
- Checks every question for a missing question, answer or rubric, a wrong CLO, wrong marks, wrong MCQ options and repeated questions
- **Rewrite loop:** sends questions with mistakes back to the AI with the reasons, up to 3 times, and shows the teacher what it did
- Compares questions with old papers uploaded by the teacher
- Searches long course files for the parts that match each CLO
- Lets the teacher edit any question, option, answer, rubric or mark, then checks the exam again
- Exports a student paper without answers and a teacher copy with the answer key, in Word and PDF
- Saves every exam and opens the 10 most recent again

## How it works

1. **Upload** the course file, and old papers if you have them.
2. **Approve the CLOs** after checking and editing them.
3. **Plan the marks:** total marks and number of questions.
4. **Write and check:** the LangGraph agent writes the exam, checks it, and rewrites questions with mistakes.
5. **Review** and edit the questions, answers and rubrics.
6. **Download** the student paper and the teacher copy.

## Technologies

Python, Flask, LangGraph, Groq API (`openai/gpt-oss-120b`), SQLite, PyMuPDF, python-docx, python-pptx, ReportLab, HTML, CSS and JavaScript.

## How to run

You need Python 3.10 or newer and a Groq API key. These commands are for Windows PowerShell.

1. Open this folder in VS Code and create a virtual environment:
   ```powershell
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   ```
2. Install the libraries:
   ```powershell
   pip install -r requirements.txt
   ```
3. Create the settings file:
   ```powershell
   Copy-Item .env.example .env
   ```
   Open `.env`, paste your Groq API key, and change `FLASK_SECRET_KEY` to any long random text. Keep `.env` private.
4. Start the application:
   ```powershell
   python app.py
   ```
5. Open `http://127.0.0.1:5000` in your browser.

## Project structure

```text
app.py                  Flask server and API routes
agent/                  LangGraph workflow: generate, validate and rewrite
ai/                     Groq connection and prompts
database/               SQLite storage
document_processing/    File reading, CLO extraction and search
exam_generation/        Marks plan, clean-up of the AI answer, old-paper check
export/                 Word and PDF export
templates/, static/     Web interface
```

The file `ai/gemini.py` keeps its name from an earlier version. It connects to Groq.

## Groq limits

The free Groq plan allows about 8,000 tokens a minute for this model. The app sends short parts of the course file and waits when the limit is reached, so an exam can take a few minutes. If Groq says a request is too large, set a smaller `COURSE_CHARS` in `.env`. On a paid plan you can raise it.

## Known limitations

- This is an academic prototype. A teacher must review every exam before use. The checker cannot tell if an answer is correct.
- If the AI is unavailable, CLOs are copied from lines that mention "CLO-1" and so on. If there are none, the app shows sample CLOs with a clear warning, and the teacher must replace them.
- Repeated questions are found by comparing words, so the same question in very different words can be missed.
- Scanned PDFs cannot be read, because their pages are pictures.
- Each session uses one course file.
- There is no login. Everyone who opens the app on the same computer sees the same saved exams.
