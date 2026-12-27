"""Return a fixed reminder without reading the event or accessing project files."""

import json


def main():
    print(
        json.dumps(
            {
                "hookSpecificOutput": {
                    "hookEventName": "SessionStart",
                    "additionalContext": (
                        "When drafting a project brief, distinguish proposed dates from agreed deadlines."
                    ),
                }
            }
        )
    )


if __name__ == "__main__":
    main()
