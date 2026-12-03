# 2026-12-02: review of pull request 4, "Ingestion Pipeline"

**Asked by:** the main session, on behalf of the person working in it. Their name was not passed to me, so it is not recorded here.
**Branch:** `feature/ingestion` into `main`, read from a detached scratch checkout. Read-only: no edits, commits, pushes or GitHub comments.
**Scope:** `ingestion/` (acquisition, database, queries, reports), `tests/`, `config/environment.py`, `config/settings.py`, `config/urls.py`, `pyproject.toml`, `uv.lock`, the `.claude/` and `CLAUDE.md` rename to "BatLab", `AGENTS.md`, committed data under `documentation/ingestion/` and `tests/fixtures/`.

## What I concluded

Recommendation: request changes. Nothing found that is an injection or cross-user read. The blockers are about rules and semantics, not security.

1. The PR rewrites project rules in the skills while renaming (drops "application code must not import the ingest group", "the importer is a separate command", "last N means completed games, say which", the refusal-path test rule, the "most of the product is a design" line in `CLAUDE.md`) and declares the product name decided. Those are team decisions.
2. `competition_scope` silently narrows a season query: a player who played in both leagues, queried with scope `AL`, gets only AL stints back as `complete` and `valid`, and a player with no rows in scope gets a `valid` 0. Reproduced on a synthetic temporary snapshot.
3. Last-N cutoff is the UTC calendar date of the final play, so a night game on the `as_of` date (final play after 00:00 UTC next day) is dropped with no reason code. Reproduced by calling `game_window` directly.
4. Every stats request writes evidence files under `ROOT/users/<pk>/evidence` with no quota or cleanup, and takes a write lock on `catalog.sqlite3` for leases.

## What I checked and found fine

- SQL in `ingestion/queries/*.py` and `ingestion/database/*.py`: every interpolated fragment comes from a code constant or allow-list; request values are bound parameters. CSV headers are validated by `quote()` before use as identifiers.
- Evidence ownership is by per-user directory, ids are `[0-9a-f]{32}` via `re.fullmatch`, so no traversal. A test pins the other-user 404.
- No request path calls `acquire`, `build` or a network client; live and schedule operations read cached receipts only.
- Query side opens DuckDB `read_only=True`; build writes a new file per candidate and publication is a SQLite pointer flip with a checksum check.
- Rates are computed once, in `ingestion/queries/metrics.py`, from pooled components; zero denominator gives `status: undefined`, `value: None`.
- `documentation/.agent-sync.json` entries all exist; one hash (`ingestion/runbook.md`) is stale.

## Not verified

- The test suite, `manage.py check` and the lock check (the main session ran those).
- That `pybaseballstats==0.6.5` still has the private `_utils.statcast_utils._fetch_all_data(..., output_dir=)` the Savant adapter calls. The package was not installed and I did not download it.
- `ingestion/reports/*.py` beyond a grep for dynamic SQL; the content of the large JSON reports beyond sampling.
- CSRF through the real middleware stack (reasoned from the absence of `csrf_exempt`; no test pins it).

## For next time

- The synthetic snapshot recipe in `tests/test_analytics.py` (`Publication.build`) is a quick way to probe the service without any shared resource.
- The local `agent-team` working tree had uncommitted edits to `baseball-project/SKILL.md` and `.agent-sync.json`, both of which this PR also changes; expect a conflict.
