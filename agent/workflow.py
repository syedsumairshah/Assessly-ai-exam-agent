"""The agent: write the exam, check it, and rewrite the questions that have mistakes."""
import json, re
from typing import TypedDict
from langgraph.graph import StateGraph, END
from ai.gemini import ask_gemini, course_chars
from ai.prompts import GENERATION_PROMPT, REWRITE_PROMPT
from document_processing.search import find_parts
from exam_generation.clean import clean_exam, marks_text
from exam_generation.compare import find_repeat, old_questions

MAX_REWRITES = 3

class ExamState(TypedDict, total=False):
    course_text: str
    structure: dict
    blueprint: list
    title: str
    old_paper: str
    exam: dict        # the best draft so far
    draft: dict       # the newest draft, not checked yet
    issues: list      # mistakes in the best draft: (question number, message)
    log: list         # what the agent did, shown to the teacher
    rewrites: int
    stopped: bool     # the AI failed during a rewrite

# ---------- The checker ----------
def plain(text):
    return re.sub(r"[^a-z0-9]+", " ", re.sub(r"^\(?[a-d][.):]\s*", "", text.strip().lower())).strip()

def answer_is_an_option(q):
    answer = q["answer"].strip()
    if re.fullmatch(r"\(?[A-Da-d][.)]?", answer):
        return True
    return any(plain(o) and (plain(o) == plain(answer) or plain(answer).startswith(plain(o) + " ")) for o in q["options"]) or \
           any(answer.lower() == o.strip().lower() for o in q["options"])

def find_issues(exam, structure, blueprint, old_paper="", follow_plan=True):
    """Return (question number, message) for each mistake. Number 0 means the whole exam.
    follow_plan is off after the teacher edits, because the teacher may change marks and CLOs."""
    issues = []
    clos = {c.get("id") for c in structure.get("clos", [])}
    old = old_questions(old_paper)
    questions = exam["questions"]
    for n, q in enumerate(questions, 1):
        def add(message): issues.append((n, message))
        plan = blueprint[n - 1] if n <= len(blueprint) else None
        if not q["question"]:
            add("the question text is missing")
            continue
        if not q["answer"]: add("the answer is missing")
        if not q["rubric"]: add("the rubric is missing")
        if q["clo"] not in clos: add("the CLO is not in the approved list")
        elif follow_plan and plan and q["clo"] != plan["clo"]: add(f"it should test {plan['clo']}")
        if q["marks"] <= 0: add("the marks must be more than 0")
        elif follow_plan and plan and q["marks"] != plan["marks"]: add(f"it should have {marks_text(plan['marks'])}, not {q['marks']}")
        if q["type"] == "MCQ":
            if len(q["options"]) < 2 or (follow_plan and len(q["options"]) != 4): add("an MCQ needs 4 options")
            elif q["answer"] and not answer_is_an_option(q): add("the answer is not one of the options")
        if find_repeat(q["question"], [other["question"] for other in questions[:n - 1]]): add("it repeats another question in this exam")
        repeat = find_repeat(q["question"], old)
        if repeat: add(f'it is very close to an old paper: "{repeat[:90]}"')
    total, expected = sum(q["marks"] for q in questions), sum(r["marks"] for r in blueprint)
    if total != expected: issues.append((0, f"the marks add up to {total}, but the plan has {expected}"))
    return issues

def add_report(exam, issues):
    exam["issues"] = [f"Question {n}: {text}" if n else text.capitalize() for n, text in issues]
    exam["validation_summary"] = "; ".join(exam["issues"]) or "Passed all checks"
    return exam

def check_exam(exam, structure, blueprint, old_paper=""):
    """Used after the teacher edits a question."""
    return add_report(exam, find_issues(exam, structure, blueprint, old_paper, follow_plan=False))

# ---------- The steps of the agent ----------
def outcomes_text(state):
    return "\n".join(f"{c.get('id')}: {c.get('description')}" for c in state["structure"]["clos"])

