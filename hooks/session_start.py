#!/usr/bin/env python3
"""Waypoint SessionStart hook: injects a tiny 'where we left off' briefing."""
import json
import os
import sys

MAX = 1800


def main():
    root = os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()
    state = os.path.join(root, ".waypoint", "STATE.md")
    if os.path.isfile(state):
        with open(state, "r", encoding="utf-8", errors="ignore") as f:
            body = f.read()
        text = ("WAYPOINT BRIEFING (from .waypoint/STATE.md - trust it, do not re-ask the user what the project is):\n"
                + body.strip()[:MAX]
                + "\n\nRun /waypoint to continue the loop. Security hooks are active: never read or print secrets.")
    else:
        text = ("WAYPOINT is installed but this project has no state yet. Run /waypoint - it auto-discovers the "
                "project from the files, so do not ask the user to describe it.")
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": text}}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
