import os

import requests

import hosted

passed = 0
total = 0


def check(name, ok):
    global passed, total
    total += 1
    passed += bool(ok)
    print(("PASS " if ok else "FAIL ") + name)


class Resp:
    def __init__(self, status=200, data=None, text=""):
        self.status_code = status
        self._data = data
        self.text = text or str(data)

    def json(self):
        if self._data is None:
            raise ValueError("not json")
        return self._data


def ok_resp(*texts):
    parts = [{"text": t} for t in texts]
    return Resp(200, {"candidates": [{"content": {"parts": parts}}]})


class Recorder:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def __call__(self, url, headers=None, json=None, timeout=None):
        self.calls.append((url, headers, json))
        return self.responses.pop(0)


def error_of(fn):
    try:
        fn()
    except requests.exceptions.RequestException as e:
        return str(e)
    return None


ask = [{"role": "user", "content": "hi"}]
os.environ["GEMINI_API_KEY"] = "test-key"
os.environ.pop("GEMINI_MODEL", None)

msgs = [{"role": "system", "content": "be brief"},
        {"role": "user", "content": "q1"},
        {"role": "assistant", "content": "a1"},
        {"role": "user", "content": "q2"}]
body = hosted.to_gemini(msgs)
check("roles: assistant becomes model", [c["role"] for c in body["contents"]] == ["user", "model", "user"])
check("system message goes to systemInstruction",
      body["systemInstruction"]["parts"][0]["text"] == "be brief" and len(body["contents"]) == 3)

post = Recorder([ok_resp("hello")])
out = hosted.gemini_chat(ask, post=post)
check("returns the text as a string", out == "hello")
check("default model is in the URL", hosted.DEFAULT_MODEL in post.calls[0][0])
check("key is sent in the header", post.calls[0][1]["x-goog-api-key"] == "test-key")

os.environ["GEMINI_MODEL"] = "some-other-model"
post = Recorder([ok_resp("x")])
hosted.gemini_chat(ask, post=post)
check("GEMINI_MODEL overrides the model", "some-other-model" in post.calls[0][0])
os.environ.pop("GEMINI_MODEL")

check("several text parts are joined", hosted.gemini_chat(ask, post=Recorder([ok_resp("a", "b")])) == "ab")

saved = os.environ.pop("GEMINI_API_KEY")
check("no key gives a clear error", "GEMINI_API_KEY" in (error_of(lambda: hosted.gemini_chat(ask, post=Recorder([]))) or ""))
os.environ["GEMINI_API_KEY"] = saved

err = error_of(lambda: hosted.gemini_chat(ask, post=Recorder([Resp(500, None, "server broke")])))
check("HTTP 500 raises and mentions the status", err is not None and "500" in err)

sleeps = []
out = hosted.gemini_chat(ask, post=Recorder([Resp(429, None, "slow down"), ok_resp("later")]), sleep=sleeps.append)
check("429 then success: retried once and returns the text", out == "later" and len(sleeps) == 1)

sleeps = []
err = error_of(lambda: hosted.gemini_chat(ask, post=Recorder([Resp(429, None, "slow")] * 4), sleep=sleeps.append))
check("429 every time: gives up after 3 waits", err is not None and "429" in err and len(sleeps) == 3)

err = error_of(lambda: hosted.gemini_chat(ask, post=Recorder([Resp(200, {"candidates": []}, "blocked")])))
check("200 with no candidates raises", err is not None)

err = error_of(lambda: hosted.gemini_chat(ask, post=Recorder([Resp(200, None, "<html>")])))
check("200 that is not JSON raises", err is not None)

print(f"\n{passed}/{total} passed")