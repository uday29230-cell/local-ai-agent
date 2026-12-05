import pipeline

passed = 0
failed = 0
asked = []


def check(name, got, expected):
    global passed, failed
    if got == expected:
        passed += 1
        print("PASS", name)
    else:
        failed += 1
        print("FAIL", name, "| expected", expected, "got", got)


def fake(distance):
    def _retrieve(query):
        asked.append(query)
        return distance, "some chunk"
    return _retrieve


def broken(query):
    raise RuntimeError("Ollama is down")


limit = pipeline.KB_GOAL_DISTANCE

check("1 close to the knowledge base",
      pipeline.goal_matches_kb("How do I stop retries?", retrieve=fake(243.0)), True)
check("2 the goal text is what gets searched", asked, ["How do I stop retries?"])
check("3 far from the knowledge base",
      pipeline.goal_matches_kb("What is my spend on tools?", retrieve=fake(403.0)), False)
check("4 exactly at the limit is not a match",
      pipeline.goal_matches_kb("x", retrieve=fake(limit)), False)
check("5 just under the limit is a match",
      pipeline.goal_matches_kb("x", retrieve=fake(limit - 0.1)), True)
check("6 retrieval failure means no match",
      pipeline.goal_matches_kb("x", retrieve=broken), False)

print()
print(f"{passed}/{passed + failed} passed")