# I built a local AI agent. The most useful thing it taught me was where it lies.

I'm a data engineer in Bangalore. Over about 51 sessions I went from "send one HTTP request to a model" to a small agent that plans a goal, calls tools on my files, checks its own report, and asks me before it writes or deletes anything. Everything runs on my 8 GB laptop with Ollama, Python and Chroma. Early experiments used `llama3.2:1b`. The agent itself runs on `llama3.2:3b`, and I later tested `llama3.1:8b` against it. Embeddings use `nomic-embed-text`. No frameworks, no API bills.

This is not a story about a clever agent. It is about the places a small model went wrong, and what I did about each.

## 1. Retrieval was easy. Generation was the problem.

Embeddings plus Chroma found the right chunk almost every time. The model then ignored it or made things up anyway.

Early on I asked the 1B model about a real local government scheme. It invented a program with a fake name expansion and fake statistics, all stated with total confidence. Later, in my RAG setup, it invented an Airflow setting (`depends_on_past`) behavior that was not in my documents.

Fixes that helped: a distance threshold so weak matches are refused, paragraph chunking, and simpler prompts. The 1B model could not follow "answer only from this context, and if you can't, say X" at all. Prompt design has to match the model's size.

## 2. Asking the model to check itself did not work

My first idea was a second model call: "Is this answer supported by the context?" It said SUPPORTED on an answer I knew was fabricated. Same model, same blind spot.

What worked was boring code: sentence-level word-overlap against the sources, plus regex checks for numbers and currency symbols, file names the answer claims to have read, denials ("I couldn't find...") and list coverage. Each check is crude, and each has blind spots. Together they catch a lot that the model's own verdict missed.

## 3. Prompts are requests. Code is a guarantee.

Every time I told the model to behave, it mostly did, until it didn't. So the rules moved into code:

- **Argument grounding.** A tool call is rejected if its arguments don't appear in the goal or earlier tool output. This stopped invented values like `add(None, 0)`.
- **Type repair.** The model passed `'25'` as a string where a number was needed. Code converts it.
- **Sandboxed files.** `safe_path` keeps every file tool inside one workspace folder.
- **Human approval.** Writes and deletes ask me first. Deletes move files to a trash folder instead of removing them.
- **Facts printed by code.** If a file is missing, code prints that fact. The model is not asked to notice it.
- **Report built by code.** The step-by-step report is assembled from real tool results. The model only writes the final summary, from raw tool output.

## 4. The failure that passed every check

The most uncomfortable result: summaries that were wrong but slipped through all the precise checks. Examples I saw: "0 items left", "2000 left to do", "25000 tasks remaining". Each number looked plausible and the words overlapped with the sources, so the checks stayed quiet.

My mitigation is not clever. The agent prints the raw sources under every answer, so the reader can compare. It is a design choice: when you can't fully verify, make verification cheap for the human.

## 5. What a retry did

When a check fails, the agent gets one capped retry, with the problem facts written by code ("the summary says 25000, the source says 25"). I tested this logic offline with a fake model: 13 cases for the retry loop and 13 for the checks, run after every edit. Live, it helped in the cases where it fired: it replaced a false answer ("your files appear to be empty") with a correct one. But one retry fixed the false claim by dropping half of the answer. A retry can fix what a check can see. It cannot fix what the check cannot see.

## 6. Would a bigger model fix it? I tested that.

The obvious objection is that a 3B model is just too small. So I pulled `llama3.1:8b` and ran my four example goals twice on each model, changing only the model name.

It did not fix the problem. It changed which failures I got:

- 3B: a garbled label ("To: 5000" instead of "Tools: 5000"), a plan that skipped one of two files, and a retry that dropped the budget from its answer.
- 8B: an invented todo list ("Buy Cloud hosting, Pay for Training, Purchase Tools") written without ever reading `todo.txt`, and an answer that explained AWS Glue but never answered the PySpark half of the question.

The 8B invented todo list passed every check I had. The model had called `list_files` instead of `read_file`, then wrote a confident answer from the budget file. It is the worst failure I saw in any run, and it came from the bigger model.

Most of these problems start in the plan or the tool choice, before the summary is written. My checks compare the final answer to the sources, so they cannot see what was never read. The missing piece was a coverage check: did the agent read every file the goal names, and retrieve something for every topic it asks about?

