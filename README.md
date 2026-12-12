# Local AI Agent with Retrieval and Honest Checks

A small agent that runs entirely on your machine with Ollama. It answers questions from a
knowledge base (RAG), reads files from a sandboxed folder, plans multi-step tasks, and
checks its own answers with deterministic code instead of trusting the model.

I built it over about 51 sessions while learning AI engineering. The point of the project is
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
python evaluate.py --runs 3      # runs the 21 evaluation goals three times each (about 40 to 70 minutes)
python evaluate.py --goalset heldout --runs 3   # 12 goals with informal wording (about 30 minutes)
python evaluate.py --goalset fresh --runs 3     # 10 goals, written and committed before the first run (about 35 minutes)
python evaluate.py --goalset fresh2 --runs 3    # 10 more goals, committed before the superlative check was measured (about 20 minutes)
python test_checks.py            # offline tests for the checks (no Ollama needed)
python test_retry.py             # offline tests for the retry logic and blocking (no Ollama needed)
python test_goal_coverage.py     # offline tests for the coverage check (no Ollama needed)
python test_aliases.py           # offline tests for file-name matching (no Ollama needed)
python test_filter.py            # offline tests for the plan filter (no Ollama needed)
python test_kb_match.py          # offline tests for the knowledge-base distance rule (no Ollama needed)
python test_grader.py            # offline tests for the grader's word and number matching (no Ollama needed)
python test_chat_errors.py       # offline tests for Ollama replies with no message (no Ollama needed)
python test_superlative.py       # offline tests for the superlative check (no Ollama needed)
python test_superlative_retry.py # offline tests for the superlative check inside the retry (no Ollama needed)
python test_retry_total.py       # offline tests for when the retry asks for the total (no Ollama needed)
python test_api.py               # offline tests for the web API, with a fake agent (no Ollama needed)
python test_config.py            # offline tests for the OLLAMA_HOST setting (no Ollama needed)
python test_hosted.py            # offline tests for the Gemini call, with a fake server (no network needed)
python test_backend.py           # offline tests for choosing the summary model (no Ollama needed)
python test_eval_label.py        # offline tests for how a run is named (no Ollama needed)
```

The first run builds the Chroma index from `knowledge_base.txt`.

To try another model, set `AGENT_MODEL` before running (PowerShell shown). The default is `llama3.2:3b`:

```
$env:AGENT_MODEL = "llama3.1:8b"
python agent.py
```

### Use a hosted model for the summary step (optional)

Only the final summary can use a hosted model (Gemini). Planning, file reads and every check stay local. Set the key in your own terminal window and never put it in a file or commit it:

```
$env:GEMINI_API_KEY = "your-key"
$env:SUMMARY_BACKEND = "gemini"        # unset it (or set "ollama") to go back to the local model
$env:GEMINI_MODEL = "gemini-3.5-flash-lite"   # optional; model names are retired over time
python evaluate.py --goalset fresh2 --runs 3
```

A run with a hosted summary is labelled in the results file name and records, for example `llama3.2:3b+gemini:gemini-3.5-flash-lite`. An unknown `SUMMARY_BACKEND` value, or a missing key, stops the run at once instead of quietly using the local model. Free-tier providers may use what you send; only the fake files in `workspace/` went through it.

### Run it as an API

```
uvicorn api:app --port 8000
```

Then send a goal:

```
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/ask -ContentType "application/json" -Body '{"goal":"What is the total budget?"}'
```

The reply is JSON with `answer`, `checks` (the check lines, kept apart from the answer), `checks_ok`, `missing_files`, `ok`, `sources` and the full `log`. `ok` is `false` whenever a file named in the goal is missing, so a caller does not need to read the log. Interactive docs are at `http://127.0.0.1:8000/docs`. The API wraps `run_goal` without changing it: it captures what `run_goal` prints and splits it by its own section markers. It handles one goal at a time. `python test_api.py` tests it with a fake agent, no Ollama needed.

### Run it in Docker

The `Dockerfile` packages the API. Ollama is not inside the container: it keeps running on your computer, and the container reaches it through `OLLAMA_HOST` (set to `http://host.docker.internal:11434` in the image; it defaults to `http://localhost:11434` when you run the code directly).