def plan_line(row):
    return f"{row['question_no']}. {row['type']}, {marks_text(row['marks'])}, {row['clo']}, Bloom's level: {row['bloom_level']}"

def fit_to_plan(exam, blueprint):
    """One question for each line of the plan. A question the AI forgot becomes an empty one for the checker to find."""
    questions = clean_exam(exam)["questions"][:len(blueprint)]
    questions += clean_exam({"questions": [{}] * (len(blueprint) - len(questions))})["questions"]
    for q, row in zip(questions, blueprint):
        q["type"] = row["type"]
        q["bloom_level"] = q["bloom_level"] or row["bloom_level"]
    return {"questions": questions}

def generate_node(state):
    topics = [c.get("description", "") for c in state["structure"]["clos"]]
    result = ask_gemini(GENERATION_PROMPT.format(
        outcomes=outcomes_text(state), plan="\n".join(map(plan_line, state["blueprint"])),
        content=find_parts(state["course_text"], topics, course_chars())))
    if not result.get("questions"):
        raise ValueError("The AI returned no questions. Please try again.")
    return {"draft": fit_to_plan(result, state["blueprint"])}

def validate_node(state):
    issues = find_issues(state["draft"], state["structure"], state["blueprint"], state["old_paper"])
    name = "Rewrite %d" % state["rewrites"] if state["rewrites"] else "First draft"
    log = state["log"] + [{"step": name, "mistakes": len(issues)}]
    if state.get("exam") and len(issues) > len(state["issues"]):
        return {"log": log}  # the rewrite made it worse, so keep the better draft
    return {"exam": state["draft"], "issues": issues, "log": log}

def rewrite_node(state):
    """Send only the questions with mistakes back to the AI, with the reasons."""
    problems = {}
    for n, text in state["issues"]:
        if n: problems.setdefault(n, []).append(text)
    to_fix = [{"number": n, "plan": plan_line(state["blueprint"][n - 1]), "problems": texts,
               "current": state["exam"]["questions"][n - 1]} for n, texts in problems.items()]
    topics = [item["current"]["question"] or item["plan"] for item in to_fix]
    topics += [c.get("description", "") for c in state["structure"]["clos"]]
    draft = {"questions": list(state["exam"]["questions"])}
    try:
        result = ask_gemini(REWRITE_PROMPT.format(
            outcomes=outcomes_text(state), questions=json.dumps(to_fix, ensure_ascii=False),
            content=find_parts(state["course_text"], topics, course_chars() // 2)))
    except Exception as error:  # keep the draft we already have
        return {"stopped": True, "log": state["log"] + [{"step": "Stopped", "reason": str(error)}]}
    for fixed in result.get("questions") or []:
        number = clean_exam({"questions": [{"marks": fixed.get("number")}]})["questions"][0]["marks"] if isinstance(fixed, dict) else 0
        if number in problems:
            draft["questions"][number - 1] = fit_to_plan({"questions": [fixed]}, [state["blueprint"][number - 1]])["questions"][0]
    return {"draft": draft, "rewrites": state["rewrites"] + 1}

def after_check(state):
    can_fix = any(n for n, _ in state["issues"])
    return "rewrite" if can_fix and state["rewrites"] < MAX_REWRITES else END

def run_generation(course_text, structure, blueprint, title, old_paper=""):
    graph = StateGraph(ExamState)
    graph.add_node("generate", generate_node)
    graph.add_node("validate", validate_node)
    graph.add_node("rewrite", rewrite_node)
    graph.set_entry_point("generate")
    graph.add_edge("generate", "validate")
    graph.add_conditional_edges("validate", after_check, ["rewrite", END])
    graph.add_conditional_edges("rewrite", lambda s: END if s.get("stopped") else "validate", ["validate", END])
    result = graph.compile().invoke({"course_text": course_text, "structure": structure, "blueprint": blueprint,
                                     "title": title, "old_paper": old_paper, "log": [], "rewrites": 0})
    exam = {"title": title, "mode": "Groq AI", "log": result["log"], **result["exam"]}
    return add_report(exam, result["issues"])
