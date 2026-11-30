import pipeline
from pipeline import check_goal_coverage

# Fake workspace, so the tests need no real files or Ollama
FILES = {
    "budget.txt": "Cloud hosting: 12000\nTraining: 8000\nTools: 5000\nTotal: 25000",
    "todo.txt": "1. Finish Day 31 notes\n2. Review PySpark job logs\n3. Book dentist appointment",
    "meeting_notes.txt": "Sync with the team on Airflow DAG retries.",
}
pipeline.list_files = lambda: "budget.txt, meeting_notes.txt, todo.txt"
pipeline.run_tool = lambda name, args: FILES[args["filename"]]

GLUE = "AWS Glue is a serverless data integration service used for discovering, preparing, and combining data."
PYSPARK = "PySpark is a Python API for Apache Spark, used for large-scale distributed data processing."

passed = 0
total = 0


def check(label, goal, evidence, want_status, want_text=None, want_count=None):
    global passed, total
    total += 1
    status, gaps = check_goal_coverage(goal, evidence)
    ok = status == want_status
    if want_text is not None:
        ok = ok and any(want_text in g for g in gaps)
    if want_count is not None:
        ok = ok and len(gaps) == want_count
    print(("PASS  " if ok else "FAIL  ") + label + f"  (got: {status}, {gaps})")
    if ok:
        passed += 1


GOAL1 = "Check my budget file and my todo list, then tell me what is left to do."

check("both named files were read", GOAL1, FILES["budget.txt"] + " " + FILES["todo.txt"], "OK")
check("todo list never read", GOAL1, FILES["budget.txt"], "FLAGGED", "todo.txt", 1)
check("budget never read", GOAL1, FILES["todo.txt"], "FLAGGED", "budget.txt", 1)
check("plain name 'meeting notes', never read", "Summarize my meeting notes.", FILES["budget.txt"],
      "FLAGGED", "meeting_notes.txt", 1)
check("content with newlines flattened still counts as read", "What is in my budget file?",
      FILES["budget.txt"].replace("\n", " | ").replace(" | ", " "), "OK")
check("both topics covered", "Explain what AWS Glue is and what PySpark is.", GLUE + " " + PYSPARK, "OK")
check("PySpark asked about, never retrieved (one gap, not two)", "Explain what AWS Glue is and what PySpark is.",
      GLUE, "FLAGGED", "pyspark", 1)
check("file missing from the workspace is not this check's job", "Read budget.txt and plans.txt and tell me the total.",
      FILES["budget.txt"], "OK")

# a tool error for a file must not crash or flag
pipeline.run_tool = lambda name, args: "Error: could not read file"
check("tool error is skipped, not flagged", "What is in my budget file?", "something else", "OK")

print(f"\n{passed}/{total} passed")