I built it as pure code. It re-reads each workspace file the goal mentions, by file name or plain name ("my todo list"), and checks that the file's content appears in what the agent retrieved. It also checks that every knowledge-base topic in the goal shows up in the retrieved text. It depends only on the goal and what was retrieved, so it runs before the model is asked to write the answer. If it finds a gap, the model is not called at all. Code prints a notice instead: "INCOMPLETE: the goal mentions todo.txt, but its content was never retrieved", and the raw sources are still shown. It does not feed the retry, because rewriting an answer cannot fix a file that was never read.

I tested it with 9 offline cases plus 3 for the blocking behavior. Then I reproduced the failure on purpose: I gave the summary step only the budget file for a goal that also names the todo list. Before blocking, the model wrote an honest "no todo list" in that case, though in an earlier run on the same kind of gap it had invented one. After blocking, the output is the same every time, because no model is involved. In the normal live runs the check raised no false alarms. I have not yet seen it catch a failure during a normal run, because the models did not repeat that failure in the runs I did afterwards.

One thing I got wrong on the way: my existing retry test started failing, because it read real workspace files whose contents differed from its fake evidence. The check was right and the test was wrong. The lesson is that every test which touches a check needs fake files, not real ones.

## 7. Measuring it properly

Four goals, twice each, is anecdote. So I wrote 21 goals over the sample files and the knowledge base, including goals about files that do not exist and a topic that is not in the knowledge base, and ran each one three times on the 3B: 63 runs, 40 minutes. A script grades every answer by code. Each goal lists words the answer must contain and words it must not. That is rough: a wrong answer that happens to use the right words passes, so these failure rates are a lower bound.

| Outcome | Runs |
|---|---|
| Correct | 51 (81%) |
| Blocked by the coverage check (no answer, no wrong answer) | 2 (3%) |
| Wrong answer, shown with a warning | 4 (6%) |
| Wrong answer, shown with no warning | 6 (10%) |

Ten wrong answers reached the reader, and six of them carried no warning at all.

What the silent ones looked like: a summary that turned "share test results by Friday" into "shared test results by Friday"; "Nothing was retrieved" when the file existed (twice); an action invented from the file list; and "8000 left to do in Training", where 8000 is in the file but means something else. The warned ones included "NULL amounts should be recorded as 0", the opposite of what my knowledge base says, and a Kubernetes answer written from the model's own memory.

The weakest spot was one goal: "What action came out of the team meeting?" It failed all three runs, in three different ways. It never names `meeting_notes.txt`, so the planner could not connect the two, and my coverage check, which matches names literally, stayed silent.

Two process lessons. My first full run was invalid: Ollama stopped partway and my script scored the outage as 52 wrong answers, an 83% failure rate that was entirely fake. A model being unreachable is now its own outcome and is excluded. And I read every failure before reporting. One of seven silent failures was my grader being too strict: a correct answer that left out the word "serverless". I loosened that criterion after seeing the data, and I am saying so here.

## 8. Fixing the weakest goal, and measuring it

I printed the three failed runs of "What action came out of the team meeting?" and the cause was not what I expected. In all three, the model's plan was right: `Read 'meeting_notes.txt'`. My own plan filter then deleted it. The filter, written to stop padded steps, kept a file-reading step only if the file's name appeared in the goal, and the goal said "team meeting". With the correct step gone, the agent fell back to handing the whole goal to the model with no file, and the model either found nothing or invented an answer from the file list.

The fix was one shared helper, used by both the filter and the coverage check, that recognises the file name, the name without its extension, and a short hand-written list of aliases. I kept the aliases as phrases ("task list", "my tasks") rather than single words, so a question about Airflow "tasks" does not count as a mention of the todo file. I added offline tests for it first.

Then I re-ran the same 21 goals, three times each, three times over the project's life:

| | Correct | Blocked | Wrong, with warning | Wrong, silent |
|---|---|---|---|---|
| Baseline | 51 (81%) | 2 | 4 | 6 |
| After the alias fix | 53 (84%) | 0 | 2 | 8 |
| After correcting my own mistake | 61 (97%) | 1 | 0 | 1 |

