import os
import time

import requests

BASE = "https://generativelanguage.googleapis.com/v1beta/models/"
DEFAULT_MODEL = "gemini-3.5-flash-lite"


def to_gemini(messages):
    """Turn Ollama-style messages into a Gemini request body."""
    system_parts = []
    contents = []
    for m in messages:
        text = m.get("content") or ""
        if m.get("role") == "system":
            system_parts.append({"text": text})
        else:
            role = "model" if m.get("role") == "assistant" else "user"
            contents.append({"role": role, "parts": [{"text": text}]})
    body = {"contents": contents}
    if system_parts:
        body["systemInstruction"] = {"parts": system_parts}
    return body


def gemini_chat(messages, post=requests.post, sleep=time.sleep, retries=3, wait=15):
    """Return the reply text. Any failure raises RequestException, like the Ollama calls."""
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        raise requests.exceptions.RequestException("GEMINI_API_KEY is not set")
    model = os.environ.get("GEMINI_MODEL", DEFAULT_MODEL)
    url = f"{BASE}{model}:generateContent"
    for attempt in range(retries + 1):
        response = post(url, headers={"x-goog-api-key": key}, json=to_gemini(messages), timeout=120)
        if response.status_code == 429 and attempt < retries:
            sleep(wait)
            continue
        break
    if response.status_code != 200:
        raise requests.exceptions.RequestException(
            f"Gemini returned HTTP {response.status_code}: {response.text[:150]}")
    try:
        parts = response.json()["candidates"][0]["content"]["parts"]
        return "".join(p.get("text", "") for p in parts)
    except (ValueError, KeyError, IndexError, TypeError):
        raise requests.exceptions.RequestException("Gemini sent a reply with no text: " + response.text[:150])