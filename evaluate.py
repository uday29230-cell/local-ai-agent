import re
import argparse
import contextlib
import io
import json
import os
import time
from collections import Counter
from datetime import datetime

import requests

from agent import run_goal
from tools import setup, MODEL
from hosted import DEFAULT_MODEL as GEMINI_DEFAULT
from eval_goals import GOALS
from eval_goals_heldout import GOALS as HELDOUT_GOALS
from eval_goals_fresh import GOALS as FRESH_GOALS
from eval_goals_fresh2 import GOALS as FRESH2_GOALS

RESULTS_DIR = "results"
HEALTH_URL = "http://localhost:11434/api/tags"

def run_label(model, backend, gemini_model):
    """Name of the setup being measured, used in result records and file names."""
    backend = (backend or "").strip().lower() or "ollama"
    if backend == "ollama":
        return model
    if backend == "gemini":
        return f"{model}+gemini:{gemini_model}"
    raise SystemExit(f"Unknown SUMMARY_BACKEND: {backend!r} (use 'gemini' or leave it unset)")


MODEL_LABEL = run_label(MODEL, os.environ.get("SUMMARY_BACKEND"),
                        os.environ.get("GEMINI_MODEL", GEMINI_DEFAULT))
if MODEL_LABEL != MODEL and not os.environ.get("GEMINI_API_KEY"):
    raise SystemExit("SUMMARY_BACKEND=gemini needs GEMINI_API_KEY set in this PowerShell window.")

# lines that end the final-answer part of the printed output
STOP_LINES = ("[Retry", "[Sentence check", "[Precise checks", "[Coverage check", "SOURCES", "[Added by code]")


def ollama_is_up():
    try:
        return requests.get(HEALTH_URL, timeout=5).status_code == 200
    except requests.exceptions.RequestException:
        return False


def wait_for_ollama(max_seconds=300):
    """Wait up to max_seconds for Ollama to answer. Returns True if it is up."""
    waited = 0
    while not ollama_is_up():
        if waited >= max_seconds:
            return False
        if waited == 0:
            print("   Ollama is not answering. Waiting for it to come back...")
        time.sleep(15)
        waited += 15
    return True


def extract_final(output):
    """Only the final answer: the lines after FINAL ANSWER, up to the first check or sources line."""
    lines = output.splitlines()
    for i, line in enumerate(lines):
        if line.startswith("FINAL ANSWER"):
            kept = []
            for l in lines[i + 1:]:
                if l.startswith(STOP_LINES):
                    break
                kept.append(l)
            return "\n".join(kept).strip()
    return output   # no FINAL ANSWER section (for example "Nothing to do"): grade the whole output


def meets(text, item):
    """item is 'a' or 'a|b' (either one is enough). A number must not sit inside a longer number."""
    for option in item.replace(",", "").split("|"):
        option = option.strip().lower()
        if option.isdigit():
            if re.search(r"(?<!\d)" + option + r"(?!\d)", text):
                return True
        elif option in text:
            return True
    return False


def grade(final, goal):
    text = final.lower().replace(",", "")          # so 25,000 counts as 25000
    missing = [m for m in goal["must_have"] if not meets(text, m)]
    banned = [b for b in goal["must_not"] if b.lower() in text]
    return (not missing and not banned), missing, banned


def was_warned(output, final):
    """Did the agent itself show a warning, a flag or a block?"""
    return ("INCOMPLETE (written by code" in final
            or "problem(s) remain" in output
            or "Sentence check (informational): FLAGGED" in output)


def classify(final, warned, passed):
    if passed:
        return "PASS"
    if "INCOMPLETE (written by code" in final:
        return "BLOCKED"                       # the agent refused: a safe failure
    return "FAIL_WARNED" if warned else "FAIL_SILENT"


def run_one(goal):
    buf = io.StringIO()
    start = time.time()
    crashed = None
    try:
        with contextlib.redirect_stdout(buf):
            run_goal(goal["goal"])
    except Exception as e:
        crashed = f"{type(e).__name__}: {e}"
    output = buf.getvalue()
    final = extract_final(output)
    passed, missing, banned = grade(final, goal)
    warned = was_warned(output, final)
    if "could not reach ollama" in output.lower():
        outcome = "NO_MODEL"                        # the model was unreachable: not a result
    elif crashed:
        outcome = "CRASH"
    else:
        outcome = classify(final, warned, passed)
    return {"id": goal["id"], "goal": goal["goal"], "model": MODEL_LABEL, "outcome": outcome,
            "missing": missing, "banned": banned, "warned": warned, "retried": "[Retry" in output,
            "seconds": round(time.time() - start), "crashed": crashed, "final": final, "output": output}


