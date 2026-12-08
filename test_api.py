from fastapi.testclient import TestClient
import api

client = TestClient(api.app)
passed = 0
total = 0


def check(name, ok):
    global passed, total
    total += 1
    passed += ok
    print(("PASS " if ok else "FAIL ") + name)


def fake_ok(goal):
    print("GOAL:", goal)
    print("Plan (fake):")
    print("\nFINAL ANSWER (written by the model from the raw tool output):")
    print("Total: 25000")
    print("\nSOURCES (raw tool output, printed by code):")
    print("  budget.txt: Total: 25000")


def fake_no_answer(goal):
    print("Nothing to do: every file named in the goal is missing.")


def fake_crash(goal):
    raise RuntimeError("boom")


api.run_goal = fake_ok
r = client.post("/ask", json={"goal": "What is the total budget?"})
check("normal goal returns 200", r.status_code == 200)
check("answer is extracted", r.json()["answer"] == "Total: 25000")
check("sources are extracted", "budget.txt" in (r.json()["sources"] or ""))
check("log keeps the plan", "Plan (fake)" in r.json()["log"])

api.run_goal = fake_no_answer
r = client.post("/ask", json={"goal": "Read plans.txt"})
check("no final answer gives answer None", r.status_code == 200 and r.json()["answer"] is None)
check("log still returned", "missing" in r.json()["log"])

api.run_goal = fake_crash
r = client.post("/ask", json={"goal": "anything"})
check("a crash returns 500 with the reason", r.status_code == 500 and "boom" in r.json()["detail"])

api.run_goal = fake_ok
check("empty goal returns 400", client.post("/ask", json={"goal": "   "}).status_code == 400)
check("too-long goal returns 400", client.post("/ask", json={"goal": "x" * 501}).status_code == 400)
check("missing field returns 422", client.post("/ask", json={}).status_code == 422)
check("health works", client.get("/health").json() == {"status": "ok"})

def fake_clean(goal):
    print("\nFINAL ANSWER (written by the model from the raw tool output):")
    print("25000")
    print("[Sentence check (informational): TOO_SHORT_TO_CHECK]")
    print("[Precise checks: all OK]")
    print("[Coverage check (goal vs. what was read): OK]")
    print("\nSOURCES (raw tool output, printed by code):")
    print("  budget.txt: Total: 25000")


def fake_flagged(goal):
    print("\nFINAL ANSWER (written by the model from the raw tool output):")
    print("Line one of the answer.")
    print("Line two of the answer.")
    print("[Retry 1] the first answer had 1 problem(s). Asking once more, with the facts written by code.")
    print("[Sentence check (informational): TOO_SHORT_TO_CHECK]")
    print("[Precise checks: 1 problem(s) remain]")
    print("   - number: 0 is not in the sources")
    print("[Coverage check (goal vs. what was read): INCOMPLETE]")
    print("   - todo.txt was never read")
    print("\nSOURCES (raw tool output, printed by code):")
    print("  budget.txt: Total: 25000")


api.run_goal = fake_clean
d = client.post("/ask", json={"goal": "g"}).json()
check("clean: answer has no check lines", d["answer"] == "25000")
check("clean: checks are in their own field", "Precise checks: all OK" in d["checks"])
check("clean: checks_ok is true", d["checks_ok"] is True)

api.run_goal = fake_flagged
d = client.post("/ask", json={"goal": "g"}).json()
check("flagged: multi-line answer kept whole", d["answer"] == "Line one of the answer.\nLine two of the answer.")
check("flagged: retry and problems are in checks", "[Retry 1]" in d["checks"] and "problem(s) remain" in d["checks"])
check("flagged: checks_ok is false", d["checks_ok"] is False)
check("flagged: sources still separate", d["sources"].strip().startswith("budget.txt"))

api.run_goal = fake_ok
d = client.post("/ask", json={"goal": "g"}).json()
check("no check lines: checks and checks_ok are None", d["checks"] is None and d["checks_ok"] is None)

def fake_missing(goal):
    print("Pre-check (done by code): not in the workspace: plans.txt, notes.txt")
    print("\nFINAL ANSWER (written by the model from the raw tool output):")
    print("25000")
    print("[Sentence check (informational): TOO_SHORT_TO_CHECK]")
    print("[Precise checks: all OK]")
    print("[Coverage check (goal vs. what was read): OK]")
    print("\nSOURCES (raw tool output, printed by code):")
    print("  budget.txt: Total: 25000")
    print("[Added by code] Not found in the workspace: plans.txt, notes.txt")


def fake_all_missing(goal):
    print("Pre-check (done by code): not in the workspace: plans.txt")
    print("\nNothing to do: every file named in the goal is missing.")


api.run_goal = fake_missing
d = client.post("/ask", json={"goal": "g"}).json()
check("missing: files listed", d["missing_files"] == ["plans.txt", "notes.txt"])
check("missing: notice removed from sources", "Added by code" not in d["sources"] and d["sources"].startswith("budget.txt"))
check("missing: checks_ok stays true but ok is false", d["checks_ok"] is True and d["ok"] is False)

api.run_goal = fake_all_missing
d = client.post("/ask", json={"goal": "g"}).json()
check("all missing: listed, no answer, ok false", d["missing_files"] == ["plans.txt"] and d["answer"] is None and d["ok"] is False)

api.run_goal = fake_clean
d = client.post("/ask", json={"goal": "g"}).json()
check("clean: no missing files and ok is true", d["missing_files"] == [] and d["ok"] is True)

api.run_goal = fake_ok
d = client.post("/ask", json={"goal": "g"}).json()
check("no check lines: missing empty and ok is None", d["missing_files"] == [] and d["ok"] is None)

print(f"\n{passed}/{total} passed")