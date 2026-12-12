# Waypoint

Six agents, one loop, one living state file. Keeps you on track without ever asking "what is your project?".

## Install (inside any project, new or existing)
```
python /path/to/waypoint/install.py
claude
> /waypoint
```
Windows: same commands in PowerShell/Git Bash (the installer writes `python` instead of `python3`).

## What lands in your project
```
.claude/agents/      builder planner architect tester supervisor security
.claude/hooks/       security_guard.py  session_start.py  stop_gate.py
.claude/skills/waypoint/   SKILL.md  scripts/wp.py  reference/  templates/
.waypoint/           STATE.md PLAN.md ARCH.md DECISIONS.md SECURITY.md handoffs/   <- commit these
```

## Checks you can run by hand
```
python .claude/skills/waypoint/scripts/wp.py discover   # what is this project?
python .claude/skills/waypoint/scripts/wp.py hollow     # stubs and empty bodies
python .claude/skills/waypoint/scripts/wp.py drift      # ARCH.md vs real tree
python .claude/hooks/security_guard.py --scan           # secret-shaped strings (values never shown)
```

## Honest limits
- **A hook is a seatbelt, not a vault.** It blocks the common paths (reading `.env`, dumping env, `git add -A` with an unignored secret, writing keys into code, editing the hooks). A determined or obfuscated shell command, or a third-party MCP tool, can still get around it. For real isolation keep real secrets outside the project folder, use a secret manager, and run the agent in a container or devcontainer.
- The guard fails open on malformed hook input, so a bug cannot brick your session. Check `.waypoint/security.log` now and then.
- Claude Code subagents cannot start other subagents, so the `/waypoint` skill conducts and the supervisor only judges.
- The Stop gate asks for a STATE.md update when code is newer than it. Silence it with `WAYPOINT_GATE=off`.
- Scripts and installer were tested on a sample project; I could not run them inside a live Claude Code session here, so do a first run on a throwaway repo.