def summarize(path):
    all_records = [json.loads(line) for line in open(path, encoding="utf-8") if line.strip()]
    if not all_records:
        print("No records.")
        return
    goal_by_id = {g["id"]: g for g in GOALS + HELDOUT_GOALS + FRESH_GOALS + FRESH2_GOALS}
    for r in all_records:        # re-grade from the saved answers, using the current goal lists
        if r["outcome"] in ("PASS", "BLOCKED", "FAIL_WARNED", "FAIL_SILENT"):
            passed, r["missing"], r["banned"] = grade(r["final"], goal_by_id[r["id"]])
            r["outcome"] = classify(r["final"], r["warned"], passed)
    records = [r for r in all_records if r["outcome"] != "NO_MODEL"]     # only real results count
    skipped = len(all_records) - len(records)
    total = len(records)
    counts = Counter(r["outcome"] for r in records)
    shown_wrong = counts["FAIL_WARNED"] + counts["FAIL_SILENT"]
    print(f"\nModel: {all_records[0]['model']}   valid runs: {total}   goals: {len({r['id'] for r in records})}")
    if skipped:
        print(f"  ({skipped} runs ignored because Ollama was unreachable)")
    if not total:
        return
    for name in ("PASS", "BLOCKED", "FAIL_WARNED", "FAIL_SILENT", "CRASH"):
        print(f"  {name:<12} {counts[name]:>3}  ({counts[name] / total:.0%})")
    if shown_wrong:
        print(f"  Of the {shown_wrong} wrong answers that reached the reader, {counts['FAIL_SILENT']} "
              f"had no warning at all ({counts['FAIL_SILENT'] / shown_wrong:.0%}).")
    print(f"  Retries fired in {sum(r['retried'] for r in records)} runs.")
    print(f"  Total time: {sum(r['seconds'] for r in records) // 60} min\n")
    print(f"  {'id':>3}  {'pass':>5}  {'silent':>6}  goal")
    for gid in sorted({r["id"] for r in records}):
        rs = [r for r in records if r["id"] == gid]
        p = sum(r["outcome"] == "PASS" for r in rs)
        s = sum(r["outcome"] == "FAIL_SILENT" for r in rs)
        print(f"  {gid:>3}  {p}/{len(rs):<3}  {s:>6}  {rs[0]['goal'][:60]}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=3, help="runs per goal")
    ap.add_argument("--goalset", choices=["main", "heldout", "fresh", "fresh2"], default="main",
                    help="main = the 21 original goals, heldout = the 12 informal-wording goals, fresh = the 10 Day 51 goals")
    ap.add_argument("--ids", default="", help="comma-separated goal ids, e.g. 1,10,21 (default: all)")
    ap.add_argument("--summary", default="", help="just summarize an existing results file")
    args = ap.parse_args()

    if args.summary:
        summarize(args.summary)
        return

    goals = {"main": GOALS, "heldout": HELDOUT_GOALS, "fresh": FRESH_GOALS, "fresh2": FRESH2_GOALS}[args.goalset]
    if args.ids:
        wanted = {int(x) for x in args.ids.split(",")}
        goals = [g for g in goals if g["id"] in wanted]

    os.makedirs(RESULTS_DIR, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M")
    prefix = "" if args.goalset == "main" else args.goalset + "_"
    path = os.path.join(RESULTS_DIR, f"eval_{prefix}{MODEL_LABEL.replace(':', '-')}_{stamp}.jsonl")
    print(f"model: {MODEL_LABEL}   goals: {len(goals)}   runs each: {args.runs}   saving to: {path}")
    if not wait_for_ollama(60):
        print("Ollama is not running. Start it, then run this again.")
        return
    setup()

    for run in range(1, args.runs + 1):             # run 1 over all goals first, then run 2, ...
        for g in goals:
            rec = None
            for attempt in range(1, 4):             # if Ollama drops mid-run, wait and try this goal again
                if not wait_for_ollama():
                    print("Ollama did not come back within 5 minutes. Stopping. Finished runs are saved.")
                    summarize(path)
                    return
                rec = run_one(g)
                if rec["outcome"] != "NO_MODEL":
                    break
                print(f"   (attempt {attempt}: Ollama dropped during this goal)")
            rec["run"] = run
            with open(path, "a", encoding="utf-8") as f:   # saved after every run, so nothing is lost
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            print(f"run {run}  goal {g['id']:>3}  {rec['outcome']:<12} {rec['seconds']:>4}s  {g['goal'][:50]}")

    summarize(path)
    print(f"\nSaved: {path}")


if __name__ == "__main__":
    main()