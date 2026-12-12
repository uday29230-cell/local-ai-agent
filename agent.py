# import requests
import os
import requests
from hosted import gemini_chat
from tools import setup, list_files
from sentence_check import grounding_report
from pipeline import (chat, check_named_files, make_plan, run_step, print_report,
                    check_numbers_and_symbols, check_file_claims, check_denial,
                    check_list_coverage, check_goal_coverage, check_superlative)

MAX_SUMMARY_RETRIES = 1


# def model_call(messages):
#     """The real model call. Tests replace this with a fake."""
#     return chat(messages)["content"].strip()

def model_call(messages):
    """The summary model call. SUMMARY_BACKEND=gemini uses the hosted model; the default is local Ollama.
    Tests replace this with a fake."""
    backend = os.environ.get("SUMMARY_BACKEND", "").strip().lower()
    if backend == "gemini":
        return gemini_chat(messages).strip()
    if backend not in ("", "ollama"):
        raise ValueError(f"Unknown SUMMARY_BACKEND: {backend!r} (use 'gemini' or leave it unset)")
    return chat(messages)["content"].strip()


def build_prompt(goal, evidence_parts):
    return (f"Goal: {goal}\n\nUsing ONLY the retrieved text below, write a short answer to the goal. "
            f"Use only wording and numbers that appear in that text, and do not add currency symbols or units. "
            f"If the text contains a list, copy each item exactly as written. "
            f"Do not mention steps.\n\nRetrieved text:\n" + "\n---\n".join(evidence_parts))


def find_problems(answer, goal, evidence_parts):
    """Run the precise checks. Returns a list of (check_name, plain-English fact for the retry)."""
    all_evidence = " ".join(evidence_parts)
    problems = []

    _, num_problems = check_numbers_and_symbols(answer, all_evidence, goal)
    for kind, value in num_problems:
        problems.append(("number", f"Your answer contains the {kind} '{value}', which does not appear "
                                   f"in the retrieved text. Use only numbers and symbols that appear in it."))

    problems.extend(check_superlative(answer, goal, evidence_parts))

    _, cov_missing = check_list_coverage(answer, "\n".join(evidence_parts))
    if cov_missing:
        problems.append(("coverage", "Your answer left out these items from the retrieved list: "
                                     + "; ".join(cov_missing) + ". Include every item exactly as written."))

    for sentence, wrong in check_file_claims(answer):
        problems.append(("file claim", f"Your answer says {', '.join(wrong)} does not exist, "
                                       f"but it does exist. Do not say that."))

    if check_denial(answer, all_evidence):
        problems.append(("denial", "Your answer says nothing was found, but text was retrieved. "
                                   "Answer using the retrieved text."))
    return problems


def check_report(answer, goal, evidence_parts, problems):
    status, flagged = grounding_report(answer, " ".join(evidence_parts), goal)
    lines = [f"[Sentence check (informational): {status}]"]
    for sentence, support, missing_words in flagged:
        lines.append(f"   ({support:.0%} supported) {sentence[:80]}...")
    if problems:
        lines.append(f"[Precise checks: {len(problems)} problem(s) remain]")
        for name, fact in problems:
            lines.append(f"   - {name}: {fact}")
    else:
        lines.append("[Precise checks: all OK]")
    return "\n".join(lines)
# def synthesize(goal, results, missing=(), ask_model=model_call):
#     evidence_parts = []
#     for r in results:
#         ev = r["evidence"].strip()
#         if ev and ev not in evidence_parts:
#             evidence_parts.append(ev)
#     if not evidence_parts:
#         return None

#     prompt = build_prompt(goal, evidence_parts)
#     try:
#         answer = ask_model([{"role": "user", "content": prompt}])
#     except requests.exceptions.RequestException as e:
#         return f"(could not reach Ollama: {type(e).__name__})"

#     first_answer = answer
#     problems = find_problems(answer, goal, evidence_parts)
#     log = []

