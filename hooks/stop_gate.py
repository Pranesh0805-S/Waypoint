#!/usr/bin/env python3
"""Waypoint Stop gate: a spec that is not updated is a spec that rots.

Blocks ending the turn when source files changed after .waypoint/STATE.md.
Loop-safe (honours stop_hook_active). Disable with WAYPOINT_GATE=off.
"""
import json
import os
import subprocess
import sys


def main():
    if os.environ.get("WAYPOINT_GATE", "").lower() == "off":
        return 0
    try:
        data = json.load(sys.stdin)
    except Exception:
        data = {}
    if data.get("stop_hook_active"):
        return 0
    root = os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or os.getcwd()
    state = os.path.join(root, ".waypoint", "STATE.md")
    if not os.path.isfile(state):
        return 0
    try:
        out = subprocess.run(["git", "status", "--porcelain"], cwd=root, capture_output=True,
                             text=True, timeout=10).stdout
    except Exception:
        return 0
    t_state = os.path.getmtime(state)
    stale = []
    for line in out.splitlines():
        rel = line[3:].strip().strip('"')
        if " -> " in rel:
            rel = rel.split(" -> ")[-1]
        if rel.startswith((".waypoint/", ".claude/")):
            continue
        p = os.path.join(root, rel)
        if os.path.isfile(p) and os.path.getmtime(p) > t_state:
            stale.append(rel)
    if stale:
        sys.stderr.write(
            "[Waypoint] STATE.md is older than your last changes (%s%s). Before stopping, update "
            ".waypoint/STATE.md: what changed, what is next (top 3), open risks, and write the handoff file. "
            "Keep it short.\n" % (", ".join(stale[:4]), "..." if len(stale) > 4 else ""))
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