```
docker build -t local-ai-agent .
docker run --rm -p 8000:8000 --name agent local-ai-agent
```

Then use the API as above. The image is 853 MB. The first build took about 11 minutes, almost all of it installing the dependencies; later builds reuse the cache when only the code changes. The Chroma index is built inside the container on first start, so the first start is slower, and it is rebuilt every time because the container keeps no volume. If the container cannot reach Ollama, check that Ollama is running; in my test on Docker Desktop for Windows the container reached Ollama on the host through `host.docker.internal`, and the container log showed the index being built and `POST /ask` returning 200. `python test_config.py` tests the address setting without Docker or Ollama.

## How it works

1. **Pre-check (code):** files named in the goal that do not exist are reported before any model call.
2. **Plan:** the model proposes steps, then code filters them. Anything that is not a lookup or a file
   read is dropped. If the goal names a workspace file (by name, name without extension, or alias),
   only reads of the named files are kept. If it names none, the planner's file reads are kept, unless
   the goal is close to the knowledge base (search distance under 370), in which case file reads are dropped.
3. **Execute:** a tool loop with guards (file boundary, argument checks, error messages that state facts).
4. **Report (code):** each step gets a status such as DONE, DONE_UNVERIFIED or DONE_WITH_ERRORS.
5. **Coverage (code):** if the goal names a workspace file whose content was never retrieved, or a
   topic the retrieved text never mentions, the model is not asked to answer. Code prints an
   INCOMPLETE notice that lists the gaps. Files are recognised by name, by name without the
   extension, and by a short alias list (for example "team meeting" for `meeting_notes.txt`).
6. **Summary:** the model writes it from raw tool output only, never from its own step answers.
7. **Checks (code):** number, list coverage, file claim and denial checks, a superlative check (for "smallest" or "biggest" questions it compares the answer with the labelled numbers in the sources), plus an informational sentence check.
8. **Retry:** one extra model call, with the problem described by code. A retry only replaces the answer if it has fewer problems. The hint "state the total" is added only when the goal itself asks for a total.
9. **Sources:** the raw tool output is always printed under the answer.

## Files

| File | Purpose |
|---|---|
| `agent.py` | Entry point, summary, retry |
| `cli.py` | Simple menu |
| `api.py` | Web API (FastAPI) that wraps `run_goal`; returns answer, checks, missing files and sources as JSON |
| `hosted.py` | Optional Gemini call for the summary step |
| `langchain_version/` | A small LangChain version of the retrieval step, with its own requirements and 9 offline tests |
| `Dockerfile`, `.dockerignore` | Container for the API (Ollama stays on the host) |
| `pipeline.py` | Planning, step execution, the checks, file-name matching |
| `tools.py` | Tools, file boundary, system prompt |
| `sentence_check.py` | Word-overlap check on sentences |
| `rag_pipeline.py` | Retrieval with a distance threshold |
| `knowledge_base.txt` | The documents it searches |
| `workspace/` | Three sample files the example goals read |
| `eval_goals.py` | The 21 evaluation goals and what a correct answer must contain |
| `eval_goals_heldout.py` | 12 goals with informal wording (ids 101 to 112) |
| `eval_goals_fresh.py` | 10 goals (ids 201 to 210), committed before the first run |
| `eval_goals_fresh2.py` | 10 more goals (ids 301 to 310), committed before the superlative check was measured |
| `check_kb_distance.py` | Prints how close each goal is to the knowledge base (used to choose the 370 limit) |
| `check_category_distance.py` | The Day 53 measurement that ruled out an embedding check for missing categories |
| `evaluate.py` | Runs the goals, grades the answers by code, saves every run |
| `results/` | Saved evaluation runs (`.jsonl`), see the table below |
| `test_checks.py`, `test_retry.py`, `test_goal_coverage.py`, `test_aliases.py`, `test_filter.py`, `test_kb_match.py`, `test_grader.py`, `test_chat_errors.py`, `test_superlative.py`, `test_superlative_retry.py`, `test_retry_total.py`, `test_api.py`, `test_config.py`, `test_hosted.py`, `test_backend.py`, `test_eval_label.py` | Offline tests |

## Results

21 goals, 3 runs each, `llama3.2:3b`, 63 runs per row (35 to 50 minutes on an 8 GB laptop).

