import requests
from agent import synthesize
import pipeline
pipeline.list_files = lambda: "budget.txt, meeting_notes.txt, todo.txt"


GOAL = "Check my budget file and my todo list, then tell me what is left to do."
RESULTS = [
    {"evidence": "Cloud hosting: 12000\nTraining: 8000\nTools: 5000\nTotal: 25000"},
    {"evidence": "1. Finish Day 29 notes\n2. Review PySpark job logs\n3. Book dentist appointment"},
]
# fake file contents that match RESULTS, so the coverage check reads no real files
pipeline.run_tool = lambda name, args: {
    "budget.txt": RESULTS[0]["evidence"],
    "todo.txt": RESULTS[1]["evidence"],
    "meeting_notes.txt": "Sync notes.",
}[args["filename"]]

BAD = "There is 0 left to do."
GOOD = ("You have three tasks left:\n1. Finish Day 29 notes\n"
        "2. Review PySpark job logs\n3. Book dentist appointment")

passed = total = 0


def check(name, ok):
    global passed, total
    total += 1
    passed += bool(ok)
    print(f"{'✅' if ok else '❌'} {name}")


def make_fake(replies):
    calls = []

    def fake(messages):
        calls.append(messages)
        reply = replies[min(len(calls) - 1, len(replies) - 1)]
        if isinstance(reply, Exception):
            raise reply
        return reply
    return fake, calls


# 1. Bad first answer, good retry: the retry is used
fake, calls = make_fake([BAD, GOOD])
out = synthesize(GOAL, RESULTS, ask_model=fake)
check("1a. bad first answer triggers exactly one retry", len(calls) == 2)
check("1b. the improved retry replaces the first answer", out.startswith("You have three tasks left"))
check("1c. the correction written by code names the missing items",
      "Finish Day 29 notes" in calls[1][-1]["content"] and "left out" in calls[1][-1]["content"])
check("1d. the correction also names the invented number", "'0'" in calls[1][-1]["content"])
check("1e. the log shows the retry", "[Retry 1]" in out and "using the retry" in out)

# 2. Good first answer: no retry
fake, calls = make_fake([GOOD])
out = synthesize(GOAL, RESULTS, ask_model=fake)
check("2a. a good answer makes only one model call", len(calls) == 1)
check("2b. no retry appears in the output", "[Retry" not in out and "all OK" in out)

# 3. The retry is no better: keep the first answer, still capped at one retry
fake, calls = make_fake([BAD, BAD, GOOD])
out = synthesize(GOAL, RESULTS, ask_model=fake)
check("3a. the retry is capped at one", len(calls) == 2)
check("3b. a retry that doesn't improve it is not used", out.startswith(BAD))
check("3c. the remaining problems are still shown", "problem(s) remain" in out)

# 4. The model call fails during the retry: no crash, first answer kept
fake, calls = make_fake([BAD, requests.exceptions.ConnectionError("down")])
out = synthesize(GOAL, RESULTS, ask_model=fake)
check("4. a failed retry keeps the first answer", out.startswith(BAD) and "retry failed" in out)

# 5. The retry returns nothing: first answer kept
fake, calls = make_fake([BAD, ""])
out = synthesize(GOAL, RESULTS, ask_model=fake)
check("5. an empty retry keeps the first answer", out.startswith(BAD))

# 6. No evidence: the model is never called
fake, calls = make_fake([GOOD])
out = synthesize(GOAL, [{"evidence": ""}], ask_model=fake)
check("6. no evidence means no model call and no answer", out is None and len(calls) == 0)

# 7. A coverage gap blocks the answer: the model is never called
fake, calls = make_fake([GOOD])
out = synthesize(GOAL, [RESULTS[0]], ask_model=fake)      # the todo file was never read
check("7a. a never-read file blocks the model call", len(calls) == 0)
check("7b. the notice is written by code and names the file", out.startswith("INCOMPLETE") and "todo.txt" in out)
check("7c. the model's answer is not in the output", "three tasks" not in out)

print(f"\n{passed}/{total} passed")