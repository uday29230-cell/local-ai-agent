# Local AI Agent with Retrieval and Honest Checks

A small agent that runs entirely on your machine with Ollama. It answers questions from a
knowledge base (RAG), reads files from a sandboxed folder, plans multi-step tasks, and
checks its own answers with deterministic code instead of trusting the model.

I built it over about 48 sessions while learning AI engineering. The point of the project is
not a polished chatbot. It is a record of where a small model fails and what code can and
cannot do about it.

## What it does

- Answers technical questions from `knowledge_base.txt` using embeddings and Chroma.
- Reads files from a `workspace` folder, never outside it.
- Splits a goal into up to 4 steps, runs each with the tools, and writes a step report.
- Refuses to answer when the goal names a file or topic that was never actually read.
- Writes a final answer from raw tool output, then runs checks on it.
- Retries the summary once if a precise check flags a problem.

## Requirements

- Python 3.11
- Ollama, running before you start (check with `ollama list`), with these models pulled:
  - `ollama pull llama3.2:3b`
  - `ollama pull nomic-embed-text`
- `pip install -r requirements.txt`

## Run it

```
python agent.py                  # runs four example goals
python cli.py                    # simple menu: type your own goal, run an example, list files
python evaluate.py --runs 3      # runs the 21 evaluation goals three times each (about 40 minutes)
python test_checks.py            # offline tests for the checks (no Ollama needed)
python test_retry.py             # offline tests for the retry logic and blocking (no Ollama needed)
python test_goal_coverage.py     # offline tests for the coverage check (no Ollama needed)
python test_aliases.py           # offline tests for file-name matching (no Ollama needed)
```

The first run builds the Chroma index from `knowledge_base.txt`.

To try another model, set `AGENT_MODEL` before running (PowerShell shown). The default is `llama3.2:3b`:

```
$env:AGENT_MODEL = "llama3.1:8b"
python agent.py
```

## How it works

1. **Pre-check (code):** files named in the goal that do not exist are reported before any model call.
2. **Plan:** the model proposes steps, then code filters out anything that is not a lookup or a file read.
3. **Execute:** a tool loop with guards (file boundary, argument checks, error messages that state facts).
4. **Report (code):** each step gets a status such as DONE, DONE_UNVERIFIED or DONE_WITH_ERRORS.
5. **Coverage (code):** if the goal names a workspace file whose content was never retrieved, or a
   topic the retrieved text never mentions, the model is not asked to answer. Code prints an
   INCOMPLETE notice that lists the gaps. Files are recognised by name, by name without the
   extension, and by a short alias list (for example "team meeting" for `meeting_notes.txt`).
6. **Summary:** the model writes it from raw tool output only, never from its own step answers.
7. **Checks (code):** number, list coverage, file claim and denial checks, plus an informational sentence check.
8. **Retry:** one extra model call, with the problem described by code. A retry only replaces the answer if it has fewer problems.
9. **Sources:** the raw tool output is always printed under the answer.

## Files

| File | Purpose |
|---|---|
| `agent.py` | Entry point, summary, retry |
| `cli.py` | Simple menu |
| `pipeline.py` | Planning, step execution, the checks, file-name matching |
| `tools.py` | Tools, file boundary, system prompt |
| `sentence_check.py` | Word-overlap check on sentences |
| `rag_pipeline.py` | Retrieval with a distance threshold |
| `knowledge_base.txt` | The documents it searches |
| `workspace/` | Three sample files the example goals read |
| `eval_goals.py` | The 21 evaluation goals and what a correct answer must contain |
| `evaluate.py` | Runs the goals, grades the answers by code, saves every run |
| `results/` | Saved evaluation runs (`.jsonl`), see the table below |
| `test_checks.py`, `test_retry.py`, `test_goal_coverage.py`, `test_aliases.py` | Offline tests |

## Results

21 goals, 3 runs each, `llama3.2:3b`, 63 runs per row (35 to 50 minutes on an 8 GB laptop).

