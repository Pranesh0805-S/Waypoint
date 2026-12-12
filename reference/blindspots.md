# Blind-spot checklist (planner picks max 3 per session, filtered by stack)

Things that are rarely in the first plan and expensive to add late.

## Always
- Input validation at every boundary (server-side, even if the UI validates)
- One error model: consistent error shape, no stack traces to clients
- `.env.example` kept in sync; startup fails fast on missing env vars
- Tests for the unhappy path, not only the happy one
- README "how to run" that a stranger can follow
- A single command to run lint + tests + build (and CI that runs it)

## Web / full-stack (React, Vite, Next, Express, Node)
- Auth on the server for every route, not just hidden buttons
- Secrets only server-side: no `VITE_`/`NEXT_PUBLIC_` variables holding API keys
- Loading, empty and error states for every fetch
- Rate limiting and request size limits on public endpoints
- CORS locked to known origins; secure, httpOnly cookies
- Pagination on any list that can grow
- Database indexes for the queries you actually run; migrations, not manual edits
- Graceful handling of expired sessions/tokens
- Accessibility basics: labels, focus order, contrast, keyboard use
- Production build tested, not only the dev server

## LLM / AI features (Anthropic, OpenAI, LangChain)
- API calls proxied through your backend; per-user rate and spend limits
- Timeouts, retries with backoff, and a fallback when the model fails
- Prompt-injection stance: model output and retrieved text are untrusted data
- Cost logging (tokens per request) and a hard monthly cap
- Streaming/partial-failure UX; never block the UI on a long call
- Evals: a small fixed set of inputs with expected behaviour, rerun on every prompt change

## Data
- Backups and a restore you have actually tried
- Soft delete vs hard delete decided on purpose
- Timezones stored in UTC

## Mobile (Flutter / React Native)
- Offline and flaky-network behaviour
- Permissions requested at point of use, with a denied path
- Release signing keys kept out of the repo

## Ship
- Health-check endpoint and basic logging with request ids
- Rollback plan; version tags
- Dependency audit (`npm audit` / `pip-audit`) in CI
