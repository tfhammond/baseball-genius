# 2026-12-07: review of `feature/health-check-endpoint` (SCRUM-119)

Asked through the main session; the brief did not name the person (backend-lead's memory records Elisha as the ticket owner). Read-only review of `git diff main...HEAD` at fae7064: `config/health.py`, `config/urls.py`, `tests/test_health.py`, skill edits in `backend-conventions` and `baseball-project`, backend-lead memory.

## Verdict

No merge blockers. Body is fixed strings only, no session or cookie, CSRF-exempt GET/HEAD with 405 otherwise, `no-store`, one `SELECT 1`, catalog opened `mode=ro`, DuckDB never opened. Skills updated in the same PR. No em dashes in the diff.

## Worth doing (raised)

- No connect timeout on the database check: a hung or unreachable Postgres holds a worker until the OS TCP timeout. Needs `connect_timeout` in DATABASES OPTIONS or the URL; a settings decision for devops-engineer.
- `CONN_MAX_AGE` is 0, so every anonymous probe opens a new TLS connection to Neon and keeps the compute awake; probe interval matters for free-tier hours. Unauthenticated, no rate limit; security-auditor before public deployment.
- Snapshot `ok` means "catalog says published and a file exists", not "openable": a 0-byte file passes (the test fixture is one). Say so in the documented shape.
- During an adopt commit (exclusive lock) the check waits 1 s, reports `degraded`, and logs a full ERROR traceback. Consider WARNING without traceback for "database is locked".
- Test gaps: no test that an existing catalog stays byte-identical or that DuckDB is not opened; no non-hex active id case. I verified both by a throwaway probe.

## Preference

- Logic duplicates `snapshots.open_version`; drift risk. `settings.INGESTION_DATA` vs `sources.ROOT` are the same object today.

## Verified

`manage.py check` (tests.settings) clean; `makemigrations --check --dry-run` no changes; `unittest tests.test_health` 17 OK; `unittest discover` 101 OK. Probe (scratchpad, deleted): catalog bytes and mtime unchanged after a check, no journal file, `duckdb.connect` patched to raise was not called; exclusive lock gives `unavailable` after 1.07 s; bad active id gives `unavailable`; missing root not created.

## Not verified

Not run against PostgreSQL (by rule), so the hang and connection reuse after failure are reasoning, not observation. Did not run the dev server.
