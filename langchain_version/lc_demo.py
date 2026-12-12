import os
import time

from langchain_ollama import ChatOllama, OllamaEmbeddings

import lc_rag

WORKSPACE = os.path.join("..", "workspace")
texts = []
for name in sorted(os.listdir(WORKSPACE)):
    with open(os.path.join(WORKSPACE, name), encoding="utf-8") as f:
        texts.append(f"{name}:\n{f.read().strip()}")

store = lc_rag.build_store(texts, OllamaEmbeddings(model="nomic-embed-text"))
llm = ChatOllama(model="llama3.2:3b", temperature=0)

QUESTIONS = [
    "What is the total budget?",
    "Which budget line is the lowest?",
    "How much was set aside for hiring?",
    "What is the most important task on my todo list?",
]

for q in QUESTIONS:
    start = time.time()
    text, docs = lc_rag.answer(q, store, llm, k=2)
    read = [d.page_content.splitlines()[0] for d in docs]
    print(f"\nQ: {q}\nA: {text}\n   read: {read}   ({time.time() - start:.0f}s)")