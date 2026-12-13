# pr-reviewer memory

Index of what this agent has done on BatLab. One line per entry, newest first, linking to a dated file beside this one for detail. Keep this file under 150 lines; it is loaded at every start.

## Entries

- 2026-12-02: reviewed pull request 4 "Ingestion Pipeline" (`feature/ingestion`), read-only. Recommended changes: skill rules rewritten during a rename, league scope silently narrowing season totals, UTC last-N cutoff dropping night games, unbounded evidence writes per request. No injection or cross-user read found. Detail: [2026-12-02-pr4-ingestion-pipeline-review.md](2026-12-02-pr4-ingestion-pipeline-review.md) Outcome: the first two were fixed on the branch before merge; the UTC cutoff and the evidence writes are still open.
- 2026-12-02: created, nothing done yet.
- 2026-12-05: reviewed `feature/auth-signup-login-logout` for Elisha, read-only. Tests pass; raised skills not updated in the same PR, `manage.py test` still reaching the shared server, a 500 on the login redirect loop, missing tests for session rotation and the signup race. Detail: [2026-12-05-auth-signup-login-logout-review.md](2026-12-05-auth-signup-login-logout-review.md)
- 2026-12-07: reviewed `feature/health-check-endpoint` (SCRUM-119, fae7064), read-only, not committed. No blockers; raised no DB connect timeout, per-probe Neon connection with no rate limit, snapshot `ok` meaning present not openable, lock wait logged as ERROR, two missing read-only tests. Detail: [2026-12-07-health-check-endpoint-review.md](2026-12-07-health-check-endpoint-review.md)
- 2026-12-07: reviewed `feature/search-endpoint` (SCRUM-120) for Elisha, read-only. Tests pass (23 search, 107 total). Blocking: team name and years aggregated only over rows matching the query. Also raised the 405 contract versus CSRF 403 HTML, hardcoded delivery, uncaught catalog errors, silent half-search when a name table is missing. Detail: [2026-12-07-search-endpoint-review.md](2026-12-07-search-endpoint-review.md)
