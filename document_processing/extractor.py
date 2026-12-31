import re
from ai.gemini import ask_gemini, course_chars
from ai.prompts import EXTRACTION_PROMPT
from document_processing.search import find_parts

SAMPLE_CLOS = [
    {"id":"CLO-1","description":"Explain fundamental concepts presented in the course material.","bloom_level":"Understand","plo_mapping":[]},
    {"id":"CLO-2","description":"Apply course concepts to solve relevant problems.","bloom_level":"Apply","plo_mapping":[]},
    {"id":"CLO-3","description":"Analyze a given problem using concepts from the course.","bloom_level":"Analyze","plo_mapping":[]},
]

def extract_course_structure(content):
    """Find the CLOs. "source" says where they came from: ai, text or sample."""
    reason = "The AI found no learning outcomes in this file."
    try:
        part = find_parts(content, ["course learning outcomes CLO CLOs PLO objectives Bloom level", content[:300]], course_chars())
        result = ask_gemini(EXTRACTION_PROMPT.format(content=part))
        clos = [c for c in result.get("clos") or [] if isinstance(c, dict) and c.get("description")]
        if clos:
            for i, clo in enumerate(clos, 1):
                clo["id"] = str(clo.get("id") or f"CLO-{i}")
            return {**result, "clos": clos, "source": "ai", "reason": ""}
    except Exception as error:
        reason = str(error)

    # Backup 1: use the lines that mention a CLO number.
    found = {}
    for line in content.splitlines():
        match = re.search(r"\bCLO[\s-]*(\d+)\b[\s:.|)-]*(.*)", line.strip(), re.I)
        if match and match.group(2):
            found.setdefault(f"CLO-{match.group(1)}", match.group(2))
    if found:
        clos = [{"id":k, "description":v, "bloom_level":"Not specified", "plo_mapping":[]} for k, v in found.items()]
        return {"course_title":"", "clos":clos, "plos":[], "source":"text", "reason":reason}

    # Backup 2: sample outcomes, clearly marked so the teacher replaces them.
    return {"course_title":"", "clos":[dict(c) for c in SAMPLE_CLOS], "plos":[], "source":"sample", "reason":reason}
