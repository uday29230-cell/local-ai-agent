import os
import requests
from rag_pipeline import retrieve_top_chunk, check_grounding, build_index_if_needed, DISTANCE_THRESHOLD
from sentence_check import grounding_report

URL = os.environ.get("OLLAMA_HOST", "http://localhost:11434").rstrip("/") + "/api/chat"
#MODEL = "llama3.2:3b"
MODEL = os.environ.get("AGENT_MODEL", "llama3.2:3b")
MAX_STEPS = 5
MAX_FILE_CHARS = 2000

WORKSPACE = os.path.abspath("workspace")


# --- Setup ---
def setup():
    os.makedirs(WORKSPACE, exist_ok=True)
    samples = {
        "todo.txt": "1. Finish Day 31 notes\n2. Review PySpark job logs\n3. Book dentist appointment\n",
        "meeting_notes.txt": "Team sync: discussed migration timeline.\nAction: share test results by Friday.\n",
        "budget.txt": "Cloud hosting: 12000\nTraining: 8000\nTools: 5000\nTotal: 25000\n",
    }
    for name, content in samples.items():
        path = os.path.join(WORKSPACE, name)
        if not os.path.exists(path):
            with open(path, "w", encoding="utf-8") as f:
                f.write(content)
    build_index_if_needed()  # builds the Chroma knowledge base only if it is empty


# --- Boundary ---
def safe_path(filename):
    if not filename:
        return None
    try:
        full = os.path.abspath(os.path.join(WORKSPACE, str(filename)))
        if os.path.commonpath([full, WORKSPACE]) != WORKSPACE or full == WORKSPACE:
            return None
        return full
    except ValueError:
        return None


# --- Tools ---
def search_documents(query):
    distance, chunk = retrieve_top_chunk(query)
    if distance > DISTANCE_THRESHOLD:
        return "No relevant information was found in the knowledge base for this query."
    return chunk


def list_files():
    names = sorted(n for n in os.listdir(WORKSPACE) if os.path.isfile(os.path.join(WORKSPACE, n)))
    return ", ".join(names) if names else "(workspace is empty)"


def read_file(filename):
    path = safe_path(filename)
    if path is None:
        return "Error: access denied. Files outside the workspace cannot be read."
    if not os.path.isfile(path):
        return f"Error: file '{filename}' not found. Available files: {list_files()}"
    with open(path, "r", encoding="utf-8") as f:
        return f.read(MAX_FILE_CHARS)


TOOL_FUNCTIONS = {"search_documents": search_documents, "list_files": list_files, "read_file": read_file}

tools = [
    {
        "type": "function",
        "function": {
            "name": "search_documents",
            "description": "Search the knowledge base of technical notes (topics such as Docker, Airflow, PySpark, AWS Glue, embeddings). Use for questions about those concepts. Returns the most relevant passage.",
            "parameters": {
                "type": "object",
                "properties": {"query": {"type": "string", "description": "What to look up, in plain words"}},
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_files",
            "description": "List the names of the user's personal files in the workspace folder",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Read one of the user's personal files from the workspace folder",
            "parameters": {
                "type": "object",
                "properties": {"filename": {"type": "string", "description": "Name of the file, e.g. todo.txt"}},
                "required": ["filename"],
            },
        },
    },
]


# --- Guards ---
def is_grounded(name, args, context_text):
    if name == "read_file":
        return str(args.get("filename", "")).lower() in context_text.lower()
    return True  # search queries are free text, nothing to match against


def run_tool(name, args):
    func = TOOL_FUNCTIONS.get(name)
    if func is None:
        return f"Error: unknown tool '{name}'"
    try:
        return str(func(**args))
    except TypeError:
        return (f"Error: '{name}' was called with arguments it does not accept. "
                "If an earlier tool result already answers the question, answer the user now.")
    except Exception as e:
        return f"Error running {name}: {e}"
    
SYSTEM_PROMPT = (
    "You have three tools. search_documents looks up technical concepts in a knowledge base. "
    "list_files and read_file work with the user's personal files. Use a tool only when the "
    "question needs one. For general knowledge questions, answer directly without any tool. "
    "If you do not know a filename, call list_files first. Base your answer only on what the "
    "tools return.If a tool says nothing relevant was found and no earlier tool result answers the question, say you don't have that information."
    )


def ask(question):
    print(f"\n{'=' * 60}")
    print(f"Question: {question}")
    print("=" * 60)

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": question},
    ]
    context_text = question   # what read_file filenames may come from
    tool_text = ""            # everything the tools actually returned
    malformed_retries = 0
    good_passages = []        # successful search results for this question

    for step in range(1, MAX_STEPS + 1):
        try:
            response = requests.post(
                URL,
                json={"model": MODEL, "messages": messages, "tools": tools, "stream": False},
                timeout=120,
            )
            reply = response.json()["message"]
        except requests.exceptions.RequestException as e:
            print(f"\nStopped: could not reach Ollama ({type(e).__name__}). Is it running or updating?")
            return

        tool_calls = reply.get("tool_calls")

        if not tool_calls:
            content = reply["content"].strip()
            if '{"name"' in content and malformed_retries < 2:
                malformed_retries += 1
                print(f"  [Retry] Model wrote a tool call as plain text ({malformed_retries}/2). Asking again.")
                continue
            print(f"\nFinal answer: {reply['content']}")
            if tool_text:
                term_status, unsupported = check_grounding(reply["content"], tool_text)
                print(f"[Term check: {term_status}]")
                if unsupported:
                    print(f"[Unsupported terms: {unsupported}]")
                sent_status, flagged = grounding_report(reply["content"], tool_text, question)
                print(f"[Sentence check: {sent_status}]")
                for sentence, support, missing in flagged:
                    print(f"   ({support:.0%} supported) {sentence[:80]}...")
                    print(f"      not in the sources: {missing}")
            return

        messages.append(reply)

        for call in tool_calls:
            name = call["function"]["name"]
            args = call["function"]["arguments"]

            if not is_grounded(name, args, context_text):
                result = (
                    "Error: that filename was not mentioned by the user and has not appeared "
                    "in any earlier result. Call list_files to see which files exist, then try again."
                )
                status = "REJECTED"
            else:
                result = run_tool(name, args)
                if name == "search_documents":
                    if result.startswith("No relevant information"):
                        if good_passages:
                            result = ("No additional passage was found. Use the passage you already "
                                      "retrieved: " + good_passages[0])
                    elif result in good_passages:
                        result = ("You already retrieved this passage: " + result +
                                  " Answer the question with it now. Do not search again.")
                    else:
                        good_passages.append(result)
                context_text += " " + result
                if not result.startswith(("No relevant information", "Error")):
                    tool_text += " " + result
                status = "ran"

            preview = result.replace("\n", " | ")[:90]
            print(f"  Step {step}: {name}({args}) [{status}] -> {preview}")
            messages.append({"role": "tool", "tool_name": name, "content": result})

    print("\nStopped: hit MAX_STEPS without a final answer.")


# --- Run ---
if __name__ == "__main__":
    setup()

    ask("What is PySpark used for?")                                       # search_documents
    ask("What is in todo.txt?")                                            # read_file
    ask("What is AWS Glue, and what is the total in budget.txt?")          # search_documents AND read_file
    ask("What is the weather like today?")                                 # no match anywhere
    ask("What is the capital of France?")                                  # no tool
