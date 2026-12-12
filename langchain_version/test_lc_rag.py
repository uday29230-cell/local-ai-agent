from langchain_core.embeddings import DeterministicFakeEmbedding
from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableLambda

import lc_rag

passed = 0
total = 0


def check(name, ok):
    global passed, total
    total += 1
    passed += bool(ok)
    print(("PASS " if ok else "FAIL ") + name)


emb = DeterministicFakeEmbedding(size=32)
texts = [
    "Cloud hosting: 12000\nTraining: 8000\nTools: 5000\nTotal: 25000",
    "Finish Day 31 notes\nReview PySpark job logs",
    "Team meeting on Monday about the migration",
]

chunks = lc_rag.chunk("First paragraph.\n\nSecond paragraph.", size=20)
check("chunk: two short paragraphs become two chunks", len(chunks) == 2)
check("chunk: no chunk is longer than the size", all(len(c) <= 20 for c in chunks))

store = lc_rag.build_store(texts, emb)
docs = store.similarity_search(texts[1], k=1)
check("store: the exact text is its own nearest chunk", docs[0].page_content == texts[1])
check("store: k is respected", len(store.similarity_search(texts[0], k=2)) == 2)

seen = []


def fake_model(prompt_value):
    seen.append(prompt_value.to_string())
    return AIMessage(content="fake answer")


ans, used = lc_rag.answer(texts[0], store, RunnableLambda(fake_model), k=1)
check("answer: returns the model's text as a string", ans == "fake answer")
check("answer: the retrieved text is in the prompt", texts[0] in seen[0])
check("answer: the question is in the prompt", "Question: " + texts[0] in seen[0])
check("answer: the instruction says to use only the retrieved text", "ONLY the retrieved text" in seen[0])
check("answer: returns the documents it used", len(used) == 1 and used[0].page_content == texts[0])

print(f"\n{passed}/{total} passed")