The middle row hides something. The overall number rose, but two goals that used to pass ("How much is budgeted for training?" and the cloud hosting one) dropped from 3/3 to 0/3. My fix had changed a plain substring match into a whole-word match, so "budgeted" no longer counted as a mention of "budget", and the filter started deleting the correct step on those goals too. None of my tests covered it. Only comparing goal by goal caught it. I fixed it by allowing common word endings, and added three tests.

The last row: the target goal went from 0/3 to 3/3 in two separate runs. The one remaining silent failure answered the cloud hosting question with the total (25000 instead of 12000), which no check can see because 25000 is in the file. The one blocked run was the coverage check refusing an answer because Glue was never retrieved.

What this does not show. Three runs per goal is small, and the unchanged parts of the system moved a lot between runs: one goal that my fix does not touch went 0/3, then 1/3, then 3/3. So I cannot credit the whole rise from 81% to 97% to the fix. Only the team-meeting goal has a traced cause and a repeated fix. And I tuned the fix on the same 21 goals I measured it with, so I have not shown that it handles informal file names I did not think of.

## 9. Does it generalise? I tested it twice

Section 8 ended with a caveat: I tuned the fix on the same goals I measured it with. So I wrote 12 new goals with wording the aliases were not written for ("What did we agree in the sync?", "What is on my plate this week?") and ran each three times.

The result was 6 of 36 correct (17%), against 97% on the goals I had tuned on. The cause was my own plan filter again. In 29 of the 36 runs it deleted every step the model had planned, and 38 of the 43 distinct deleted plans contained a read of `budget.txt`, `todo.txt` or `meeting_notes.txt` (a few of those were padding on knowledge-base questions, where deleting was right). A longer alias list would never have kept up with how people word a question. The coverage check could not help either, because it also starts from names in the goal, and these goals named no file.

I redesigned the filter, tests first. If the goal names a file, only reads of the named files are kept. If it names none, the planner's reads are kept, unless the goal is close to the knowledge base, which I measured by search distance. I printed that distance for all 33 goals before choosing a limit: knowledge-base questions fell between 104 and 331, and file questions that name no file were 403 or higher, so I used 370. Along the way my new rule broke an old test, which was the test doing its job: it showed that I had dropped the protection against padded reads. Reading the answers also exposed a bug in my grader: "5000" matched inside "25000", so a wrong answer could pass. Re-grading every saved run changed one result.

After the redesign the 12 goals scored 27 of 36 (75%). The 21 original goals moved from 61 to 59 of 63: two goals improved, three got worse, and one of them has a cause I can trace. "What is Kubernetes?" fell from 3/3 to 1/3. The planner pads questions the files cannot answer with file reads, my new rule no longer deletes them, and the model then answered from its own memory. The old filter had been hiding that by deleting the reads.

But 75% is not a clean number, because I had read the failures of those 12 goals before designing the fix. So I wrote 10 fresh goals, committed them before running anything, and ran them once on the unchanged code. My prediction was 18 to 22 of 30. The result was 14 (47%), and my reading of the answers puts it at 13 to 15. 13 of the 16 wrong answers carried no warning.

The failures were of three kinds, and no single fix covers them:

- **The right file, the wrong answer (at least 6 runs).** "What's the biggest thing we spend money on?" got 25000, the total, twice. "What's my smallest budget line?" got 8000 twice. Every number was in the file, so none of my checks could see it.
- **The wrong file, or nothing (4 runs).** For "Am I supposed to be reviewing anything?" the planner read the budget and never the todo list, in two of three runs. For a knowledge-base question, in the run I traced, the model rewrote its own search into "self-healing job setup", the knowledge base refused it, and the answer was "Nothing was retrieved" although the knowledge base had the answer.
- **An answer from memory (2 runs).** "Terraform is a cloud hosting service."

Then I ran the same 10 fresh goals on `llama3.1:8b`, changing nothing else. It scored 19 of 30 (63%), against 14 for the 3B, and 19 on my own reading of the answers, against 13 to 15 for the 3B. The bigger model stopped answering from memory and gave fewer odd refusals. It did not fix the largest group: "What's my smallest budget line?" got 8000 in all three runs, and the smallest line is Tools, 5000. The plan was right, the file was read right, and the sources printed under the answer were right. Every check passed, because 8000 really is in the file. The same models gave the same wrong number on both "biggest" and "smallest" questions, which suggests they were not comparing at all. One 8B run also crashed with `KeyError: 'message'`: Ollama sent a reply my code did not expect, and the whole run ended.

