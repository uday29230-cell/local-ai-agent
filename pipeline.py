import json
import re
import requests
from tools import URL, MODEL, MAX_STEPS, tools, run_tool, is_grounded, SYSTEM_PROMPT, setup, list_files
from sentence_check import grounding_report

MAX_PLAN_STEPS = 4


def chat(messages, use_tools=False, json_mode=False):
    payload = {"model": MODEL, "messages": messages, "stream": False}
    if use_tools:
        payload["tools"] = tools
    if json_mode:
        payload["format"] = "json"
    response = requests.post(URL, json=payload, timeout=120)
    try:
        data = response.json()
    except ValueError:
        raise requests.exceptions.RequestException("Ollama sent a reply that is not JSON: " + response.text[:100])
    if not isinstance(data, dict) or "message" not in data:
        detail = data.get("error") if isinstance(data, dict) else None
        raise requests.exceptions.RequestException("Ollama sent a reply with no message: " + str(detail or data)[:100])
    return data["message"]


# --- Facts established by code ---
def check_named_files(goal):
    """Which files does the goal name, and which of those are not in the workspace?"""
    existing = set(list_files().split(", "))
    named = list(dict.fromkeys(re.findall(r"[\w.-]+\.(?:txt|csv|md|json)\b", goal)))
    return named, [f for f in named if f not in existing]


# --- 1. Plan ---
PLAN_PROMPT = (
    "Break the user's goal into at most 4 short, concrete steps. Each step must be doable with "
    "these abilities only: look up technical notes (Docker, Airflow, PySpark, AWS Glue, embeddings), "
    "list the user's files, or read one of the user's files. Do not add steps that are not needed. "
    'Reply with only JSON in this form: {"steps": ["first step", "second step"]}'
)

KB_TOPICS = ("docker", "airflow", "pyspark", "glue", "embedding", "spark")
PLAN_VERBS = ("read", "look", "list", "search", "find")

# Plain-word names for files. Kept as phrases, not single common words, so a question about
# Airflow "tasks" does not count as a mention of todo.txt.
EXTRA_ALIASES = {
    "todo.txt": ["to-do", "to do", "task list", "my tasks"],
    "meeting_notes.txt": ["meeting", "meetings"],
}

def file_mentioned(filename, text_low):
    """Does the text refer to this file: by file name, by name without the extension, or by an alias?"""
    stem = filename.rsplit(".", 1)[0].lower()
    names = {filename.lower(), stem, stem.replace("_", " ")}
    names.update(EXTRA_ALIASES.get(filename.lower(), []))
    return any(re.search(r"\b" + re.escape(n) + r"(?:s|es|ed|ing)?\b", text_low) for n in names)

KB_GOAL_DISTANCE = 370.0   # from the Day 50 distance check: KB goals <= 331, unnamed file goals >= 403

def goal_matches_kb(goal, retrieve=None, limit=KB_GOAL_DISTANCE):
    """True if the goal itself is close to something in the knowledge base."""
    try:
        if retrieve is None:
            from rag_pipeline import retrieve_top_chunk as retrieve
        distance, _chunk = retrieve(goal)
        return distance < limit
    except Exception:
        return False   # cannot tell, so do not treat it as a knowledge-base question
    
def filter_plan(steps, goal, kb_match=False):
    """Keep real lookups and file reads.
    - If the goal names a workspace file (name, name without extension, or alias), only reads
      of the named files are kept: trust the goal, not the planner.
    - If the goal names no file, reads are kept unless the goal is a knowledge-base
      question (kb_match True): trust the planner."""
    goal_low = goal.lower()
    existing = [f.lower() for f in list_files().split(", ")]
    goal_names_any = any(file_mentioned(f, goal_low) for f in existing)
    kept = []
    for s in steps:
        low = s.lower()
        if not low.startswith(PLAN_VERBS):
            continue
        names_file = any(f in low for f in existing)
        this_file_named = any(f in low and file_mentioned(f, goal_low) for f in existing)
        file_ok = this_file_named if goal_names_any else not kb_match
        topic_ok = any(t in low and t in goal_low for t in KB_TOPICS)
        if low.startswith("list"):
            kept.append(s)
        elif names_file:
            # a step naming a file must be a read of that file, never a knowledge-base lookup
            if file_ok and low.startswith("read"):
                kept.append(s)
        elif topic_ok:
            kept.append(s)
    return kept

