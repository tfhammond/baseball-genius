# 2026-12-07: health check endpoint (SCRUM-119)

Asked by Elisha (work plan "Eli Mcduffie", owner of F3 to 5) through the main session. Branch `feature/health-check-endpoint`, cut from main after PR #6. Committed, not pushed, no PR (the main session's instruction).

## What was built

- `config/health.py`: `health` view, routed as `path("health/", health, name="health")` in `config/urls.py`. A view in `config/`, not a new app: no models, nothing to install.
- `tests/test_health.py`: 17 tests on in-memory SQLite and a temporary ingestion root.
- Skills: `backend-conventions` (layout line and Views section), `baseball-project` (what exists, and the shape under "Chosen, pending team confirmation").

## Decisions and why

- No document specifies the shape, so it was decided here and recorded in `baseball-project`.
- `GET`/`HEAD` only (`require_safe`), other methods 405. `csrf_exempt` so a POST gets 405 rather than a CSRF 403; safe because nothing changes. `never_cache` gives `no-store`.
- Body `{"status", "checks": {"database", "statistics_snapshot"}}`, check values `ok` or `unavailable`.
- Database: `SELECT 1` through `django.db.connection`; any exception is logged with `logger.exception` on `config.health` and reported `unavailable`, overall 503.
- Snapshot: open `INGESTION_DATA/catalog.sqlite3` with `mode=ro`, read the active id, require `published=1`, require the file on disk. Did not call `snapshots.active()` because `control()` creates the directory and tables (a write). DuckDB is not opened or hashed (too slow for a probe).
- Missing snapshot: 200 with status `degraded`, not 503. Accounts still work, the stats endpoints already say unavailable, and a host should not restart a working process because a teammate has not adopted data. Elisha's suggested shape had only ok/unavailable; `degraded` was added so a 200 never says "ok" while a check is unavailable.
- Never read `request.session` or `request.user`: sessions live in the shared database. Test asserts one query and zero session rows.

## Verified

check clean; makemigrations no changes; `unittest discover` 101 OK; `manage.py test` 101 OK (skipped=1). Live run on a throwaway SQLite settings module with DEBUG=False: GET 200 degraded, HEAD 200, POST 405, no Set-Cookie, no catalog created. Scratch files deleted.

## Not verified / open

- Not run against the shared PostgreSQL database (by rule). Whether a failed `SELECT 1` leaves the psycopg connection reusable for the next request is Django's `close_if_unusable_or_obsolete`; not exercised.
- No timeout on the database check beyond the driver's connect timeout; a hung database makes the probe hang. Consider `connect_timeout` in the URL when hosting is chosen (devops-engineer).
- A host's health checker may send an IP as Host; `ALLOWED_HOSTS` would then give 400. Hosting decision, not this ticket.
- Team to confirm the shape (pending, listed in baseball-project).

## Follow-up, same day: pr-reviewer fixes (asked by the main session for Elisha)

pr-reviewer found no blockers on fae7064. Fixed on the same branch:

- `connect_timeout` 10 seconds added to PostgreSQL `OPTIONS` in `config/settings.py` with `setdefault`, so a value in `DATABASE_URL` wins and `tests/settings.py` (which replaces `DATABASES`) is unaffected. Applies to every request. Test reads it from `config.settings`.
- Snapshot `ok` now means active, published, present and non-empty; contents not verified. 0-byte case tested.
- Locked catalog (`sqlite3.OperationalError` containing "locked") logs a WARNING with no traceback; other failures keep ERROR with traceback. `CATALOG_TIMEOUT` is a module constant so the test can shorten the wait.
- Read-only tests: catalog SHA-256 and directory listing unchanged after a probe, no journal file; `duckdb.connect` patched to raise and the check still says ok; active id `../x` gives unavailable via `identifier()`.
- Fixture inserts into `versions` by named columns.
- One-line comment in `config/health.py` points at `snapshots.open_version`, whose lookup it mirrors without the catalog writes.
- Left as documented pre-deploy items in `baseball-project` (next to the login rate limit): one Neon connection per anonymous probe with no rate limit (`CONN_MAX_AGE`, rate limiting for devops-engineer and security-auditor), and `ALLOWED_HOSTS` 400 for IP Host headers.

Result: check clean, makemigrations no changes, unittest discover 107 OK, manage.py test 107 OK (skipped=1). Still open: a real Neon failure path not exercised.
