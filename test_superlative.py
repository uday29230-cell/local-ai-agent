import pipeline

passed = 0
failed = 0
EV = "Cloud hosting: 12000\nTraining: 8000\nTools: 5000\nTotal: 25000"


def check(name, got, expected_count):
    global passed, failed
    n = len(got)
    if n == expected_count:
        passed += 1
        print("PASS", name)
    else:
        failed += 1
        print("FAIL", name, "| expected", expected_count, "problems, got", n, got)


c = pipeline.check_superlative

check("1 smallest, wrong number", c("8000", "What's my smallest budget line?", EV), 1)
check("2 smallest, right number", c("5000", "What's my smallest budget line?", EV), 0)
check("3 smallest, right name", c("Tools", "What's my smallest budget line?", EV), 0)
check("4 biggest, wrong line", c("Training, with 8000, is the biggest thing we spend money on.",
                                 "What's the biggest thing we spend money on?", EV), 1)
check("5 biggest, right number alone", c("12000", "What's the biggest thing we spend money on?", EV), 0)
check("6 no superlative, check does not apply", c("25000", "How much is budgeted for training?", EV), 0)
check("7 the total is not a line", c("25000", "What is the biggest line?", EV), 1)
check("8 only one labelled line", c("9999", "What is the smallest line?", "Tools: 5000"), 0)
check("9 both words in the goal, skipped", c("1", "Which is the smallest and which is the biggest?", EV), 0)
check("10 tie, right answer", c("5", "What is the smallest?", "A: 5\nB: 5\nC: 9"), 0)
check("11 tie, wrong answer", c("9", "What is the smallest?", "A: 5\nB: 5\nC: 9"), 1)
check("12 evidence given as a list", c("8000", "What's my smallest budget line?", [EV]), 1)
check("13 todo list has no labelled numbers", c("Finish Day 31 notes", "What is the most important task?",
                                                 "1. Finish Day 31 notes\n2. Review PySpark job logs"), 0)
check("14 'the most' phrase", c("Training", "What do we spend the most on?", EV), 1)
check("15 cheapest, wrong number", c("12000", "What's the cheapest line?", EV), 1)

print()
print(f"{passed}/{passed + failed} passed")