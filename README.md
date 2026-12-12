<p align="center">
  <img src="assets/waypoint-logo.svg" width="150" alt="Waypoint logo">
</p>

<h1 align="center">Waypoint</h1>

<p align="center"><b>Six AI agents that keep your project on track, without ever asking "what is your project?"</b></p>

<p align="center">
  <a href="assets/brag.mp4"><img src="assets/brag-preview.gif" width="720" alt="Waypoint launch video (click for the full version with sound)"></a>
  <br><sub>Click for the 22-second launch video with sound</sub>
</p>

---

## Why

Every AI coding session starts the same way: the agent has forgotten the project, you re-explain it, the plan drifts, nobody tests, and somewhere a `.env` gets read. Waypoint is a skill plus a small team of subagents that fixes the loop, not just one step of it.

## The loop

```
DISCOVER + BASE -> PLAN -> ARCHITECT -> BUILD -> TEST -> SUPERVISE --PASS--> save state, brief the next session
   (builder)     (planner) (architect) (builder) (tester) (supervisor)
            every step passes the SECURITY gate (hooks always on + security agent)
```

| Role | Job |
|---|---|
| **Builder** | Reads the repo (new or existing), builds only the missing base, then implements the plan |
| **Planner** | Picks this session's tasks, keeps the backlog, flags what you are probably forgetting (auth, validation, rate limits, cost caps) |
| **Architect** | Frontend, then backend, data and infra, with concrete contracts so nothing stays a hollow skeleton |
| **Tester** | Runs the real checks, writes missing tests, scans for stubs, reports command output |
| **Supervisor** | Judges every phase, reassigns failures, escalates to you after 2 retries per agent |
| **Security** | Hooks on every agent block secret reads, env dumps and secrets written into code |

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

## Checks you can run by hand (Python only, no Claude Code needed)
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
- Scripts and installer were tested on a sample project, not yet inside a long live Claude Code session. Do a first run on a throwaway repo.

## Design notes
Why each choice exists, and which weaknesses in existing agent frameworks it answers: [`reference/flaws-to-advantages.md`](reference/flaws-to-advantages.md).
