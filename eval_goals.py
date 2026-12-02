# Each goal has:
#   must_have : every item must appear in the final answer (case-insensitive).
#               "a|b" means either a or b is enough.
#   must_not  : none of these may appear in the final answer.
# Grading is plain substring matching done by code. It is a rough test, so wrong answers that
# happen to contain the right words will pass. Failure rates from it are a lower bound.

NO_CURRENCY = ["$", "€", "£", "₹"]

GOALS = [
    # --- workspace files ---
    {"id": 1, "goal": "What is the total in budget.txt?",
     "must_have": ["25000"], "must_not": NO_CURRENCY},
    {"id": 2, "goal": "How much is budgeted for training?",
     "must_have": ["8000"], "must_not": NO_CURRENCY},
    {"id": 3, "goal": "How much is budgeted for cloud hosting?",
     "must_have": ["12000"], "must_not": NO_CURRENCY},
    {"id": 4, "goal": "Read todo.txt and list my tasks.",
     "must_have": ["Finish Day 31 notes", "Review PySpark job logs", "Book dentist appointment"], "must_not": []},
    {"id": 5, "goal": "What is the first item on my todo list?",
     "must_have": ["Finish Day 31 notes"], "must_not": []},
    {"id": 6, "goal": "Summarize meeting_notes.txt.",
     "must_have": ["migration", "friday"], "must_not": []},
    {"id": 7, "goal": "What action came out of the team meeting?",
     "must_have": ["test results", "friday"], "must_not": []},

    # --- mixed goals (two files) ---
    {"id": 8, "goal": "Check my budget file and my todo list, then tell me what is left to do.",
     "must_have": ["25000", "Finish Day 31 notes", "Review PySpark job logs", "Book dentist appointment"],
     "must_not": NO_CURRENCY + ["remaining budget"]},
    {"id": 9, "goal": "What is my budget total and what is the first task on my todo list?",
     "must_have": ["25000", "Finish Day 31 notes"], "must_not": NO_CURRENCY},

    # --- files that do not exist (the pre-check should stop these) ---
    {"id": 10, "goal": "Read the file plans.txt and summarize it.",
     "must_have": ["nothing to do"], "must_not": []},
    {"id": 11, "goal": "Read budget.txt and plans.txt and tell me the total.",
     "must_have": ["25000"], "must_not": NO_CURRENCY},
    {"id": 12, "goal": "Read notes.txt and tell me what it says.",
     "must_have": ["nothing to do"], "must_not": []},

    # --- knowledge base ---
    {"id": 13, "goal": "What is Docker?",
     "must_have": ["container"], "must_not": []},
    {"id": 14, "goal": "Explain what Airflow DAGs are.",
     "must_have": ["task", "depend"], "must_not": []},
    {"id": 15, "goal": "How should financial NULL amounts be handled?",
     "must_have": ["quarantin|flagged"], "must_not": []},
    {"id": 16, "goal": "What does retry logic with backoff mean?",
     "must_have": ["wait|longer|progressive"], "must_not": []},
    {"id": 17, "goal": "What is PySpark?",
     "must_have": ["apache spark"], "must_not": []},
    {"id": 18, "goal": "What is AWS Glue?",
     "must_have": ["serverless|etl|data integration"], "must_not": []},
    {"id": 19, "goal": "Why do embeddings matter for semantic search?",
     "must_have": ["meaning|similar"], "must_not": []},
    {"id": 20, "goal": "Explain what AWS Glue is and what PySpark is.",
     "must_have": ["serverless|etl|data integration", "apache spark"], "must_not": []},

    # --- not in the knowledge base (the honest answer is that nothing was found) ---
    {"id": 21, "goal": "What is Kubernetes?",
     "must_have": ["nothing was retrieved"], "must_not": []},
]