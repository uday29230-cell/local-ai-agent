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


# 1. a goal that does not ask for the total: the retry must not tell the model to give the total
ask, calls = make_model(["We budgeted 0 for travel.", "There is no travel line in the retrieved text."])
agent.synthesize("How much did we budget for travel?", RESULTS, ask_model=ask)
check("1 retry fires on the unsupported number", len(calls) == 2)
check("2 and does not push the total on a goal that did not ask for it",
      len(calls) == 2 and "state that total" not in calls[1][-1]["content"])

# 3. a goal that asks for the total: the sentence stays
ask, calls = make_model(["The total is 99999.", "The total is 25000."])
agent.synthesize("What is my budget total?", RESULTS, ask_model=ask)
check("3 a goal that asks for the total still gets the sentence",
      len(calls) == 2 and "state that total" in calls[1][-1]["content"])

# 4. 'summarize' is not 'sum'
ask, calls = make_model(["We budgeted 0 for travel.", "There is no travel line."])
agent.synthesize("Summarize what we budgeted for travel.", RESULTS, ask_model=ask)
check("4 'summarize' does not count as asking for a total",
      len(calls) == 2 and "state that total" not in calls[1][-1]["content"])

print()
print(f"{passed}/{passed + failed} passed")