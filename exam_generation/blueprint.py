# One long question is worth about 5 MCQs, and one short question about 3.
WEIGHTS = {"MCQ": 1, "Short": 3, "Long": 5}

def make_blueprint(structure, total_marks, mcq_count, short_count, long_count):
    clos = structure.get("clos", []) or [{"id":"CLO-1","description":"General course outcome"}]
    types = ["MCQ"] * mcq_count + ["Short"] * short_count + ["Long"] * long_count
    if not types:
        raise ValueError("Add at least one question.")
    if total_marks < len(types):
        raise ValueError(f"{len(types)} questions need at least {len(types)} marks. Raise the total marks or remove some questions.")

    # Share the marks by weight, and give every question at least 1 mark.
    scale = total_marks / sum(WEIGHTS[t] for t in types)
    marks = [max(1, int(WEIGHTS[t] * scale)) for t in types]

    # Rounding can leave the total too low or too high, so fix the difference one mark at a time.
    biggest = [i for i, t in enumerate(types) if t == types[-1]]
    turn = 0
    while sum(marks) < total_marks:
        marks[biggest[turn % len(biggest)]] += 1
        turn += 1
    while sum(marks) > total_marks:
        marks[marks.index(max(marks))] -= 1

    rows = []
    for i, qtype in enumerate(types):
        clo = clos[i % len(clos)]  # give the CLOs to questions in turn
        rows.append({"question_no":i+1, "type":qtype, "marks":marks[i], "clo":clo.get("id","CLO-1"), "bloom_level":clo.get("bloom_level","Understand")})
    return rows
