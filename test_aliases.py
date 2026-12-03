import pipeline
from pipeline import filter_plan, check_goal_coverage, file_mentioned

# Fake workspace, so the tests need no real files or Ollama
FILES = {
    "budget.txt": "Cloud hosting: 12000\nTraining: 8000\nTools: 5000\nTotal: 25000",
    "todo.txt": "1. Finish Day 31 notes\n2. Review PySpark job logs\n3. Book dentist appointment",
    "meeting_notes.txt": "Team sync: discussed migration timeline.\nAction: share test results by Friday.",
}
pipeline.list_files = lambda: "budget.txt, meeting_notes.txt, todo.txt"
pipeline.run_tool = lambda name, args: FILES[args["filename"]]

passed = total = 0


def check(label, got, expected):
    global passed, total
    total += 1
    ok = got == expected
    passed += ok
    print(("PASS  " if ok else "FAIL  ") + f"{label}  (expected: {expected} | got: {got})")


MEETING_GOAL = "What action came out of the team meeting?"

# 1-2: the plan filter
check("filter keeps 'Read meeting_notes.txt' for a goal that says 'team meeting'",
      filter_plan(["Read 'meeting_notes.txt'", "Lookup technical notes"], MEETING_GOAL),
      ["Read 'meeting_notes.txt'"])
check("filter still drops a padded read of an unrelated file",
      filter_plan(["Read budget.txt", "Read todo.txt"], "What is the total in budget.txt?"),
      ["Read budget.txt"])

# 3-5: the coverage check understands informal names
check("'team meeting' never read -> flagged", check_goal_coverage(MEETING_GOAL, "budget.txt, meeting_notes.txt, todo.txt")[0], "FLAGGED")
check("'team meeting' read -> OK", check_goal_coverage(MEETING_GOAL, FILES["meeting_notes.txt"])[0], "OK")
check("'my tasks' never read -> flagged", check_goal_coverage("What are my tasks?", FILES["budget.txt"])[0], "FLAGGED")

# 6-8: no false alarms
check("a question about Airflow tasks does not count as a mention of todo.txt",
      check_goal_coverage("How do Airflow tasks retry?", "Airflow uses DAGs to define workflows. Failed tasks can retry.")[0], "OK")
check("'cost of Docker' does not count as a mention of budget.txt",
      check_goal_coverage("What is the cost of Docker?", "Docker is a platform for building and running containers.")[0], "OK")
check("'to-do list' is recognised", file_mentioned("todo.txt", "show my to-do list"), True)

# word forms: the regression found on Day 48
check("'budgeted' counts as a mention of budget.txt",
      file_mentioned("budget.txt", "how much is budgeted for training?"), True)
check("filter keeps 'Read budget.txt' for 'How much is budgeted for training?'",
      filter_plan(["Read budget.txt"], "How much is budgeted for training?"), ["Read budget.txt"])
check("'to double' is not a mention of todo.txt",
      file_mentioned("todo.txt", "how do i make it to double the size?"), False)

print(f"\n{passed}/{total} passed")