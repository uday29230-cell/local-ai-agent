import math
import rag_pipeline

LABELS = ["Cloud hosting", "Training", "Tools"]
SHOULD_MATCH = ["learning", "courses", "education", "software", "servers",
                "infrastructure", "aws", "cloud", "hosting", "tooling"]
SHOULD_NOT = ["hiring", "travel", "salaries", "marketing", "rent",
              "snacks", "legal fees", "insurance"]


def cosine_distance(a, b):
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return 1 - dot / (na * nb)


label_vectors = {label: rag_pipeline.get_embedding(label) for label in LABELS}
rows = []
for group, words in (("MATCH", SHOULD_MATCH), ("NO MATCH", SHOULD_NOT)):
    for word in words:
        vec = rag_pipeline.get_embedding(word)
        best_label, best = min(((l, cosine_distance(vec, v)) for l, v in label_vectors.items()),
                               key=lambda p: p[1])
        rows.append((best, group, word, best_label))

rows.sort()
for best, group, word, label in rows:
    print(f"{best:.3f}  {group:8}  {word:16} -> {label}")