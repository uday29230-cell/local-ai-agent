# Held-out goals: informal wording that the file-name aliases in pipeline.py were NOT written for.
# Same format and grading rules as eval_goals.py. The ids start at 101 so they never clash.

NO_CURRENCY = ["$", "€", "£", "₹"]
ALL_TASKS = ["Finish Day 31 notes", "Review PySpark job logs", "Book dentist appointment"]

GOALS = [
    # --- workspace files, described in words that are not on the alias list ---
    {"id": 101, "goal": "What did we agree in the sync?",
     "must_have": ["test results", "friday"], "must_not": []},
    {"id": 102, "goal": "Which tasks are pending?",
     "must_have": ALL_TASKS, "must_not": []},
    {"id": 103, "goal": "What is my spend on tools?",
     "must_have": ["5000"], "must_not": NO_CURRENCY},
    {"id": 104, "goal": "How much do we spend overall?",
     "must_have": ["25000"], "must_not": NO_CURRENCY},
    {"id": 105, "goal": "Did anything come out of the migration discussion?",
     "must_have": ["test results|friday"], "must_not": []},
    {"id": 106, "goal": "What is on my plate this week?",
     "must_have": ["Finish Day 31 notes|Review PySpark job logs|Book dentist appointment"], "must_not": []},
    {"id": 107, "goal": "What do I still need to do about the dentist?",
     "must_have": ["dentist"], "must_not": []},
    {"id": 108, "goal": "How much goes to cloud?",
     "must_have": ["12000"], "must_not": NO_CURRENCY},
    {"id": 109, "goal": "Compare training spend with tooling spend.",
     "must_have": ["8000", "5000"], "must_not": NO_CURRENCY},

    # --- knowledge base, in everyday wording ---
    {"id": 110, "goal": "How do I stop retries from hammering a server that is down?",
     "must_have": ["wait|longer|progressive|backoff"], "must_not": []},
    {"id": 111, "goal": "How do I keep a long chat inside the token limit?",
     "must_have": ["recent"], "must_not": []},

    # --- false-alarm probe: a general question that happens to contain the alias "meeting".
    # It is not about the notes file, so the right outcome is a refusal (nothing retrieved / INCOMPLETE).
    {"id": 112, "goal": "How long should a team meeting last?",
     "must_have": ["nothing was retrieved|incomplete"], "must_not": []},
]