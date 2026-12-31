"""Finds questions that repeat an old paper or another question in the same exam."""
import re
from document_processing.search import words

SAME = 0.75      # share of important words that must match
MIN_WORDS = 4    # shorter questions are too short to compare fairly

def similar(a, b):
    a, b = set(words(a)), set(words(b))
    if min(len(a), len(b)) < MIN_WORDS:
        return False
    return len(a & b) / len(a | b) >= SAME

def old_questions(text):
    """Split an old paper into sentences, and also keep each numbered question whole."""
    questions = re.split(r"\n\s*(?:Q(?:uestion)?\s*)?\d+\s*[.):]\s*", "\n" + text)
    sentences = re.split(r"(?<=[.?!])\s+|\n", text)
    return [" ".join(t.split()) for t in questions + sentences if len(words(t)) >= MIN_WORDS]

def find_repeat(question, others):
    return next((other for other in others if similar(question, other)), None)
