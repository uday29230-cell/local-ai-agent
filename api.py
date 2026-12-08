import io
import re
from contextlib import asynccontextmanager, redirect_stdout
from threading import Lock

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from tools import setup
from agent import run_goal

MAX_GOAL_LENGTH = 500
FINAL_MARK = "FINAL ANSWER (written by the model from the raw tool output):\n"
SOURCES_MARK = "\nSOURCES (raw tool output, printed by code):"
CHECKS_START = re.compile(r"^\[(?:Retry \d+\]|Sentence check)", re.M)
MISSING_RE = re.compile(
    r"^(?:Pre-check \(done by code\): not in the workspace|"
    r"\[Added by code\] Not found in the workspace): (.+)$", re.M)
NOTICE_RE = re.compile(r"^\[Added by code\] Not found in the workspace: .+$", re.M)

# redirect_stdout is process-wide, so handle one goal at a time.
lock = Lock()


@asynccontextmanager
async def lifespan(app):
    setup()
    yield


app = FastAPI(title="Local AI Agent", lifespan=lifespan)


class Ask(BaseModel):
    goal: str


def split_output(log):
    """Return (answer, checks, sources) from the printed log."""
    answer = checks = sources = None
    if FINAL_MARK in log:
        rest = log.split(FINAL_MARK, 1)[1]
        if SOURCES_MARK in rest:
            rest, sources = rest.split(SOURCES_MARK, 1)
            sources = sources.strip() or None
        m = CHECKS_START.search(rest)
        if m:
            checks = rest[m.start():].strip()
            rest = rest[:m.start()]
        answer = rest.strip()
    return answer, checks, sources


def checks_pass(checks):
    if checks is None:
        return None
    return ("[Precise checks: all OK]" in checks
            and "[Coverage check (goal vs. what was read): OK]" in checks)


def find_missing(log):
    m = MISSING_RE.search(log)
    if not m:
        return []
    return [n.strip() for n in m.group(1).split(",") if n.strip()]


def strip_notice(sources):
    if not sources:
        return sources
    return NOTICE_RE.sub("", sources).strip() or None


@app.post("/ask")
def ask(body: Ask):
    goal = body.goal.strip()
    if not goal:
        raise HTTPException(status_code=400, detail="goal is empty")
    if len(goal) > MAX_GOAL_LENGTH:
        raise HTTPException(status_code=400, detail=f"goal is longer than {MAX_GOAL_LENGTH} characters")

    buffer = io.StringIO()
    with lock:
        try:
            with redirect_stdout(buffer):
                run_goal(goal)
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"{type(e).__name__}: {e}")

    log = buffer.getvalue()
    answer, checks, sources = split_output(log)
    sources = strip_notice(sources)
    missing_files = find_missing(log)
    checks_ok = checks_pass(checks)
    ok = False if missing_files else checks_ok
    return {"goal": goal, "answer": answer, "checks": checks, "checks_ok": checks_ok,
            "missing_files": missing_files, "ok": ok, "sources": sources, "log": log}


@app.get("/health")
def health():
    return {"status": "ok"}