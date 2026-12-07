# backend-lead memory

Index of what this agent has done on BatLab. One line per entry, newest first, linking to a dated file beside this one for detail. Keep this file under 150 lines; it is loaded at every start.

## Entries

- 2026-12-02: created, nothing done yet.
- 2026-12-05: signup, login, logout for Elisha on `feature/auth-signup-login-logout`; built-in User with lowercased email as username, no migration; offline tests on in-memory SQLite via `tests/settings.py`. [detail](2026-12-05-auth-signup-login-logout.md)
- 2026-12-05: pr-reviewer fixes on the same branch: `manage.py test` locked to in-memory SQLite (settings switch plus refusing runner), shared `tests/django_db.py`, login redirect-loop 500 fixed, session rotation and signup race tests. [detail](2026-12-05-auth-review-fixes.md)
- 2026-12-07: `GET /health/` for Elisha on `feature/health-check-endpoint` (SCRUM-119); `config/health.py`, database 503 vs snapshot `degraded` 200, read-only catalog check, no session touch. [detail](2026-12-07-health-check-endpoint.md)
- 2026-12-07: pr-reviewer fixes on the same branch: `connect_timeout` 10s, non-empty snapshot file, locked catalog as WARNING, read-only tests. [detail](2026-12-07-health-check-endpoint.md)