Each fix I made helped the kind of goal I had read, and the number on goals I had not read came back down to roughly half. Reading the failures also uses up the goal set: the fresh goals are no longer fresh either.

The biggest group, wrong comparisons on good data, is the one a bigger model did not fix, so I tried to fix it in code. The smaller finding came first: I had assumed the retry caused many "25000" answers, because the retry hint told the model to "state the total". The saved runs said otherwise. Of 14 retries that ended in 25000, 11 were right (the goal asked for the total) and 3 were wrong. I changed the hint to appear only when the goal asks for a total, and moved on. Then I wrote a narrow superlative check: for "smallest" or "biggest" questions, code reads lines like `Tools: 5000` from the sources, works out the right one, and flags an answer that does not give it. The retry then gets the right line as a fact.

To measure it I wrote 10 more goals first, committed them, and ran them on the new code and, for the six comparable goals, on the old code. On the four superlative goals the new code got 11 of 12 and the old code 7 of 12; on my stricter reading of the answers, 9 and 5. Most of the gain was one goal: "What's the largest item in the budget?" had been answered with the total 3 times out of 3, and now got "Cloud hosting: 12000" 3 times out of 3. In the one run I traced, the model's first answer was "Total." and the retry, told "the biggest line is Cloud hosting: 12000", fixed it. A difference of 4 runs out of 12 is small, and I wrote the check after reading similar goals, so I would not call it proven.

It did not help the goals about things that are not in the files. "How much was set aside for hiring?" got the total, 25000, in 6 of 6 runs on both versions, and the 1-of-6 score on those goals did not change. The check can also swap one wrong answer for another: for "What is the biggest travel expense?" it turned "25000" into "Cloud hosting: 12000". And it would flag an honest "not in the files" answer to a superlative question. I did not see that cause a wrong answer, but I did not test for it. The whole new set scored 23 of 30 raw and, on my reading of the answers, 18 to 23.

I also tried to catch those goals with embeddings: measure how far the goal's category word is from the file's labels, and flag the goal when it is far. I wrote the rule first (build it only if every real match scores below every non-match) and then ran it on 18 words. It failed: "aws" (0.499) and "infrastructure" (0.571) scored worse than "hiring" (0.484), which is not in the file. A threshold near 0.45 would have fit the words I had already seen, so I dropped the idea instead of choosing one.

## 10. Would a hosted model write better summaries?

My limits list said I had not tested a larger model for the summary step. I could not use AWS Bedrock (no account), so I used the free Gemini API and changed only one thing: the summary model. Planning, file reads and all the checks stayed local. Before the run I committed a prediction: 25 to 28 of 30 on goals 301 to 310, goal 306 right in at least 2 of 3 runs, and "better" meaning at least 3 more passes than the local 3B's 23.

It scored 21 of 30. One of the misses was my grader's: an honest "does not list hiring" was not on my pre-set wording list, so on a generous reading it is 22. Either way it is a tie, not a win, and the prediction was wrong. The nine non-passes were not summary-writing problems. Three were the model copying a todo list that the local planner had read for a budget question (my prompt tells it to copy lists exactly, and a capable model does what it is told), one was the coverage check correctly withholding an answer because `budget.txt` was never read, and the rest were questions about things that are not in the files.

The pass count hides one difference. For "How much was set aside for hiring?" the 3B said "25000" in all three runs. Gemini never stated an amount. That is three runs each, so I would not lean on it, but it is the kind of difference that matters more to a reader than a percentage.

It also exposed a bug in my own Day 52 check. For "What is the biggest travel expense?" Gemini's first answer in one run was honest ("there is no mention of travel expenses"). A retry fired and replaced it with the todo list plus "Cloud hosting: 12000". Run offline, my superlative check does flag that honest answer, so it very likely caused the retry. The saved run did not record which check fired, so I say "very likely". The run also took 47 minutes against 21 for the 3B, and I do not know why because I did not time the calls.

## 11. What a framework added

