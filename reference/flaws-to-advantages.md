# Known flaws in existing approaches, and how Waypoint turns each into a feature

| Flaw found in the field | Waypoint's answer |
|---|---|
| Multi-agent LLM frameworks fail often; the Berkeley MAST study groups failures into spec/design issues, inter-agent misalignment and weak verification (arxiv.org/abs/2503.13657) | Every handoff is a file with evidence; the Supervisor re-runs a check itself; roles cannot self-approve |
| Spec-driven tools: specs do not update themselves and drift from code | Living `STATE.md` + Stop hook that blocks ending a turn when code is newer than state + `wp.py drift` |
| Heavy frameworks (BMAD-style) are rigid and spend a large share of tokens on specs before any code | Three tiers; Tiny tasks skip planning and architecture |
| Spec Kit is greenfield-shaped; brownfield repos need reverse-engineering | Builder bootstraps by reading the repo (`wp.py discover`), never by interviewing the user |
| Skeleton-first generators leave hollow modules that look finished | Architect writes concrete contracts; Tester and Supervisor run `wp.py hollow` |
| Summary-based handoffs lose detail between agents or sessions | File-based handoffs + SessionStart briefing from STATE.md |
| Agents read `.env`, and AI-assisted commits leak secrets at a higher rate | PreToolUse guard on every agent (read, grep, bash, write), secret-pattern scan of written code, `git add -A` guard, Security agent gate |
| `permissions.deny` alone has had enforcement bugs, and hooks can be edited by the agent | Three layers (hook + deny rules + self-protection of hook/settings files); README tells you to add an OS sandbox/secret manager for real isolation |
| Role pipelines have no brake: a failing agent loops | Supervisor circuit breaker: 2 retries per agent per task, then one-screen escalation to the human |
| Developers miss auth, validation, rate limits, cost caps, backups | Planner's stack-filtered blind-spot checklist, max 3 per session |
