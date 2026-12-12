# 2026-12-07: search endpoint (SCRUM-120)

Asked by Elisha (work plan "Eli Mcduffie", owner of F3 to 5), through the main session, to build the search endpoint that Marc's SCRUM-130 search box will call. Branch `feature/search-endpoint`, cut from main after PR #6. Commit only; no push, no PR.

## What was built

- `search/` app (no models, in `INSTALLED_APPS`): `views.py`, `urls.py`, `apps.py`. Route `GET /api/search/?q=&type=&limit=` included from `config/urls.py`.
- `ingestion/queries/search.py`: `search_subjects(service, text, kind, limit, snapshot_id)`. Partial, case- and accent-insensitive (`strip_accents(lower(...))`, `contains`, `starts_with`), text only as a bound parameter, ranked exact, word_start, partial, ties on name then id. Teams grouped per `teamID` with all names, display name from the latest season, first and last season. Players carry debut and finalGame years when those columns exist. Runs through `service._run` and `service.connection`, so pinning, timeouts and unavailable reporting are the service's own. Returns `missing_dataset` instead of `[]` when the name table for the requested kind is absent.
- `Service.resolve_subjects` untouched (exact match); a test pins that.
- Tests: `tests/test_search.py`, 23 tests, in-memory DuckDB fixture with made-up rows via a patched `Service.connection`, and the real catalog in an empty temp folder for the no-snapshot case.
- Docs: "Search API" contract section in `backend-conventions`, a pointer in `frontend-conventions`, `baseball-project` what exists plus a "chosen, pending team confirmation" bullet.

## Decisions and why

- Missing snapshot is HTTP 200 with `status: "unavailable"` plus the `/api/stats/` keys (`delivery`, `analysis`, `reasons`). The brief first said 503; the main session then asked to match `/api/stats/` so Marc handles one shape.
- Partial matching was added because the exact lookup cannot serve a search box ("ohtani" must find Shohei Ohtani). Main session approved it as a new function beside `resolve_subjects`, not a change to it.
- 401 JSON (not a redirect), 405 JSON with `Allow: GET`, 400 JSON with `field` and `message`; unknown or repeated parameters are 400. `never_cache`. `limit` 1 to 25, default 10; `q` 2 to 100 after trim, no control characters.
- `ambiguous` is true when more than one subject matched or the list was truncated; `shares_name` flags namesakes of the same kind.

## Left open

- No live `runserver` check was done; the Django test client covers routing and middleware.
- A request with no snapshot creates `catalog.sqlite3` under `INGESTION_DATA` (inherited from `snapshots.pin`, same as `/api/stats/`).
- No rate limiting on search; `security-auditor` before any public deployment.
- Thomas owns `ingestion/`; the new module is additive there and he should review it.
- `snapshot_id` is returned so a later evidence record can name the data searched.
