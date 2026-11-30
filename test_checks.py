from pipeline import check_denial, check_numbers_and_symbols, check_file_claims, check_list_coverage
import pipeline

pipeline.list_files = lambda: "budget.txt, meeting_notes.txt, todo.txt"

BUDGET = "Cloud hosting: 12000 | Training: 8000 | Tools: 5000 | Total: 25000"
TODO = "1. Finish Day 29 notes | 2. Review PySpark job logs | 3. Book dentist appointment |"
BOTH = BUDGET + " " + TODO
GOAL = "Check my budget file and my todo list, then tell me what is left to do."
TODO_LINES = "1. Finish Day 29 notes\n2. Review PySpark job logs\n3. Book dentist appointment"

passed = 0
total = 0


def check(name, expected, got):
    global passed, total
    total += 1
    ok = expected == got
    passed += ok
    print(f"{'PASS' if ok else 'FAIL'}  {name}  (expected: {expected} | got: {got})")


check("Denial: 'no information' despite sources", True,
      check_denial("There is no information about a budget file or todo list in the retrieved text.", BOTH))
check("Denial: correct answer", False,
      check_denial("You have three tasks left to do:\n1. Finish Day 29 notes", BOTH))
check("Denial: no evidence, honest 'I don't have it'", False,
      check_denial("I don't have that information.", ""))

check("Numbers: '0 items left'", "FLAGGED",
      check_numbers_and_symbols("You have 0 items left to do.", BOTH, GOAL)[0])
check("Numbers: invented '$' signs", "FLAGGED",
      check_numbers_and_symbols("The total budget is $25,000.", BUDGET, "")[0])
check("Numbers: plain 'Total: 25000'", "OK",
      check_numbers_and_symbols("Total: 25000", BUDGET, "")[0])
check("Numbers: numbered todo list", "OK",
      check_numbers_and_symbols(TODO_LINES, TODO, "")[0])
check("Numbers: invented year", "FLAGGED",
      check_numbers_and_symbols("PySpark has been used since 2017.", "PySpark is a Python API for Apache Spark.", "")[0])

check("File claim: says budget.txt does not exist", True,
      bool(check_file_claims("The files plans.txt and budget.txt do not exist.")))
check("File claim: correctly says plans.txt is missing", False,
      bool(check_file_claims("plans.txt does not exist.")))

check("Coverage: two of three items dropped", "FLAGGED",
      check_list_coverage("There is nothing left to do.\n\n1. Book dentist appointment", TODO_LINES)[0])
check("Coverage: all three items present", "OK",
      check_list_coverage("You have three tasks left:\n" + TODO_LINES, TODO_LINES)[0])
check("Coverage: no list in the sources", "NO_LIST_IN_SOURCES",
      check_list_coverage("Total: 25000", BUDGET)[0])

print(f"\n{passed}/{total} passed")