#     for attempt in range(1, MAX_SUMMARY_RETRIES + 1):
#         if not problems:
#             break
#         facts = "\n".join(f"- {fact}" for _, fact in problems)
#         has_number_problem = any(name == "number" for name, _ in problems)
#         extra = (" If the retrieved text has a total, state that total and nothing else numeric."
#                  if has_number_problem else "")
#         log.append(f"[Retry {attempt}] the first answer had {len(problems)} problem(s). "
#                    f"Asking once more, with the facts written by code.")
#         log.append("   first answer was: " + first_answer.replace("\n", " | ")[:150])
#         messages = [
#             {"role": "user", "content": prompt},
#             {"role": "assistant", "content": answer},
#             {"role": "user", "content": "Code checked your answer and found these problems:\n" + facts +
#                                         "\nWrite the answer again, fixing only these problems, "
#                                         "using only the retrieved text." + extra},
#         ]
#         try:
#             new_answer = ask_model(messages)
#         except requests.exceptions.RequestException as e:
#             log.append(f"   retry failed ({type(e).__name__}); keeping the first answer.")
#             break
#         if not new_answer:
#             log.append("   retry returned nothing; keeping the first answer.")
#             break
#         new_problems = find_problems(new_answer, goal, evidence_parts)
#         log.append("   retry answer was: " + new_answer.replace("\n", " | ")[:150])
#         if len(new_problems) < len(problems):
#             log.append(f"   retry improved it ({len(problems)} -> {len(new_problems)} problems); using the retry.")
#             answer, problems = new_answer, new_problems
#         else:
#             log.append(f"   retry did not improve it ({len(problems)} -> {len(new_problems)}); "
#                        f"keeping the first answer.")
#             break

#     parts = [answer]
#     if log:
#         parts.append("\n".join(log))
#     parts.append(check_report(answer, goal, evidence_parts, problems))
#     cov_status, cov_gaps = check_goal_coverage(goal, " ".join(evidence_parts))
#     parts.append(f"[Coverage check (goal vs. what was read): {cov_status}]")
#     for gap in cov_gaps:
#         parts.append(f"   - {gap}")
#     return "\n".join(parts)

def synthesize(goal, results, missing=(), ask_model=model_call):
    evidence_parts = []
    for r in results:
        ev = r["evidence"].strip()
        if ev and ev not in evidence_parts:
            evidence_parts.append(ev)
    if not evidence_parts:
        return None

    # Coverage depends only on the goal and what was retrieved, so check it BEFORE asking the model.
    cov_status, cov_gaps = check_goal_coverage(goal, " ".join(evidence_parts))
    if cov_gaps:
        lines = ["INCOMPLETE (written by code, not by the model): this goal cannot be fully answered from what was read."]
        lines += [f"   - {g}" for g in cov_gaps]
        lines.append("The model's answer was withheld. What was retrieved is listed under SOURCES below.")
        return "\n".join(lines)

    prompt = build_prompt(goal, evidence_parts)
    try:
        answer = ask_model([{"role": "user", "content": prompt}])
    except requests.exceptions.RequestException as e:
        return f"(could not reach Ollama: {type(e).__name__})"

    first_answer = answer
    problems = find_problems(answer, goal, evidence_parts)
    log = []

    goal_words = {w.strip("?.,!:;'\"").lower() for w in goal.split()}
    asks_for_total = bool(goal_words & {"total", "totals", "overall", "sum", "altogether"})

    for attempt in range(1, MAX_SUMMARY_RETRIES + 1):
        if not problems:
            break
        facts = "\n".join(f"- {fact}" for _, fact in problems)
        has_number_problem = any(name == "number" for name, _ in problems)
        extra = (" If the retrieved text has a total, state that total and nothing else numeric."
                 if has_number_problem and asks_for_total else "")
        log.append(f"[Retry {attempt}] the first answer had {len(problems)} problem(s). "
                   f"Asking once more, with the facts written by code.")
        log.append("   first answer was: " + first_answer.replace("\n", " | ")[:150])
        messages = [
            {"role": "user", "content": prompt},
            {"role": "assistant", "content": answer},
            {"role": "user", "content": "Code checked your answer and found these problems:\n" + facts +
                                        "\nWrite the answer again, fixing only these problems, "
                                        "using only the retrieved text." + extra},
        ]
        try:
            new_answer = ask_model(messages)
        except requests.exceptions.RequestException as e:
            log.append(f"   retry failed ({type(e).__name__}); keeping the first answer.")
            break
        if not new_answer:
            log.append("   retry returned nothing; keeping the first answer.")
            break
        new_problems = find_problems(new_answer, goal, evidence_parts)
        log.append("   retry answer was: " + new_answer.replace("\n", " | ")[:150])
        if len(new_problems) < len(problems):
            log.append(f"   retry improved it ({len(problems)} -> {len(new_problems)} problems); using the retry.")
            answer, problems = new_answer, new_problems
        else:
            log.append(f"   retry did not improve it ({len(problems)} -> {len(new_problems)}); "
                       f"keeping the first answer.")
            break

    parts = [answer]
    if log:
        parts.append("\n".join(log))
    parts.append(check_report(answer, goal, evidence_parts, problems))
    parts.append(f"[Coverage check (goal vs. what was read): {cov_status}]")
    return "\n".join(parts)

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
    run_goal("Read the file plans.txt and summarize it.")
    run_goal("Read budget.txt and plans.txt and tell me the total.")
