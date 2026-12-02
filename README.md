# Local AI Agent with Retrieval and Honest Checks

A small agent that runs entirely on your machine with Ollama. It answers questions from a
knowledge base (RAG), reads files from a sandboxed folder, plans multi-step tasks, and
checks its own answers with deterministic code instead of trusting the model.

I built it over about 47 sessions while learning AI engineering. The point of the project is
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
   INCOMPLETE notice that lists the gaps.
6. **Summary:** the model writes it from raw tool output only, never from its own step answers.
7. **Checks (code):** number, list coverage, file claim and denial checks, plus an informational sentence check.
8. **Retry:** one extra model call, with the problem described by code. A retry only replaces the answer if it has fewer problems.
9. **Sources:** the raw tool output is always printed under the answer.

## Files

| File | Purpose |
|---|---|
| `agent.py` | Entry point, summary, retry |
| `cli.py` | Simple menu |
| `pipeline.py` | Planning, step execution and the checks |
| `tools.py` | Tools, file boundary, system prompt |
| `sentence_check.py` | Word-overlap check on sentences |
| `rag_pipeline.py` | Retrieval with a distance threshold |
| `knowledge_base.txt` | The documents it searches |
| `workspace/` | Three sample files the example goals read |
| `eval_goals.py` | The 21 evaluation goals and what a correct answer must contain |
| `evaluate.py` | Runs the goals, grades the answers by code, saves every run |
| `results/` | Saved runs, including the evaluation results (`.jsonl`) |
| `test_checks.py`, `test_retry.py`, `test_goal_coverage.py` | Offline tests |

## Results

21 goals, 3 runs each, `llama3.2:3b`, 63 runs in total (40 minutes on an 8 GB laptop).

| Outcome | Runs |
|---|---|
| Correct | 51 (81%) |
| Blocked by the coverage check (no answer, no wrong answer) | 2 (3%) |
| Wrong answer, shown with a warning | 4 (6%) |
| Wrong answer, shown with no warning | 6 (10%) |

Ten wrong answers reached the reader, and six of them had no warning at all.

- Grading is plain word matching done by code, so a wrong answer that happens to contain the right
  words passes. Treat the failure rates as a lower bound.
- One goal ("What action came out of the team meeting?") failed all three runs, because it never
  names `meeting_notes.txt` and the coverage check matches names literally.
- To re-read the saved run: `python evaluate.py --summary results\eval_llama3.2-3b_20261202_1632.jsonl`

## What I learned (known limits)

These are real results from my runs, not hypotheticals.

- **A small model writes unreliable wording.** The same goal produced "0 items left", "2000 left to do", and "25000 tasks remaining" on different runs.
- **Some false answers pass every precise check.** "25000 tasks remaining" passed because 25000 appears in the budget file. The number check asks whether a number exists in the sources, not whether it means what the answer says.
- **Asking the model to verify itself failed.** A second model call with the same model marked a fabricated Airflow answer as SUPPORTED. Simple code checks caught what it missed.
- **A retry helps only with problems a check can see.** It fixed false answers such as "your files appear to be empty", but once it fixed a false claim by dropping half of the answer.
- **A bigger model changed the failures, not whether they happen.** I ran four goals twice each on `llama3.1:8b` and `llama3.2:3b`. The 8B invented a todo list without ever reading `todo.txt`, and that answer passed every check. The 3B garbled a label ("To: 5000"). That comparison is only four goals, so it does not show which model is better.
- **The cause is often the plan or the tool choice, not the summary.** The checks compare the answer to the sources, so they cannot see what was never read. That is why the coverage check compares the goal to what was retrieved. It matches names literally, so a goal that describes a file in other words will not trigger it.
- **Code should state the facts.** The missing-file notice, the INCOMPLETE notice and the raw `SOURCES` block are printed by code and were correct in every run.
- **Only the coverage check blocks.** The other checks flag a wrong answer but still print it, with the flags and sources beside it.
- **If Ollama is unreachable, the agent says "Nothing was retrieved".** That hides the real cause.

## Roadmap

- Let informal names ("my tasks", "the team meeting") count as a mention of a file, then re-run the 21 goals to measure the change.
- Run the same 21 goals on `llama3.1:8b` for a proper comparison.
- Extend blocking to the other checks, or show their flags above the answer.
- Report "Ollama unreachable" instead of "Nothing was retrieved".
