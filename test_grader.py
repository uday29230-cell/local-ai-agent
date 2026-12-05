import evaluate

passed = 0
failed = 0


def check(name, got, expected):
    global passed, failed
    if got == expected:
        passed += 1
        print("PASS", name)
    else:
        failed += 1
        print("FAIL", name, "| expected", expected, "got", got)


check("1 5000 is not inside 25000", evaluate.meets("the total is 25000", "5000"), False)
check("2 5000 alone is found", evaluate.meets("tools: 5000", "5000"), True)
check("3 25000 is found", evaluate.meets("25000", "25000"), True)
check("4 5000 among other numbers", evaluate.meets("12000 and 5000 and 8000", "5000"), True)
check("5 number followed by a full stop", evaluate.meets("you spend 5000.", "5000"), True)
check("6 either word is enough", evaluate.meets("share it on friday", "monday|friday"), True)
check("7 words still match inside words", evaluate.meets("use exponential backoff", "backoff"), True)
check("8 missing word", evaluate.meets("nothing here", "wait|backoff"), False)

print()
print(f"{passed}/{passed + failed} passed")