def make_plan(goal):
    for attempt in range(1, 3):
        try:
            reply = chat(
                [{"role": "system", "content": PLAN_PROMPT +
                  f" The user's files are exactly: {list_files()}. Use these exact filenames. "
                  "Use as few steps as possible: if one lookup or one file read answers part of the goal, "
                  "that is one step. Every step must be a lookup or a file read, never opening an "
                  "editor, comparing, understanding, or deciding."},
                 {"role": "user", "content": goal}],
                json_mode=True,
            )
            steps = json.loads(reply["content"]).get("steps", [])
            steps = [s.strip() for s in steps if isinstance(s, str) and s.strip()]
            steps = list(dict.fromkeys(steps))   # drop repeated steps, keep order
            raw_steps = steps
            steps = filter_plan(steps, goal, kb_match=goal_matches_kb(goal))
            if raw_steps and not steps:
                print(f"  [debug] filter removed every step from: {raw_steps}")
            if steps:
                return steps[:MAX_PLAN_STEPS], "model plan"
        except (json.JSONDecodeError, AttributeError, requests.exceptions.RequestException):
            pass
    return [goal], "fallback: whole goal as one step"


# --- 2. Execute one step (same loop and guards as Day 31). No earlier answers are passed in. ---
def run_step(step):
    user_text = step
    messages = [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": user_text}]
    context_text = user_text
    tool_text = ""   # raw tool output only
    tools_used, errors, malformed, good_passages = [], 0, 0, []

    def result_dict(status, answer, grounding="n/a", flagged=None):
        return {"status": status, "answer": answer, "tools": tools_used, "errors": errors,
                "grounding": grounding, "flagged": flagged or [], "evidence": tool_text}

    for _ in range(MAX_STEPS):
        try:
            reply = chat(messages, use_tools=True)
        except requests.exceptions.RequestException as e:
            return result_dict("FAILED", f"Could not reach Ollama ({type(e).__name__}).")

        calls = reply.get("tool_calls")
        if not calls:
            content = reply["content"].strip()
            if '{"name"' in content and malformed < 2:
                malformed += 1
                continue
            if not content:
                return result_dict("FAILED", "The model returned an empty reply.")

            # grounding, flagged = "n/a", []
            # if tool_text.strip():
            #     g_status, flagged = grounding_report(content, tool_text, step)
            #     grounding = {"OK": "OK", "FLAGGED": "FLAGGED"}.get(g_status, "UNCHECKED")
            grounding, flagged = "n/a", []
            if tool_text.strip():
                g_status, flagged = grounding_report(content, tool_text, step)
                grounding = {"OK": "OK", "FLAGGED": "FLAGGED"}.get(g_status, "UNCHECKED")
                n_status, n_problems = check_numbers_and_symbols(content, tool_text, step)
                for kind, value in n_problems:
                    flagged.append((f"{kind}: {value}", None, [value]))
                if n_problems:
                    grounding = "FLAGGED"
            if errors:
                status = "DONE_WITH_ERRORS"
            elif not tool_text.strip():
                status = "DONE_NO_SOURCES"
            elif grounding != "OK":
                status = "DONE_UNVERIFIED"
            else:
                status = "DONE"
            return result_dict(status, content, grounding, flagged)

        messages.append(reply)
        for call in calls:
            name, args = call["function"]["name"], call["function"]["arguments"]
            if not is_grounded(name, args, context_text):
                result = ("Error: that filename was not mentioned by the user and has not appeared "
                          "in any earlier result. Call list_files to see which files exist, then try again.")
            else:
                result = run_tool(name, args)
                raw_result = result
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
                if not raw_result.startswith(("No relevant information", "Error")) and raw_result not in tool_text:
                    tool_text += " " + raw_result
            tools_used.append(name)
            if result.startswith("Error"):
                errors += 1
            print(f"    tool {name}({args}) -> {result.replace(chr(10), ' | ')[:80]}")
            messages.append({"role": "tool", "tool_name": name, "content": result})

    return result_dict("FAILED", "No final answer within the step limit.")


# --- 3. Report, built by code ---
def print_report(results):
    print("\n" + "=" * 70)
    print("STEP REPORT (built by code, not by the model)")
    print("=" * 70)
    for i, r in enumerate(results, 1):
        tools_text = ", ".join(r["tools"]) if r["tools"] else "none"
        print(f" {i}. {r['status']:<17} tools: {tools_text:<28} errors: {r['errors']}  check: {r['grounding']}")
        print(f"      {r['step'][:80]}")
        # for sentence, support, missing in r["flagged"]:
        #     print(f"      ! ({support:.0%} supported) {sentence[:70]}...")
        for sentence, support, missing in r["flagged"]:
            if support is None:
                print(f"      ! number/symbol check: {sentence}")
            else:
                print(f"      ! ({support:.0%} supported) {sentence[:70]}...")


NEGATIVE_PHRASES = ("not exist", "n't exist", "not found", "cannot find", "can't find",
                    "no such file", "missing")


def check_file_claims(answer):
    """Flag any sentence that says an EXISTING file is missing. Pure code, no model."""
    existing = [f.lower() for f in list_files().split(", ")]
    problems = []
    for sentence in re.split(r"(?<=[.!?])\s+|\n+", answer):
        low = sentence.lower()
        if any(p in low for p in NEGATIVE_PHRASES):
            wrong = [f for f in existing if f in low]
            if wrong:
                problems.append((sentence.strip(), wrong))
    return problems

CURRENCY = "$€£₹"
NUMBER = re.compile(r"\d+(?:,\d{3})*(?:\.\d+)?")


def normalize(num):
    return num.replace(",", "")          # so 25,000 and 25000 match


def numbers_in(text):
    return {normalize(n) for n in NUMBER.findall(text)}


def check_numbers_and_symbols(answer, evidence_text, question=""):
    """Flag numbers and currency symbols in the answer that appear nowhere in the sources or the question."""
    allowed_text = evidence_text + " " + question
    allowed_numbers = numbers_in(allowed_text)

    # "1." at the start of a line is list formatting, not a claim
    cleaned = re.sub(r"(?m)^\s*\d+[.)]\s+", "", answer)

    problems = []
    for symbol in CURRENCY:
        if symbol in cleaned and symbol not in allowed_text:
            problems.append(("currency symbol", symbol))

    found = list(dict.fromkeys(normalize(n) for n in NUMBER.findall(cleaned)))
    for n in found:
        if n not in allowed_numbers:
            problems.append(("number", n))

    if not found and not any(s in cleaned for s in CURRENCY):
        return "NO_NUMBERS_OR_SYMBOLS", []
    return ("FLAGGED" if problems else "OK"), problems

DENIAL_PHRASES = ("no information", "unable to see", "does not contain", "not in the retrieved",
                  "no relevant", "i don't have", "cannot find", "nothing in the")


def check_denial(answer, evidence_text):
    """Flag an answer that says there is no information even though tools returned text."""
    low = answer.lower()
    if evidence_text.strip() and any(p in low for p in DENIAL_PHRASES):
        return True
    return False

def check_list_coverage(answer, evidence_text):
    """If the sources contain a numbered list, flag list items the answer leaves out."""
    items = re.findall(r"(?m)^\s*\d+[.)]\s+(.+?)\s*$", evidence_text)
    if not items:
        return "NO_LIST_IN_SOURCES", []
    low = answer.lower()
    missing = [i for i in items if i.lower() not in low]
    return ("FLAGGED" if missing else "OK"), missing

SUPERLATIVE_MIN = re.compile(r"\b(smallest|lowest|cheapest|minimum|fewest|the least)\b", re.I)
SUPERLATIVE_MAX = re.compile(r"\b(biggest|largest|highest|maximum|greatest|the most)\b", re.I)
LABELLED_NUMBER = re.compile(r"^\s*([A-Za-z][A-Za-z &/_-]*?):\s*\$?(\d[\d,]*(?:\.\d+)?)\s*$")


def labelled_numbers(evidence_text):
    """Lines like 'Tools: 5000' from the sources, without any total line."""
    if isinstance(evidence_text, (list, tuple)):
        evidence_text = "\n".join(evidence_text)
    lines = []
    for piece in re.split(r"[\n|]+", evidence_text):
        m = LABELLED_NUMBER.match(piece)
        if not m:
            continue
        label, raw = m.group(1).strip(), m.group(2)
        if "total" in label.lower():
            continue
        lines.append((label, raw, float(raw.replace(",", ""))))
    return lines


def check_superlative(answer, goal, evidence_text):
    """If the goal asks for the smallest or the biggest line, check the answer against the sources.
    Returns a list of (name, fact) problems: empty if the check does not apply or the answer is right."""
    wants_min = bool(SUPERLATIVE_MIN.search(goal))
    wants_max = bool(SUPERLATIVE_MAX.search(goal))
    if wants_min == wants_max:          # neither word, or both
        return []
    lines = labelled_numbers(evidence_text)
    if len(lines) < 2:
        return []
    target = min(v for _, _, v in lines) if wants_min else max(v for _, _, v in lines)
    right = [(label, raw) for label, raw, v in lines if v == target]
    answer_low = answer.lower()
    answer_numbers = numbers_in(answer)
    for label, raw in right:
        if label.lower() in answer_low or normalize(raw) in answer_numbers:
            return []
    kind = "smallest" if wants_min else "biggest"
    names = " and ".join(f"{label}: {raw}" for label, raw in right)
    return [("superlative", f"the goal asks for the {kind} line; in the retrieved text that is {names}, "
                            f"but the answer does not give it")] 

# --- 4. Synthesize from raw tool output only, never from the model's step answers ---
def check_goal_coverage(goal, evidence_text):
    """Flag things the goal asks about that the retrieved text does not cover. Pure code, no model.
    1. an existing workspace file the goal names (by file name or plain name) whose content was never retrieved
    2. a knowledge-base topic the goal names that never appears in the retrieved text"""
    goal_low = goal.lower()
    evidence_flat = " ".join(evidence_text.split())
    evidence_low = evidence_flat.lower()
    gaps = []

    for f in list_files().split(", "):
        if not file_mentioned(f, goal_low):
            continue 
        content = run_tool("read_file", {"filename": f})
        if content.startswith("Error"):
            continue
        if " ".join(content.split()) not in evidence_flat:
            gaps.append(f"the goal mentions {f}, but its content was never retrieved")

    matched = [t for t in KB_TOPICS if t in goal_low]
    matched = [t for t in matched if not any(t != o and t in o for o in matched)]  # "spark" is covered by "pyspark"
    for t in matched:
        if t not in evidence_low:
            gaps.append(f"the goal mentions {t}, but the retrieved text never mentions it")

    return ("FLAGGED" if gaps else "OK"), gaps

def synthesize(goal, results, missing=()):
    evidence_parts = []
    for r in results:
        ev = r["evidence"].strip()
        if ev and ev not in evidence_parts:
            evidence_parts.append(ev)
    if not evidence_parts:
        return None

    prompt = (f"Goal: {goal}\n\nUsing ONLY the retrieved text below, write a short answer to the goal. "
              f"Use only wording and numbers that appear in that text, and do not add currency symbols or units. "
              f"If the text contains a list, copy each item exactly as written. "
              f"Do not mention steps.\n\nRetrieved text:\n" + "\n---\n".join(evidence_parts))
    try:
        answer = chat([{"role": "user", "content": prompt}])["content"].strip()
    except requests.exceptions.RequestException as e:
        return f"(could not reach Ollama: {type(e).__name__})"

    all_evidence = " ".join(evidence_parts)

    status, flagged = grounding_report(answer, all_evidence, goal)
    note = f"\n[Sentence check on this summary: {status}]"
    for sentence, support, missing_words in flagged:
        note += f"\n   ({support:.0%} supported) {sentence[:80]}...\n      not in the sources: {missing_words}"

    num_status, num_problems = check_numbers_and_symbols(answer, all_evidence, goal)
    note += f"\n[Number check: {num_status}]"
    for kind, value in num_problems:
        note += f"\n   flagged {kind}: {value}"

    claims = check_file_claims(answer)
    if claims:
        for sentence, wrong in claims:
            note += f"\n[File claim check: FLAGGED] says an existing file is missing ({', '.join(wrong)}): {sentence[:80]}..."
    else:
        note += "\n[File claim check: OK]"
    if check_denial(answer, all_evidence):
        note += "\n[Denial check: FLAGGED] the answer says nothing was found, but the tools did return text. See SOURCES below."
    else:
        note += "\n[Denial check: OK]"
    cov_status, cov_missing = check_list_coverage(answer, "\n".join(evidence_parts))
    note += f"\n[List coverage check: {cov_status}]"
    for item in cov_missing:
        note += f"\n   missing from the answer: {item}"
    return answer + note

def run_goal(goal):
    print(f"\n{'#' * 70}\nGOAL: {goal}\n{'#' * 70}")

    named, missing = check_named_files(goal)
    if missing:
        print(f"Pre-check (done by code): not in the workspace: {', '.join(missing)}")
        print(f"Files that do exist: {list_files()}")
        if len(missing) == len(named):
            print("\nNothing to do: every file named in the goal is missing.")
            return

    steps, how = make_plan(goal)
    print(f"Plan ({how}):")
    for i, s in enumerate(steps, 1):
        print(f"  {i}. {s}")

    results = []
    for i, step in enumerate(steps, 1):
        print(f"\n--- Step {i}/{len(steps)}: {step}")
        r = run_step(step)
        r["step"] = step
        results.append(r)
        print(f"    result: {r['answer'][:200]}")

    print_report(results)
    summary = synthesize(goal, results, missing)
    print("\nFINAL ANSWER (written by the model from the raw tool output):")
    print(summary if summary else "Nothing was retrieved, so there is nothing to summarize.")

    sources = []
    for r in results:
        ev = r["evidence"].strip()
        if ev and ev not in sources:
            sources.append(ev)
    if sources:
        print("\nSOURCES (raw tool output, printed by code):")
        for s in sources:
            print("  " + s.replace("\n", "\n  "))

    if missing:
        print(f"[Added by code] Not found in the workspace: {', '.join(missing)}")

if __name__ == "__main__":
    setup()
    run_goal("Check my budget file and my todo list, then tell me what is left to do.")
    run_goal("Explain what AWS Glue is and what PySpark is.")
    run_goal("Read the file plans.txt and summarize it.")                    # file missing: stopped by the pre-check
    run_goal("Read budget.txt and plans.txt and tell me the total.")         # one file exists, one does not
