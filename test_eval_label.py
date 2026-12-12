import evaluate

passed = 0
total = 0


def check(name, ok):
    global passed, total
    total += 1
    passed += bool(ok)
    print(("PASS " if ok else "FAIL ") + name)


g = "gemini-3.5-flash-lite"
check("no backend: label is just the model", evaluate.run_label("llama3.2:3b", None, g) == "llama3.2:3b")
check("empty backend: label is just the model", evaluate.run_label("llama3.2:3b", "", g) == "llama3.2:3b")
check("'ollama': label is just the model", evaluate.run_label("llama3.2:3b", "ollama", g) == "llama3.2:3b")
check("'gemini': label names both models",
      evaluate.run_label("llama3.2:3b", "gemini", g) == "llama3.2:3b+gemini:gemini-3.5-flash-lite")
check("case and spaces are tolerated",
      evaluate.run_label("llama3.2:3b", " Gemini ", g) == "llama3.2:3b+gemini:gemini-3.5-flash-lite")

try:
    evaluate.run_label("llama3.2:3b", "gemni", g)
    stopped = False
except SystemExit as e:
    stopped = "gemni" in str(e)
check("a typo stops the run and names the value", stopped)

name = evaluate.run_label("llama3.2:3b", "gemini", g).replace(":", "-")
check("file name has no characters Windows rejects", not any(c in name for c in '<>:"/\\|?*'))

print(f"\n{passed}/{total} passed")