"""Finds the parts of a long course file that match the topics we need (BM25 keyword search)."""
import math, re
from collections import Counter

COMMON = set("a an and are as at be by can for from has have how if in into is it its of on or that the their these this to use using was were what when where which while who why will with you your".split())

def words(text):
    return [w for w in re.findall(r"[a-z0-9*+#]+", text.lower()) if w not in COMMON]

def split_text(text, size=900):
    """Cut the text into parts of about `size` characters, at line breaks where possible."""
    parts, current = [], ""
    for line in text.splitlines():
        line = line.strip()
        while line:
            piece, line = line[:size], line[size:]
            if current and len(current) + len(piece) > size:
                parts.append(current)
                current = ""
            current = f"{current}\n{piece}".strip()
    return parts + [current] if current else parts

def rank(parts, query):
    """Part numbers, best match first. A rare word counts more than a common one."""
    counts = [Counter(words(p)) for p in parts]
    average = sum(sum(c.values()) for c in counts) / len(parts) or 1
    query_words = set(words(query))
    found_in = {w: sum(w in c for c in counts) for w in query_words}
    def score(c):
        length = sum(c.values())
        return sum(math.log(1 + (len(parts) - found_in[w] + .5) / (found_in[w] + .5))
                   * c[w] * 2.5 / (c[w] + 1.5 * (.25 + .75 * length / average)) for w in query_words if c[w])
    scores = [score(c) for c in counts]
    return sorted(range(len(parts)), key=lambda i: (-scores[i], i))

def find_parts(text, topics, limit):
    """Return at most `limit` characters: the best parts for each topic in turn, in their original order."""
    if len(text) <= limit:
        return text
    parts = split_text(text)
    rankings = [rank(parts, topic) for topic in topics if words(topic)] or [range(len(parts))]
    chosen, used = set(), 0
    for place in range(len(parts)):
        for ranking in rankings:
            part = ranking[place]
            if part not in chosen and used + len(parts[part]) + 2 <= limit:
                chosen.add(part)
                used += len(parts[part]) + 2
    return "\n\n".join(parts[i] for i in sorted(chosen))
