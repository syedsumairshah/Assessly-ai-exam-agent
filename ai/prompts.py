EXTRACTION_PROMPT = """Read this course information. Extract the course title, CLOs, PLO mappings if stated, and Bloom's level if stated. Do not invent missing mappings. Return JSON:
{{"course_title":"", "clos":[{{"id":"CLO-1","description":"","bloom_level":"Not specified","plo_mapping":[]}}], "plos":[]}}
COURSE MATERIAL:
{content}
"""

QUESTION_RULES = """Each question must have type, question, options, answer, marks, clo, bloom_level, rubric.
An MCQ has exactly 4 options, and its answer is one of them word for word. Other questions have an empty options array.
Write answer and rubric as plain text and marks as a whole number. The rubric must add up to the marks.
Do not invent facts outside the course material. Keep questions clear and suitable for undergraduate students."""

GENERATION_PROMPT = """Create an OBE-aligned exam using only the course material below.
Return JSON: {{"questions": [...]}} with one question for every line of the plan, in the same order.
""" + QUESTION_RULES + """
COURSE OUTCOMES:
{outcomes}
PLAN:
{plan}
COURSE MATERIAL:
{content}
"""

REWRITE_PROMPT = """A checker found mistakes in some exam questions. Rewrite only these questions and fix every problem listed.
Return JSON: {{"questions": [...]}}. Keep the "number" of each question.
""" + QUESTION_RULES + """
COURSE OUTCOMES:
{outcomes}
QUESTIONS TO FIX:
{questions}
COURSE MATERIAL:
{content}
"""
