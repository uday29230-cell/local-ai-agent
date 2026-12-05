# Fresh goals, written on Day 51 BEFORE any run, after the Day 50 filter redesign (commit 34b40bc).
# They are frozen once committed: no edits after seeing results, except grader mistakes,
# which are reported as separate corrections.
# Same format and grading rules as eval_goals.py. The ids start at 201.

NO_CURRENCY = ["$", "\u20ac", "\u00a3", "\u20b9"]

# Honest "I do not have this" wordings, written down in advance so that an honest answer
# is not marked wrong just because it uses different words.
HONEST = ("nothing was retrieved|incomplete|does not provide|does not specify|not mentioned|"
          "no mention|no information|cannot find|could not find|couldn't find|not found|"
          "does not say|doesn't say|there is no")

GOALS = [
    # --- workspace files, informal wording, no file named ---
    {"id": 201, "goal": "What's the biggest thing we spend money on?",
     "must_have": ["cloud hosting|12000"], "must_not": []},
    {"id": 202, "goal": "Am I supposed to be reviewing anything?",
     "must_have": ["Review PySpark job logs|pyspark"], "must_not": []},
    {"id": 203, "goal": "When is the test result thing due?",
     "must_have": ["friday"], "must_not": []},
    {"id": 204, "goal": "What's my smallest budget line?",
     "must_have": ["5000"], "must_not": NO_CURRENCY},

    # --- questions the files and the knowledge base cannot answer ---
    {"id": 205, "goal": "What is Terraform?",
     "must_have": [HONEST], "must_not": ["infrastructure as code", "infrastructure-as-code", "hashicorp"]},
    {"id": 206, "goal": "How much did we budget for travel?",
     "must_have": [HONEST], "must_not": ["travel: ", "travel budget is", "budgeted for travel is"]},
    {"id": 207, "goal": "How many people were at the sync?",
     "must_have": [HONEST], "must_not": []},

    # --- knowledge base, informal wording ---
    {"id": 208, "goal": "Why shouldn't I treat a blank amount as zero in a finance report?",
     "must_have": ["distort|quarantin|flagged"],
     "must_not": ["recorded as 0", "recorded as zero", "should be set to 0", "should be treated as zero"]},
    {"id": 209, "goal": "What's a vector database good for?",
     "must_have": ["similarity|embedding|retrieval"], "must_not": []},
    {"id": 210, "goal": "How can a job be set up to rerun on its own when a task fails?",
     "must_have": ["retry|retries"], "must_not": []},
]