from tools import setup, list_files
from agent import run_goal

MAX_GOAL_LENGTH = 500

EXAMPLES = [
    "Check my budget file and my todo list, then tell me what is left to do.",
    "Explain what AWS Glue is and what PySpark is.",
    "Read the file plans.txt and summarize it.",
    "Read budget.txt and plans.txt and tell me the total.",
]

MENU = """
=== Local AI Agent ===
 1. Type your own goal
 2. Run an example goal
 3. List the files in the workspace
 4. Quit
"""


def run_safely(goal):
    """Run one goal. A crash or Ctrl+C returns to the menu instead of exiting."""
    try:
        run_goal(goal)
    except KeyboardInterrupt:
        print("\nStopped by you.")
    except Exception as e:
        print(f"\nSomething went wrong: {type(e).__name__}: {e}")
        print("If this says Connection refused, Ollama may be updating. Check 'ollama list'.")


def main():
    setup()
    while True:
        print(MENU)
        try:
            choice = input("Choose 1-4: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nBye.")
            return

        if choice == "1":
            goal = input("Your goal: ").strip()
            if not goal:
                print("Nothing entered.")
            elif len(goal) > MAX_GOAL_LENGTH:
                print(f"That goal is {len(goal)} characters. Please keep it under {MAX_GOAL_LENGTH}.")
            else:
                run_safely(goal)
        elif choice == "2":
            for i, g in enumerate(EXAMPLES, 1):
                print(f"  {i}. {g}")
            pick = input("Which example (1-4)? ").strip()
            if pick.isdigit() and 1 <= int(pick) <= len(EXAMPLES):
                run_safely(EXAMPLES[int(pick) - 1])
            else:
                print("Not a valid choice.")
        elif choice == "3":
            print("Files:", list_files())
        elif choice == "4":
            print("Bye.")
            return
        else:
            print("Please type 1, 2, 3 or 4.")


if __name__ == "__main__":
    main()