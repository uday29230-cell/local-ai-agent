### Run it as an API

```
uvicorn api:app --port 8000
```

Then send a goal:

```
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/ask -ContentType "application/json" -Body '{"goal":"What is the total budget?"}'
```

The reply is JSON with `answer`, `checks` (the check lines, kept apart from the answer), `checks_ok`, `missing_files`, `ok`, `sources` and the full `log`. `ok` is `false` whenever a file named in the goal is missing, so a caller does not need to read the log. Interactive docs are at `http://127.0.0.1:8000/docs`. The API wraps `run_goal` without changing it: it captures what `run_goal` prints and splits it by its own section markers. It handles one goal at a time. `python test_api.py` tests it with a fake agent, no Ollama needed.