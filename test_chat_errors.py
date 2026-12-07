import requests
import pipeline

passed = 0
failed = 0


def check(name, ok):
    global passed, failed
    if ok:
        passed += 1
        print("PASS", name)
    else:
        failed += 1
        print("FAIL", name)


class FakeResponse:
    def __init__(self, data=None, not_json=False):
        self._data = data
        self._not_json = not_json
        self.text = "<html>oops</html>" if not_json else str(data)

    def json(self):
        if self._not_json:
            raise ValueError("not json")
        return self._data


def with_reply(reply):
    pipeline.requests.post = lambda *args, **kwargs: reply


def request_error_text(call):
    """Returns the error text if the call raises a requests error, otherwise None."""
    try:
        call()
    except requests.exceptions.RequestException as e:
        return str(e)
    except Exception:
        return None
    return None


good = {"role": "assistant", "content": "hi"}
with_reply(FakeResponse({"message": good}))
check("1 a normal reply is returned", pipeline.chat([{"role": "user", "content": "x"}]) == good)

with_reply(FakeResponse({"error": "model requires more system memory"}))
text = request_error_text(lambda: pipeline.chat([]))
check("2 an error reply becomes a request error with the reason", text is not None and "more system memory" in text)

with_reply(FakeResponse({}))
check("3 an empty reply becomes a request error", request_error_text(lambda: pipeline.chat([])) is not None)

with_reply(FakeResponse(not_json=True))
check("4 a reply that is not JSON becomes a request error", request_error_text(lambda: pipeline.chat([])) is not None)

with_reply(FakeResponse({"error": "model requires more system memory"}))
try:
    result = pipeline.make_plan("What is Docker?")
    steps = result[0] if isinstance(result, tuple) else result
    ok = bool(steps)
except Exception:
    ok = False
check("5 planning survives an error reply and falls back", ok)

print()
print(f"{passed}/{passed + failed} passed")