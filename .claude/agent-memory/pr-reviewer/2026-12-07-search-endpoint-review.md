# 2026-12-07: review of feature/search-endpoint (SCRUM-120)

Asked by Elisha, through the main session, to review `git diff main...HEAD` at a81d359: `GET /api/search/` (`search/` app) over `search_subjects` in `ingestion/queries/search.py`, tests in `tests/test_search.py`, skill updates (backend-conventions "Search API" contract for Marc, SCRUM-130). Read-only; not committed.

## Ran

- `uv run --locked python -m unittest tests.test_search -v`: 23 OK. `unittest discover`: 107 OK.
- `manage.py check` and `makemigrations --check --dry-run` with tests.settings: clean, no changes.
- Temporary probe tests (created in tests/, deleted after, git status clean): CSRF-enforced POST, HEAD, headers, timeout and OOM bodies, sqlite lock, team fields by query, player word starts, synthetic perf (25k people, 3.2k team rows, in memory: 14 to 37 ms). No real snapshot on this machine, so nothing measured on real data.

## Findings

1. Block: team `name`, `names`, `first_year`, `last_year` are aggregated only over rows matching the text (search.py 59-71, WHERE before GROUP BY). "anaheim" gives LAA as "Los Angeles Angels of Anaheim" 2005 to 2005; "angels" gives "Los Angeles Angels" 2005 to 2016. Contradicts the contract (latest-season name, first and last season in the snapshot).
2. Contract says non-GET is 405 JSON; with CSRF enforced, POST is 403 HTML from CsrfViewMiddleware. test_post_is_405 passes only because the test Client skips CSRF.
3. `unavailable()` hardcodes `delivery: completed`; /api/stats/ reports timed_out, cancelled, failed. `memory_budget` reason missing from contract.
4. sqlite3.OperationalError (catalog lock in `pin`, 30 s timeout) and OSError propagate as HTML 500 (pre-existing in /api/stats/ too).
5. type omitted with one name table missing returns status ok with only the other kind; an empty list there looks like no match. A test pins it.
6. Player word_start ignores words inside multi-word last names; exact includes last and given name but not first name. Contract wording differs.
7. Per keystroke: two SQLite write transactions on the catalog (lease insert and delete), a DuckDB open, one of 4 shared WORKERS. Front end should debounce.

Verified fine: bound parameters only, contains/starts_with so % and _ are literal, validation caps, JSON 401, no statistics, ambiguity flagged, no-snapshot unavailable, read_only DuckDB closed in finally, tests off Postgres and off data/local, no em dashes, no pyproject/uv.lock change, no page or nav.

## Open

Whether Lahman teamID is ever reused across unrelated clubs (would merge them into one result); not checked.
