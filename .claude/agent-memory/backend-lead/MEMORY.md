# backend-lead memory

Index of what this agent has done on BatLab. One line per entry, newest first, linking to a dated file beside this one for detail. Keep this file under 150 lines; it is loaded at every start.

## Entries

- 2026-12-02: created, nothing done yet.
- 2026-12-05: signup, login, logout for Elisha on `feature/auth-signup-login-logout`; built-in User with lowercased email as username, no migration; offline tests on in-memory SQLite via `tests/settings.py`. [detail](2026-12-05-auth-signup-login-logout.md)
- 2026-12-05: pr-reviewer fixes on the same branch: `manage.py test` locked to in-memory SQLite (settings switch plus refusing runner), shared `tests/django_db.py`, login redirect-loop 500 fixed, session rotation and signup race tests. [detail](2026-12-05-auth-review-fixes.md)
- 2026-12-07: `GET /health/` for Elisha on `feature/health-check-endpoint` (SCRUM-119); `config/health.py`, database 503 vs snapshot `degraded` 200, read-only catalog check, no session touch. [detail](2026-12-07-health-check-endpoint.md)
- 2026-12-07: pr-reviewer fixes on the same branch: `connect_timeout` 10s, non-empty snapshot file, locked catalog as WARNING, read-only tests. [detail](2026-12-07-health-check-endpoint.md)
- 2026-12-07: search endpoint for Elisha on `feature/search-endpoint` (SCRUM-120): `GET /api/search/` in a `search/` app over a new partial-match `search_subjects` in `ingestion/queries/search.py`; missing snapshot is 200 `status: unavailable` to match `/api/stats/`; contract in backend-conventions "Search API". [detail](2026-12-07-search-endpoint.md)
- 2026-12-07: fixed pr-reviewer's findings on `feature/search-endpoint`: team fields from all seasons (blocking), widened player ranking, missing_dataset for any missing requested table, delivery passed through, catalog errors as query_failed, contract corrected for CSRF 403 and the shared workers. Lesson: test non-GET with `enforce_csrf_checks=True`. [detail](2026-12-07-search-review-fixes.md)