| Run | Correct | Blocked | Wrong, with a warning | Wrong, no warning | File in `results/` |
|---|---|---|---|---|---|
| Baseline | 51 (81%) | 2 | 4 | 6 | `eval_llama3.2-3b_20261202_1632.jsonl` |
| After the file-name fix, with a regression | 53 (84%) | 0 | 2 | 8 | `eval_llama3.2-3b_20261202_1915.jsonl` |
| After correcting the regression | 61 (97%) | 1 | 0 | 1 | `eval_llama3.2-3b_20261203_1126.jsonl` |

"Blocked" means the coverage check refused to answer, so no wrong answer was shown.

- The baseline's weakest goal ("What action came out of the team meeting?") failed 3 of 3 runs. The
  cause was my own plan filter deleting the correct `Read meeting_notes.txt` step, because the goal
  says "team meeting". I fixed it, and it now passes 3 of 3.
- The middle row is a regression I introduced: "budgeted" stopped counting as a mention of
  "budget", and two goals that used to pass dropped to 0 of 3. I only saw it by comparing goal by
  goal. A fix and three tests followed.
- Grading is plain word matching done by code, so a wrong answer that happens to contain the right
  words passes. Treat the failure rates as a lower bound.
- Three runs per goal is small. One goal that the fix does not touch went 0/3, 1/3, 3/3 across the
  runs, so not all of the rise from 81% to 97% can be credited to the fix. The fix was also tuned on
  the same 21 goals it was measured on.
- To re-read a saved run: `python evaluate.py --summary results\eval_llama3.2-3b_20261203_1126.jsonl`

## What I learned (known limits)

These are real results from my runs, not hypotheticals.

- **A small model writes unreliable wording.** The same goal produced "0 items left", "2000 left to do", and "25000 tasks remaining" on different runs.
- **Some false answers pass every precise check.** "25000 tasks remaining" passed because 25000 appears in the budget file. The number check asks whether a number exists in the sources, not whether it means what the answer says. In the last run, "How much is budgeted for cloud hosting?" was answered with the total, 25000, and nothing flagged it.
- **Asking the model to verify itself failed.** A second model call with the same model marked a fabricated Airflow answer as SUPPORTED. Simple code checks caught what it missed.
- **A retry helps only with problems a check can see.** It fixed false answers such as "your files appear to be empty", but once it fixed a false claim by dropping half of the answer.
- **A bigger model changed the failures, not whether they happen.** I ran four goals twice each on `llama3.1:8b` and `llama3.2:3b`. The 8B invented a todo list without ever reading `todo.txt`, and that answer passed every check. The 3B garbled a label ("To: 5000"). That comparison is only four goals, so it does not show which model is better.
- **The cause is often the plan or the tool choice, not the summary.** The checks compare the answer to the sources, so they cannot see what was never read. That is why the coverage check compares the goal to what was retrieved. My own plan filter was also a cause: it deleted correct steps.
- **After a fix, re-run everything and compare goal by goal.** An overall number can rise while two goals break.
- **Code should state the facts.** The missing-file notice, the INCOMPLETE notice and the raw `SOURCES` block are printed by code and were correct in every run.
- **Only the coverage check blocks.** The other checks flag a wrong answer but still print it, with the flags and sources beside it.
- **File-name aliases are a hand-written list.** A goal that describes a file in words that are not on the list will not trigger the coverage check.
- **If Ollama is unreachable, the agent says "Nothing was retrieved".** That hides the real cause.

## Roadmap

- Run the same 21 goals on `llama3.1:8b` for a proper comparison.
- Add goals the aliases and filter were not tuned on, to test whether the fix generalises.
- Extend blocking to the other checks, or show their flags above the answer.
- Catch answers that use a real number for the wrong item, such as the total instead of one line.
- Report "Ollama unreachable" instead of "Nothing was retrieved".
