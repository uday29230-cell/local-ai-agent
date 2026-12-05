import pipeline

pipeline.list_files = lambda: "budget.txt, meeting_notes.txt, todo.txt"

passed = 0
failed = 0


def check(name, steps, goal, kb_match, expected):
    global passed, failed
    try:
        got = pipeline.filter_plan(steps, goal, kb_match=kb_match)
    except Exception as e:
        got = "ERROR: " + repr(e)
    if got == expected:
        passed += 1
        print("PASS", name)
    else:
        failed += 1
        print("FAIL", name)
        print("   expected:", expected)
        print("   got:     ", got)


# 1. informal file goal: the model's correct read must survive
check("1 informal file goal keeps the read",
      ["Read file: budget.txt"],
      "What is my spend on tools?", False,
      ["Read file: budget.txt"])

# 2. known trade-off: all three reads are kept when the goal is vague (measured live later)
check("2 vague goal keeps all three reads",
      ["Read todo.txt", "Read meeting_notes.txt", "Read budget.txt"],
      "What is on my plate this week?", False,
      ["Read todo.txt", "Read meeting_notes.txt", "Read budget.txt"])

# 3. knowledge-base goal: padded file read is dropped
check("3 KB goal drops the padded file read",
      ["Read 'budget.txt' to see available retry attempts",
       "Look up 'exponential backoff' in technical notes"],
      "How do I stop retries from hammering a server that is down?", True,
      [])

# 4. goal names the file by alias: keep the read even when the KB matches
check("4 alias in the goal keeps the read",
      ["Read todo.txt"],
      "What does my task list say about Airflow?", True,
      ["Read todo.txt"])

# 5. invented file name is dropped
check("5 invented file is dropped",
      ["Read tool.txt"],
      "What is my spend on tools?", False,
      [])

# 6. 'read the documentation' step is dropped
check("6 documentation read is dropped",
      ["Read the Docker documentation to find the retry policy"],
      "How do I stop retries from hammering a server that is down?", False,
      [])

# 7. a lookup of a topic the goal names is kept
check("7 KB lookup for a named topic is kept",
      ["Look up 'airflow' in technical notes"],
      "Explain Airflow retries", True,
      ["Look up 'airflow' in technical notes"])

# 8. padded lookup is dropped, the read is kept
check("8 padded lookup dropped, read kept",
      ["Read budget.txt", "Look up AWS Glue costs"],
      "How much goes to cloud?", False,
      ["Read budget.txt"])

# 9. regression guard from Day 48: 'budgeted' still counts as 'budget'
check("9 budgeted still matches budget",
      ["Read budget.txt"],
      "How much is budgeted for training?", True,
      ["Read budget.txt"])

# 10. Day 48 alias: team meeting
check("10 team meeting alias still works",
      ["Read meeting_notes.txt"],
      "What action came out of the team meeting?", True,
      ["Read meeting_notes.txt"])

# 11. a lookup that names a file is not a read, so it is dropped
check("11 lookup naming a file is dropped",
      ["Look up 'budget.txt' in technical notes"],
      "What is my spend on tools?", False,
      [])

# 12. goal names one file: a read of another file is padding and is dropped
check("12 goal names budget.txt, read of todo.txt is dropped",
      ["Read budget.txt", "Read todo.txt"],
      "What is the total in budget.txt?", False,
      ["Read budget.txt"])

# 13. goal names two files: both reads kept, a third is dropped
check("13 goal names two files, third read dropped",
      ["Read budget.txt", "Read todo.txt", "Read meeting_notes.txt"],
      "Compare budget.txt with todo.txt", False,
      ["Read budget.txt", "Read todo.txt"])

print()
print(f"{passed}/{passed + failed} passed")