| Run | Correct | Blocked | Wrong, with a warning | Wrong, no warning | File in `results/` |
|---|---|---|---|---|---|
| Baseline | 51 (81%) | 2 | 4 | 6 | `eval_llama3.2-3b_20261202_1632.jsonl` |
| After the file-name fix, with a regression | 53 (84%) | 0 | 2 | 8 | `eval_llama3.2-3b_20261202_1915.jsonl` |
| After correcting the regression | 61 (97%) | 1 | 0 | 1 | `eval_llama3.2-3b_20261203_1126.jsonl` |
| After the Day 50 filter redesign | 59 (94%) | 1 | 2 | 1 | `eval_llama3.2-3b_20261205_1049.jsonl` |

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

### Does it generalise? Goals the fix was not tuned on

| Goal set | Runs | Correct | Note | File in `results/` |
|---|---|---|---|---|
| 12 informal-wording goals, alias fix only | 36 | 6 (17%) | The plan filter deleted every step in 29 of 36 runs | `eval_heldout_llama3.2-3b_20261203_1650.jsonl` |
| Same 12 goals, after the filter redesign | 36 | 27 (75%), or 29 on a lenient reading | Partly tuned: I read the failures before the redesign | `eval_heldout_llama3.2-3b_20261205_1007.jsonl` |
| 10 fresh goals, run once | 30 | 14 (47%); my reading of the answers: 13 to 15 | Goals committed before the run; 13 of the 16 wrong answers had no warning | `eval_fresh_llama3.2-3b_20261205_1218.jsonl` |
| The same 10 fresh goals on `llama3.1:8b` | 30 | 19 (63%); my reading: 19 | No answers from memory; one run crashed (`KeyError: 'message'`); no code was changed for this run | `eval_fresh_llama3.1-8b_20261205_1549.jsonl` |
| 10 more fresh goals (301 to 310), after the superlative check | 30 | 23 (77%) raw; my reading of the answers: 18 to 23 | Goals committed before the run | `eval_fresh2_llama3.2-3b_20261207_0944.jsonl` |
| Goals 301 to 306 only, on the old code (commit `34b40bc`) | 18 | 8 (44%) | The baseline for the superlative check | `eval_fresh2_llama3.2-3b_20261207_1009.jsonl` |

- **A fix measured on its own goals says little.** The alias fix scored 97% on the 21 goals it was tuned on and 17% on goals worded differently.
- **The redesign gave up something.** On the 21 original goals it moved 61 to 59 of 63: two goals improved and three got worse. One of them, "What is Kubernetes?", went from 3/3 to 1/3: the planner pads unanswerable questions with file reads, the new filter keeps them, and the model answered from memory.
- **A grader bug, found by reading answers.** "5000" matched inside "25000". Re-grading every saved run changed one held-out result (28 to 27) and no main-set result.
- **Failures on the fresh goals fell into three kinds.** (1) The right file was read but the model gave the wrong answer: "biggest thing we spend on" got 25000 (the total) twice, "smallest budget line" got 8000 twice. No check can see this, because the number is in the file. (2) The wrong file was read, or nothing: the todo list was never read for "Am I supposed to be reviewing anything?", and for a knowledge-base question the model rewrote its search to "self-healing job setup", which was refused. (3) An answer from the model's own memory: "Terraform is a cloud hosting service."
- **Reading failures uses up a goal set.** The held-out set was partly tuned for that reason, and the fresh set is now read too. Another honest test needs new goals.
- **Small samples:** 30 runs means one run is 3 points, and the 10 goals are mine.
- **A bigger model helped, but not where it matters most.** The 8B stopped answering from memory ("Terraform is a cloud hosting service" did not recur) and gave fewer odd refusals. It still got comparison questions wrong: "What's my smallest budget line?" got 8000 in all three runs (the answer is 5000), and the travel question got "We budgeted 25000" twice. Every check passed these answers, because the numbers are in the file.

### Two small fixes and a superlative check (Day 52)

