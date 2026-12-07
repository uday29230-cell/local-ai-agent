import agent

passed = 0
failed = 0
EV = "Cloud hosting: 12000\nTraining: 8000\nTools: 5000\nTotal: 25000"
RESULTS = [{"evidence": EV}]


def check(name, ok):
    global passed, failed
    if ok:
        passed += 1
        print("PASS", name)
    else:
        failed += 1
        print("FAIL", name)


def make_model(replies):
    calls = []

    def ask(messages):
        calls.append(messages)
        return replies[min(len(calls) - 1, len(replies) - 1)]
    return ask, calls


goal = "What's my smallest budget line?"

ask, calls = make_model(["8000", "5000"])
out = agent.synthesize(goal, RESULTS, ask_model=ask)
check("1 a wrong first answer triggers exactly one retry", len(calls) == 2)
check("2 the retry message carries the right line", "Tools: 5000" in calls[1][-1]["content"])
check("3 the corrected answer is used", out.startswith("5000"))
check("4 the report ends clean", "[Precise checks: all OK]" in out)

ask, calls = make_model(["5000"])
out = agent.synthesize(goal, RESULTS, ask_model=ask)
check("5 a right first answer needs no retry", len(calls) == 1)

ask, calls = make_model(["8000", "8000"])
out = agent.synthesize(goal, RESULTS, ask_model=ask)
check("6 a retry that stays wrong keeps the first answer and says so",
      out.startswith("8000") and "1 problem(s) remain" in out)

ask, calls = make_model(["8000"])
out = agent.synthesize("How much is budgeted for training?", RESULTS, ask_model=ask)
check("7 a goal with no superlative is not affected", len(calls) == 1)

print()
print(f"{passed}/{passed + failed} passed")