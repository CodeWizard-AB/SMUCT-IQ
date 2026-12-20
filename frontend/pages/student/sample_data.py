# sample_data.py: made-up exams so the student screens have something to show.
# When the back end is ready, these come from the server instead.

QUESTIONS = [
    {"text": "Which normal form removes partial dependencies?", "type": "MCQ",
     "options": ["First normal form", "Second normal form", "Third normal form", "BCNF"],
     "correct": "Second normal form", "explanation": "2NF removes partial dependency on part of a composite key.",
     "marks": 4},
    {"text": "A table in 3NF can still contain transitive dependencies.", "type": "True/False",
     "options": ["True", "False"], "correct": "False",
     "explanation": "3NF exists to remove transitive dependencies.", "marks": 2},
    {"text": "Which key uniquely identifies each row in a table?", "type": "MCQ",
     "options": ["Foreign key", "Primary key", "Composite index", "Candidate view"],
     "correct": "Primary key", "explanation": "The primary key is unique for every row.", "marks": 4},
    {"text": "Normalization reduces data redundancy.", "type": "True/False",
     "options": ["True", "False"], "correct": "True",
     "explanation": "Splitting tables removes repeated data.", "marks": 2},
    {"text": "Why do we normalize a database? Answer in one or two sentences.", "type": "Short answer",
     "options": [], "correct": "To reduce redundancy and avoid update, insert and delete anomalies.",
     "explanation": "Look for redundancy and anomalies.", "marks": 8},
]

TOTAL_MARKS = sum(q["marks"] for q in QUESTIONS)  # 20

INSTRUCTIONS = "Answer every question. Short answers are marked by your teacher. No calculators."

AVAILABLE_EXAMS = [
    {"title": "Normalization Quiz", "course": "Database Systems", "teacher": "Mr. Rahman", "minutes": 30,
     "closes": "Closes 25 Dec, 11:59 PM", "questions": QUESTIONS, "marks": TOTAL_MARKS, "instructions": INSTRUCTIONS},
    {"title": "SQL Joins Test", "course": "Database Systems", "teacher": "Mr. Rahman", "minutes": 45,
     "closes": "Closes 28 Dec, 06:00 PM", "questions": QUESTIONS[:3], "marks": 12, "instructions": INSTRUCTIONS},
    {"title": "Python Basics", "course": "Programming 1", "teacher": "Ms. Akter", "minutes": 20,
     "closes": "Closes 30 Dec, 11:59 PM", "questions": QUESTIONS[1:4], "marks": 8, "instructions": INSTRUCTIONS},
]

# past attempts: (exam, date, answers). The answers are {question number: what the student chose or wrote}
HISTORY = [
    (AVAILABLE_EXAMS[0], "12 Dec 2026", {0: "Second normal form", 1: "False", 2: "Primary key", 3: "False",
                                         4: "To remove repeated data and avoid anomalies."}),
    (AVAILABLE_EXAMS[1], "5 Dec 2026", {0: "First normal form", 1: "False", 2: "Primary key"}),
    (AVAILABLE_EXAMS[2], "28 Nov 2026", {0: "False", 1: "Foreign key", 2: "True"}),
]


def mark(exam, answers):
    """Marks the answers. Returns (score, pending, rows).
    Short answers are not auto-marked: they wait for the teacher (pending marks)."""
    score = pending = 0
    rows = []
    for i, q in enumerate(exam["questions"]):
        given = answers.get(i, "")
        if q["type"] == "Short answer":
            result = "pending" if given.strip() else "wrong"
            pending += q["marks"] if given.strip() else 0
        else:
            result = "right" if given == q["correct"] else "wrong"
            score += q["marks"] if result == "right" else 0
        rows.append((q, given, result))
    return score, pending, rows
