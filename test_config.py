import importlib
import os

passed = 0
total = 0


def check(name, ok):
    global passed, total
    total += 1
    passed += bool(ok)
    print(("PASS " if ok else "FAIL ") + name)


os.environ.pop("OLLAMA_HOST", None)
import tools
import rag_pipeline

check("tools: default address", tools.URL == "http://localhost:11434/api/chat")
check("rag_pipeline: default address", rag_pipeline.OLLAMA == "http://localhost:11434")

os.environ["OLLAMA_HOST"] = "http://host.docker.internal:11434/"
importlib.reload(tools)
importlib.reload(rag_pipeline)
check("tools: address from OLLAMA_HOST", tools.URL == "http://host.docker.internal:11434/api/chat")
check("rag_pipeline: address from OLLAMA_HOST (trailing slash removed)",
      rag_pipeline.OLLAMA == "http://host.docker.internal:11434")

for name in ("tools.py", "rag_pipeline.py"):
    text = open(name, encoding="utf-8").read()
    check(name + ": the default is the only 'localhost' left", text.count("localhost") == 1)

print(f"\n{passed}/{total} passed")