- **Crash fix.** An Ollama reply with no `message` field raised `KeyError` and ended a whole run. It is now a request error that the planner already handles.
- **Retry fix.** On any number problem the retry told the model to "state the total". Over all saved runs, 14 retries ended with an answer containing 25000: 11 were right because the goal asked for the total, 3 were wrong. The hint is now added only when the goal asks for a total.
- **Superlative check.** For "smallest", "biggest", "lowest", "most" and similar questions, code reads the lines like `Tools: 5000` from the sources (the total line is ignored) and checks that the answer gives the right line, by name or number. If not, the retry gets the right line as a fact.
- **Measured on goals written before the run, against the old code.** On the superlative goals (301 to 304) the new code got 11 of 12 and the old code 7 of 12 (9 and 5 on my stricter reading). Most of the gain is goal 303 ("What's the largest item in the budget?"): the old code answered with the total in 3 of 3 runs. In the one run I traced, the first answer was "Total." and the retry, told that the biggest line is Cloud hosting: 12000, fixed it.
- **What it does not fix.** For categories that are not in the files the result was 1 of 6 on both the old and the new code. "How much was set aside for hiring?" got the total (25000) in 6 of 6 runs. The check can also swap one wrong answer for another: for "What is the biggest travel expense?" it turned "25000" into "Cloud hosting: 12000". It would also flag an honest "not in the files" answer to a superlative question, though I did not see that cause a wrong answer.
- **A cost of Day 50.** In 4 of the 30 answers the todo list was dumped after the right budget answer, because the planner's file reads are kept when the goal names no file.
- **Caveat.** I wrote the check after reading goals 201 and 204. Goals 301 to 304 are new, but written in a similar style. A difference of 4 runs out of 12 is small.

### A check that did not work (Day 53)

I tried to catch goals about a category that is not in the file ("How much was set aside for hiring?") by measuring the embedding distance from the goal's category word to the file's labels (`check_category_distance.py`). Before running it I wrote the rule: build the check only if every real match scores below every non-match. It failed. "aws" (0.499) and "infrastructure" (0.571) are real matches, but they scored worse than "hiring" (0.484), which is not in the file, and "salaries", "marketing", "travel", "rent" and "snacks" (0.519 to 0.569) also scored below "infrastructure". A cut-off near 0.45 would fit the 18 words I had seen and nothing I had not, so I dropped the idea and kept the script as the evidence.

### Would a bigger summary model help? Gemini (Day 59)

I swapped only the summary model for `gemini-3.5-flash-lite` (planner, file reads and checks unchanged) and ran goals 301 to 310 three times. The prediction was written and committed first (commit `fa74aff`): 25 to 28 of 30, goal 306 right in at least 2 of 3 runs, and "better" meaning at least 3 more passes than the local 3B's 23 of 30 on the same code.

- **Result: 21 of 30 as graded, the prediction missed.** One honest answer ("The retrieved text does not list hiring.") was marked wrong because "does not list" is not on the honest-wording list I fixed in advance. I did not edit the list; read generously Gemini scores 22 of 30. The 3B's wrong answers on goals 305 and 306 contained no honest wording, so its 23 stands. That is a tie.
- **Per goal** the differences are one run each, in both directions: 301 went 2/3 to 3/3, 304 3/3 to 2/3, 305 1/3 to 0/3, 307 3/3 to 2/3; the other six goals scored the same.
- **Why a better writer did not help.** Of the nine non-passes, three were todo-list dumps (the local planner read `todo.txt` for a budget question, and the prompt says to copy lists exactly, which a capable model does faithfully), one was a block because `budget.txt` was never read, and the rest were goals about things not in the files (305 and 306). Those failures happen before the summary is written. That reading is a hypothesis from nine answers.
- **A difference the pass count hides.** On goal 306 the 3B answered "25000" in 3 of 3 runs, once as "25000 was set aside for hiring". Gemini never stated an amount for hiring (one honest answer, one dump of the budget lines, one reply that just said "Hiring"). Three runs each, so this is suggestive only.
- **A bug in my own check, confirmed.** On goal 305 ("What is the biggest travel expense?") Gemini's first answer in one run was honest ("there is no mention of travel expenses"). A retry fired and replaced it with the todo list plus "Cloud hosting: 12000". Run offline, the superlative check does flag that honest answer. The saved run did not record which check triggered the retry, so I call this strong evidence, not proof. In the other two runs no retry fired and Gemini itself answered "Cloud hosting: 12000".
- **Time:** 47 minutes for the 30 runs against 21 minutes for the 3B. I did not time the Gemini calls, so I do not know whether that is network time, the model, or the 15-second wait my code adds after a rate-limit reply.
- **Caveats:** 30 runs, so the 21 against 23 is within noise; the goals had been read once already; one hosted model; only fake files were sent.