To say honestly that I had used a framework, I rebuilt the retrieval step with LangChain in a separate folder: about 25 lines for chunking, a store and a chain, with 9 offline tests that use LangChain's own fake embeddings and a fake model. It saved plumbing, and it gave me none of what this write-up is about: no plan filter, no coverage check, no number check. I asked it four questions once each. It answered the lowest budget line and the total correctly, and it answered "how much was set aside for hiring?" honestly, which my agent mostly did not. I changed too many things at once (the prompt wording, the temperature, chunks instead of whole files) to say why. So the framework changed little; the prompt may have mattered, and that is my next thing to measure.

## Takeaways

1. Prompts are requests, code is a guarantee. Put anything that must hold in code.
2. Same-model self-verification is weak. Deterministic checks are dumb but trustworthy.
3. Every check has blind spots. Know them and say them.
4. Let code print facts. Let the model only write prose around them.
5. Test the control logic offline with a fake model, so you can change it without fear.
6. Replace whole functions rather than patching lines. My worst bugs came from partial edits.
7. A bigger model changes which failures you get, not whether you get them.
8. Compare what the goal asked for with what was retrieved. A check that only compares the answer to its sources cannot see what was never read.
9. After a fix, re-run everything and compare goal by goal. An overall number can rise while two goals break.
10. A fix measured on the goals it was tuned on mostly measures the tuning. Write new goals first and commit them before the run. Even then, reading the failures uses the set up.
11. Fixing one cause moves the failures to the next one. Once my filter stopped deleting correct steps, the remaining failures were the model drawing wrong conclusions from good data, and none of my checks can see those.
12. Measure a new check against the old code on goals you wrote first, and read one log of it working. The comparison showed the gain, and the log showed how it works and where it cannot help.
13. Write the pass rule before you run an experiment. When the result misses it, drop the idea. Choosing a threshold afterwards only fits the data you have already seen.
14. Find where the failure happens before you swap the model. A better summary writer cannot fix what was never read, and a more obedient one copies a bad read faithfully.
15. A pass count can hide a difference that matters. Two setups scored the same, but one stated a false amount every time and the other never did. Read the wrong answers, not only the totals.
16. A check you wrote can hurt too. Log which check triggers a retry, so you can tell when your own safeguard made an answer worse.
17. A framework saves plumbing, not judgment. The checks and the measuring were still mine to write, and one sentence in a prompt may matter more than the library.

## Limits, stated plainly

- The failure rates in sections 7 and 8 come from 21 goals, three runs each, on the 3B only, graded by simple word matching, and the fixes in section 8 were tuned on those same goals. The generalisation numbers in section 9 come from 12 and 10 goals, three runs each, on the 3B only; one run is 3 points on the fresh set, and the 10 goals are mine. The 3B-versus-8B comparison in section 6 is still only four goals, twice each, so I do not claim that either model is better.
- When Ollama is unreachable, the agent says "Nothing was retrieved", which hides the real cause.
- Only the coverage check blocks. The other checks (numbers, sentence overlap, file claims) still flag and allow one retry, but a wrong answer can still reach the reader with a warning under it.
- The plan filter still lets padded "list ..." steps through.
- The superlative check covers only questions about labelled numbers like `Tools: 5000`. A question about a category that is not in the files ("How much was set aside for hiring?") still gets the total, in 6 of 6 of my runs, and the check can flag an honest answer to such a question (reproduced offline on Day 59, where a retry then made an honest answer worse). An embedding-distance check for these goals did not separate real matches from non-matches (section 9).
- Because the planner's file reads are kept when the goal names no file, some answers carry extra, unrelated lines from another file (4 of 30 in the last set).
- The coverage check blocks the answer but does not fix the plan, so the user still has to rephrase and try again. It matches files by name plus a short hand-written alias list, and topics by name, so a goal that describes a file in other words that are not on the list will not trigger it. The plan filter no longer depends on those aliases for goals that name no file, but then the planner's choice of file goes unchecked. Short answers are also skipped by the sentence check.
- I tested one larger local model (8B) on an 8 GB laptop, and one hosted model (Gemini, free tier) for the summary step only, on 10 goals. A hosted model for planning as well, or a different one, might behave differently. I did not use AWS Bedrock.

Code, README, tests and the saved runs are on GitHub: https://github.com/uday29230-cell/local-ai-agent
