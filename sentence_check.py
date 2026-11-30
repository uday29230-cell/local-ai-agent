import re

# Common filler words that carry no factual content. Tunable.
STOPWORDS = {
    "the", "and", "for", "are", "was", "were", "has", "have", "had", "with", "that", "this",
    "these", "those", "from", "into", "than", "then", "them", "they", "their", "there", "here",
    "what", "which", "who", "when", "where", "why", "how", "can", "could", "would", "should",
    "will", "may", "might", "must", "not", "but", "its", "also", "such", "some", "any", "all",
    "each", "both", "more", "most", "other", "about", "over", "under", "between", "across",
    "while", "just", "like", "very", "commonly", "various", "including", "include", "includes",
    "used", "use", "uses", "using", "helps", "help", "allows", "allow", "you", "your", "been",
    "being", "does", "did", "doing", "one", "two", "per", "via", "rather","looks", "seems", "following", "contains", "file", "files",
}


def stem(word):
    """Crude stemming so 'tasks'/'task' match. Identifiers like depends_on_past are kept whole."""
    if "_" in word:
        return word
    if len(word) > 3 and word.endswith("s"):
        word = word[:-1]
    return word[:5]

def content_words(text):
    """Unique meaningful words, in order of first appearance."""
    seen = []
    for w in re.findall(r"[a-zA-Z][a-zA-Z0-9_]*", text.lower()):
        if len(w) >= 3 and w not in STOPWORDS and w not in seen:
            seen.append(w)
    return seen


def split_sentences(text):
    parts = re.split(r"(?<=[.!?])\s+|\n+", text)
    return [p.strip() for p in parts if p.strip()]


def grounding_report(answer, evidence_text, question="", threshold=0.5, min_words=4):
    """
    Returns (status, flagged_sentences).
    status: OK, FLAGGED, TOO_SHORT_TO_CHECK, or SKIPPED_NO_EVIDENCE.
    The question counts as allowed text, because echoing the user's words is not fabrication.
    """
    if not evidence_text.strip():
        return "SKIPPED_NO_EVIDENCE", []   # nothing to check against, e.g. a general-knowledge answer

    allowed = {stem(w) for w in content_words(evidence_text + " " + question)}
    checked = 0
    flagged = []

    for sentence in split_sentences(answer):
        if sentence.endswith(":"):
            continue   # a lead-in to a list makes no factual claim by itself
        words = content_words(sentence)
        if len(words) < min_words:
            continue
        checked += 1
        missing = [w for w in words if stem(w) not in allowed]
        support = 1 - len(missing) / len(words)
        if support < threshold:
            flagged.append((sentence, round(support, 2), missing))

    if checked == 0:
        return "TOO_SHORT_TO_CHECK", []
    return ("FLAGGED" if flagged else "OK"), flagged


# --- Offline tests: known good and known bad answers from earlier days ---
if __name__ == "__main__":
    PYSPARK = ("PySpark is a Python API for Apache Spark, used for large-scale distributed data "
               "processing. It allows operations on massive datasets to be parallelized across a "
               "cluster of machines rather than a single computer.")
    AIRFLOW = ("Airflow uses DAGs, or Directed Acyclic Graphs, to define workflows as a series of "
               "tasks with dependencies. Each task runs only after its upstream dependencies have "
               "completed successfully, and failed tasks can be configured to retry automatically.")
    BUDGET = "Cloud hosting: 12000 | Training: 8000 | Tools: 5000 | Total: 25000"

    cases = [
        ("1. Faithful PySpark answer", "OK",
         "PySpark is a Python API for Apache Spark, used for large-scale distributed data processing. "
         "It allows operations on massive datasets to be parallelized across a cluster of machines "
         "rather than a single computer.", PYSPARK, ""),
        ("2. PySpark + invented sentence (Day 31)", "FLAGGED",
         "PySpark is a Python API for Apache Spark, used for large-scale distributed data processing. "
         "PySpark is used for various applications, including data integration, data transformation, "
         "data analysis, machine learning, and data warehousing.", PYSPARK, ""),
        ("3. Fabricated Airflow answer (Day 23-25)", "FLAGGED",
         "Airflow handles task dependencies by using a Directed Acyclic Graph (DAG) data structure. "
         "In a DAG, each task is represented as a node, and the dependencies between tasks are "
         "represented as edges. Task dependencies are specified using the depends_on_past parameter, "
         "which indicates whether the task depends on the previous run. Airflow also provides "
         "cascading, parallel execution, and several retry policies such as exponential backoff.",
         AIRFLOW, ""),
        ("4. Budget answer (uses the question's words)", "OK",
         "The total amount in budget.txt is $25,000.", BUDGET,
         "What is AWS Glue, and what is the total in budget.txt?"),
        ("5. General knowledge, no tool evidence", "SKIPPED_NO_EVIDENCE",
         "The capital of France is Paris.", "", "What is the capital of France?"),
        ("6. List lead-in sentence (todo.txt)", "OK",
         "It looks like your todo.txt file contains the following tasks:\n"
         "1. Finish Day 29 notes\n2. Review PySpark job logs\n3. Book dentist appointment",
         "1. Finish Day 29 notes | 2. Review PySpark job logs | 3. Book dentist appointment |",
         "What is in todo.txt?"),
    ]

    for name, expected, answer, evidence, question in cases:
        status, flagged = grounding_report(answer, evidence, question)
        mark = "✅" if status == expected else "❌"
        print(f"\n{mark} {name}")
        print(f"   expected: {expected} | got: {status}")
        for sentence, support, missing in flagged:
            print(f"   flagged ({support:.0%} supported): {sentence[:70]}...")
            print(f"      words not in the source: {missing}")
