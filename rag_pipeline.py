import os
OLLAMA = os.environ.get("OLLAMA_HOST", "http://localhost:11434").rstrip("/")
import requests
import chromadb
import re

client = chromadb.PersistentClient(path="./chroma_db")
collection = client.get_or_create_collection(name="knowledge_base")

DISTANCE_THRESHOLD = 400
GENERATION_MODEL = "llama3.2:3b"
EMBEDDING_MODEL = "nomic-embed-text"


def get_embedding(text):
    response = requests.post(
       OLLAMA + "/api/embeddings",
        json={"model": EMBEDDING_MODEL, "prompt": text},
        timeout=60
    )
    return response.json()["embedding"]


def chunk_by_paragraph(text, max_chunk_size=300):
    """Paragraph-based chunking — never blends two topics into one chunk."""
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    return [p for p in paragraphs if len(p) <= max_chunk_size]


def build_index_if_needed(source_file="knowledge_base.txt"):
    if collection.count() > 0:
        print(f"Collection already has {collection.count()} chunks — skipping rebuild.")
        return
    with open(source_file, "r", encoding="utf-8") as f:
        text = f.read()
    chunks = chunk_by_paragraph(text)
    for i, chunk in enumerate(chunks):
        embedding = get_embedding(chunk)
        collection.add(ids=[f"chunk_{i}"], embeddings=[embedding], documents=[chunk])
    print(f"Built and stored {len(chunks)} chunks in Chroma.")


def retrieve_top_chunk(query):
    query_embedding = get_embedding(query)
    results = collection.query(query_embeddings=[query_embedding], n_results=1)
    return results["distances"][0][0], results["documents"][0][0]


def generate_answer(query, chunk):
    rag_prompt = f"""Context: {chunk}

Based on the context above, answer this question: {query}"""
    response = requests.post(
        OLLAMA + "/api/chat",
        json={"model": GENERATION_MODEL, "messages": [{"role": "user", "content": rag_prompt}], "stream": False},
        timeout=120
    )
    return response.json()["message"]["content"]


def extract_suspicious_terms(answer):
    identifiers = re.findall(r'\b[a-z]+(?:_[a-z]+)+\b|\b[a-z]+[A-Z][a-zA-Z]*\b', answer)
    with_digits = re.findall(r'\b\w*\d\w*\b', answer)
    with_digits = [d for d in with_digits if not d.isdigit()]
    return set(identifiers + with_digits)


def check_grounding(answer, chunk):
    """Deterministic (non-LLM) check for fabricated specific terms."""
    suspicious_terms = extract_suspicious_terms(answer)
    chunk_lower = chunk.lower()
    unsupported = [term for term in suspicious_terms if term.lower() not in chunk_lower]

    if not suspicious_terms:
        return "NO_SPECIFIC_TERMS_TO_CHECK", []
    elif unsupported:
        return "FLAGGED", unsupported
    else:
        return "CLEAN", []


def ask(query):
    """The full pipeline: retrieve -> threshold check -> generate -> grounding check."""
    distance, chunk = retrieve_top_chunk(query)
    result = {
        "query": query,
        "distance": distance,
        "retrieved_chunk": chunk,
        "answer": None,
        "grounding_status": None,
        "unsupported_terms": []
    }

    if distance > DISTANCE_THRESHOLD:
        result["answer"] = "I don't have information about that in my documents."
        result["grounding_status"] = "NO_MATCH"
        return result

    answer = generate_answer(query, chunk)
    status, unsupported = check_grounding(answer, chunk)

    result["answer"] = answer
    result["grounding_status"] = status
    result["unsupported_terms"] = unsupported
    return result


def print_result(result):
    print(f"\nQuery: {result['query']}")
    print(f"Distance: {result['distance']:.2f}")
    print(f"Answer: {result['answer']}")
    print(f"[Grounding: {result['grounding_status']}]")
    if result["unsupported_terms"]:
        print(f"[Unsupported terms: {result['unsupported_terms']}]")


# --- Run ---
if __name__ == "__main__":
    build_index_if_needed()

    test_queries = [
        "What is PySpark used for?",
        "How does Airflow handle task dependencies?",
        "What is AWS Glue?",
        "What's the weather like today?",
    ]

    for q in test_queries:
        result = ask(q)
        print_result(result)