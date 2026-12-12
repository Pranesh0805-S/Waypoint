#!/usr/bin/env python3
"""Install Waypoint into a project.   python install.py [project_dir]

Idempotent. Backs up .claude/settings.json before merging. Never overwrites .waypoint/ files.
"""
import json
import os
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PY = "python" if os.name == "nt" else "python3"

DENY = ["Read(./.env)", "Read(./.env.local)", "Read(./.env.production)", "Read(./.env.development)",
        "Read(./secrets/**)", "Read(~/.ssh/**)", "Read(~/.aws/**)"]
GITIGNORE = [".env", ".env.*", "!.env.example", "*.pem", "*.key", ".waypoint/security.log"]


def cmd(script):
    return '%s "$CLAUDE_PROJECT_DIR/.claude/hooks/%s"' % (PY, script)


def hook_entries():
    return {
        "PreToolUse": {"matcher": "Read|Grep|Bash|Write|Edit|MultiEdit|NotebookEdit",
                       "hooks": [{"type": "command", "command": cmd("security_guard.py"), "timeout": 15}]},
        "SessionStart": {"hooks": [{"type": "command", "command": cmd("session_start.py"), "timeout": 10}]},
        "Stop": {"hooks": [{"type": "command", "command": cmd("stop_gate.py"), "timeout": 15}]},
    }


def copy_tree(src, dst):
    dst.mkdir(parents=True, exist_ok=True)
    for f in sorted(src.iterdir()):
        if f.is_file():
            shutil.copy2(f, dst / f.name)


def main():
    target = Path(sys.argv[1] if len(sys.argv) > 1 else os.getcwd()).resolve()
    if not target.is_dir():
        sys.exit("not a directory: %s" % target)
    cl = target / ".claude"
    copy_tree(HERE / "agents", cl / "agents")
    copy_tree(HERE / "hooks", cl / "hooks")
    sk = cl / "skills" / "waypoint"
    sk.mkdir(parents=True, exist_ok=True)
    shutil.copy2(HERE / "SKILL.md", sk / "SKILL.md")
    for sub in ("scripts", "reference", "templates"):
        copy_tree(HERE / sub, sk / sub)

    wp = target / ".waypoint"
    (wp / "handoffs").mkdir(parents=True, exist_ok=True)
    for name in ("STATE.md", "PLAN.md", "ARCH.md", "DECISIONS.md", "SECURITY.md"):
        if not (wp / name).exists():
            shutil.copy2(HERE / "templates" / name, wp / name)
    shutil.copy2(HERE / "templates" / "handoff.md", wp / "handoffs" / "_template.md")

    sp = cl / "settings.json"
    cfg = {}
    if sp.exists():
        shutil.copy2(sp, cl / "settings.json.bak-waypoint")
        try:
            cfg = json.loads(sp.read_text(encoding="utf-8"))
        except ValueError:
            sys.exit("%s is not valid JSON - fix it, then re-run (backup saved)." % sp)
    hooks = cfg.setdefault("hooks", {})
    for event, entry in hook_entries().items():
        lst = hooks.setdefault(event, [])
        script = entry["hooks"][0]["command"].split("/")[-1].strip('"')
        if not any(script in json.dumps(e) for e in lst):
            lst.append(entry)
    deny = cfg.setdefault("permissions", {}).setdefault("deny", [])
    deny += [d for d in DENY if d not in deny]
    sp.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")

    gi = target / ".gitignore"
    have = gi.read_text(encoding="utf-8").splitlines() if gi.exists() else []
    add = [x for x in GITIGNORE if x not in have]
    if add:
        with gi.open("a", encoding="utf-8") as f:
            f.write(("\n" if have and have[-1] else "") + "# Waypoint / secrets\n" + "\n".join(add) + "\n")

    print("Waypoint installed in %s" % target)
    print("  agents : builder planner architect tester supervisor security")
    print("  hooks  : security_guard (PreToolUse), session_start, stop_gate")
    print("  state  : .waypoint/   (commit it; security.log is gitignored)")
    print("Next: open Claude Code here and run /waypoint")


if __name__ == "__main__":
    main()