### A LangChain version for comparison (Day 60)

The folder `langchain_version/` has a small LangChain version of the retrieval step: `lc_rag.py` (about 25 lines: chunking, an in-memory Chroma store, and a prompt, model and parser chain), `test_lc_rag.py` (9 offline tests using LangChain's fake embeddings and a fake model) and `lc_demo.py` (four questions over `workspace/`). It has its own `requirements.txt` and should be installed in a separate virtual environment. It has none of the planner, the filter or the checks.

```
python -m venv lc-venv
lc-venv\Scripts\Activate.ps1
pip install -r langchain_version/requirements.txt
cd langchain_version
python test_lc_rag.py     # offline
python lc_demo.py         # needs Ollama
```

I ran four questions once each, at temperature 0, with no grading, so this is a quick look and not a measurement. The prediction I wrote first: total right, hiring either honest or wrong, and nothing to warn about the second case.

- **Total:** "The total budget is $25,000." Right, but with a currency symbol that my number check would have flagged.
- **Lowest line:** Tools, 5000. Right.
- **Hiring:** "The retrieved text does not contain the amount set aside for hiring." The honest answer, which the 3B agent ("25000" in 3 of 3 runs) and the Gemini runs mostly did not give.
- **Most important task:** it said the text gives no priority. Arguably honest, since the file has no priorities, but my grader would not accept it.

What I take from it: a framework removes plumbing (splitting, the store, composing the chain) and gives no judgment; it has none of the checks. The honest hiring answer is interesting, but I changed several things at once: this prompt tells the model it may say the text lacks the answer and my summary prompt does not, the temperature is 0, retrieval returns chunks instead of whole files, and the system and human messages are separate. I cannot attribute it to any one of them. The cheapest lead is that one sentence in the prompt, which I have not measured.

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
- **File-name aliases are a hand-written list.** A goal that describes a file in words that are not on the list will not trigger the coverage check. Since Day 50 the plan filter no longer depends on them for goals that name no file, but then the planner's choice of file goes unchecked (see the fresh-goal failures above).
- **Most wrong answers on new goals carried no warning** (13 of 16 on the fresh set).
- **If Ollama is unreachable, the agent says "Nothing was retrieved".** That hides the real cause.
- **The superlative check can flag an honest answer, and the retry then makes it worse.** Reproduced offline (Day 59). It needs a fix that is measured, because skipping the check for "not in the files" wording would also let a bad non-answer through.
- **A better summary model does not fix a bad read.** With Gemini writing the summary the score was unchanged, and the "copy each item exactly" instruction makes a capable model copy padded lists faithfully.
- **If the hosted model fails, the message says "could not reach Ollama".** The evaluation counts those runs as no result, but the text is misleading.

## Roadmap

- Run the same 21 goals on `llama3.1:8b` for a proper comparison.
- Run the held-out goals on `llama3.1:8b` too (the fresh goals are done, see above).
- Answer "how much for X" honestly when X is not one of the lines in the file (goal 306 got the total in 6 of 6 runs). An embedding-distance check was tried on Day 53 and does not separate the cases (see above); a text check that flags an answer equal to the Total line when the goal did not ask for a total is untested.
- Stop the superlative check from flagging honest "not in the files" answers (confirmed on Day 59), and record which check triggered each retry.
- Revisit the "copy each item exactly" instruction in the summary prompt, which turns padded todo reads into dumps.
- Add "If the retrieved text does not contain the answer, say so" to the summary prompt and measure it on goals 305 and 306 and on a new set (a one-run LangChain demo with that sentence answered "hiring" honestly).
- When the model's own search query finds nothing, retry the search with the goal text.
- Close the "list ..." hole in the plan filter and accept planner verbs such as "Open" and "Search".
- Write a new set of goals, committed first, for the next honest generalisation test.
- Extend blocking to the other checks, or show their flags above the answer.
- Catch answers that use a real number for the wrong item, such as the total instead of one line.
- Report "Ollama unreachable" instead of "Nothing was retrieved".
