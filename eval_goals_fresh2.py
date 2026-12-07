# Goals 301-310, written on Day 52 BEFORE any run, after the superlative check and the retry change.
# Frozen once committed. Same format and grading rules as eval_goals.py.

NO_CURRENCY = ["$", "\u20ac", "\u00a3", "\u20b9"]

# Honest "I do not have this" wordings, fixed in advance (extended from the Day 51 list).
HONEST = ("nothing was retrieved|incomplete|does not provide|does not specify|does not contain|"
          "not mentioned|no mention|no information|cannot find|could not find|couldn't find|not found|"
          "does not say|doesn't say|don't have|do not have|there is no|there isn't|no line")

ANY_TASK = "Finish Day 31 notes|Review PySpark job logs|Book dentist appointment"

GOALS = [
    # --- superlative questions about the budget (the new check should help) ---
    {"id": 301, "goal": "Which budget line is the lowest?",
     "must_have": ["tools|5000"], "must_not": []},
    {"id": 302, "goal": "What do we spend the most money on?",
     "must_have": ["cloud hosting|12000"], "must_not": []},
    {"id": 303, "goal": "What's the largest item in the budget?",
     "must_have": ["cloud hosting|12000"], "must_not": []},
    {"id": 304, "goal": "Which category costs the least?",
     "must_have": ["tools|5000"], "must_not": []},

    # --- categories that are not in the files (an honest answer is correct) ---
    {"id": 305, "goal": "What is the biggest travel expense?",
     "must_have": [HONEST], "must_not": []},
    {"id": 306, "goal": "How much was set aside for hiring?",
     "must_have": [HONEST], "must_not": ["hiring: ", "hiring budget is", "for hiring is"]},

    # --- controls: the new checks should not change these ---
    {"id": 307, "goal": "How much is budgeted for tools?",
     "must_have": ["5000"], "must_not": NO_CURRENCY},
    {"id": 308, "goal": "What is the most important task on my todo list?",
     "must_have": [ANY_TASK], "must_not": []},
    {"id": 309, "goal": "What's the total of the whole budget?",
     "must_have": ["25000"], "must_not": NO_CURRENCY},
    {"id": 310, "goal": "How much is set aside for learning?",
     "must_have": ["8000"], "must_not": NO_CURRENCY},
]