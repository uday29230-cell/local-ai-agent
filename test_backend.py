import os

import requests

import agent

passed = 0
total = 0


def check(name, ok):
    global passed, total
    total += 1
    passed += bool(ok)
    print(("PASS " if ok else "FAIL ") + name)


def local_fake(messages):
    return {"role": "assistant", "content": "  local answer  "}


def hosted_fake(messages):
    return "  hosted answer  "


def must_not_call(messages):
    raise AssertionError("the wrong backend was called")


def hosted_down(messages):
    raise requests.exceptions.RequestException("Gemini returned HTTP 503")


def error_of(fn, kind):
    try:
        fn()
    except kind as e:
        return str(e)
    return None


agent.chat = local_fake
agent.gemini_chat = must_not_call
os.environ.pop("SUMMARY_BACKEND", None)
check("default: local model is used", agent.model_call([]) == "local answer")

os.environ["SUMMARY_BACKEND"] = ""
check("empty value: local model is used", agent.model_call([]) == "local answer")

os.environ["SUMMARY_BACKEND"] = "ollama"
check("'ollama': local model is used", agent.model_call([]) == "local answer")

agent.chat = must_not_call
agent.gemini_chat = hosted_fake
os.environ["SUMMARY_BACKEND"] = "gemini"
check("'gemini': hosted model is used", agent.model_call([]) == "hosted answer")

os.environ["SUMMARY_BACKEND"] = " Gemini "
check("value is case and space tolerant", agent.model_call([]) == "hosted answer")

os.environ["SUMMARY_BACKEND"] = "gemni"
msg = error_of(lambda: agent.model_call([]), ValueError)
check("a typo raises and names the bad value", msg is not None and "gemni" in msg)

os.environ["SUMMARY_BACKEND"] = "gemini"
agent.gemini_chat = hosted_down
check("hosted failure is a RequestException (the summary step already handles it)",
      error_of(lambda: agent.model_call([]), requests.exceptions.RequestException) is not None)

agent.gemini_chat = lambda messages: "25000"
results = [{"evidence": "Cloud hosting: 12000\nTraining: 8000\nTools: 5000\nTotal: 25000"}]
out = agent.synthesize("What is the total budget?", results)
check("synthesize uses the hosted answer", out is not None and out.startswith("25000"))
check("the checks still run on the hosted answer", "[Coverage check" in out and "[Precise checks" in out)

print(f"\n{passed}/{total} passed")