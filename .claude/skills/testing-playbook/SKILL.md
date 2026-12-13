---
name: testing-playbook
description: "How to test a change to BatLab for real, not just by reading it: sync the locked environment, run the Django checks and the migration check, run the test suite without harming the shared PostgreSQL database, build a small DuckDB fixture with known totals and recompute the expected statistic by hand, start the dev server, check the page in the browser and read the console, run a case from the Test Specification, and clean up afterwards. Use whenever asked to test, verify, QA, reproduce, check a pull request, confirm a fix works, run the tests, start the app, look at a page in the browser, or rehearse a demo."
---

# Testing a change for real

Reading a diff is not testing it. This is the sequence that catches what reading misses, in the order that wastes the least time. All commands run from the repository root. Say what you ran and what it printed; never report a pass you did not see.

**The test command is `uv run --locked python -m unittest discover`.** It runs the ingestion suite (temporary DuckDB files, local catalogs) and the Django tests, which use `tests/settings.py`: it imports `config.settings`, then replaces `DATABASES` with in-memory SQLite and uses a fast test-only password hasher. `uv run --locked python manage.py test` is also safe: `manage.py` switches to `tests.settings` for `test`, and the `TEST_RUNNER` (`tests/django_db.py`, set in both `config/settings.py` and `tests/settings.py`) refuses to start unless every database is in-memory SQLite. No test ever reaches the shared PostgreSQL database. Run `uv run --locked python manage.py check` for Django. Release verification compares membership, outcomes and tracking coverage to retained data and checked-in baselines. [Verification commands](../../../documentation/ingestion/runbook.md) Nothing runs in CI yet. Adding pytest, Playwright or any other test dependency is a dependency change and goes through `backend-lead`.

## 1. Static checks, a minute

```
uv sync --locked
uv run --locked python manage.py check
uv run --locked python manage.py migrate --check
uv run --locked python manage.py makemigrations --check --dry-run
```

- `check` should report no issues.
- `migrate --check` exits non-zero when a migration has not been applied to the database you are pointed at. On a branch that adds a migration, that is expected and is the migration owner's to resolve; say so, do not run `migrate`.
- `makemigrations --check --dry-run` exits non-zero when a model changed without its migration file. That is a defect in the branch.

There is no linter or type checker configured. Do not report one as passing.

## 2. The databases, and why to be careful

**PostgreSQL is shared.** `DATABASE_URL` in `.env` points every teammate at the same hosted database. A row you insert is in everybody's database; a table you alter is altered for everybody.

- Do not create accounts, conversations or probe rows there unless the test is specifically about the shared database, and remove every one you create. Prefix throwaway names (`qa-<date>-...`) so one filter finds them all.
- `scripts/db_smoke` is the sanctioned connectivity check: `uv run --locked python -m scripts.db_smoke setup-demo-<name>` writes one `auth_group` row and reads it back; add `--read-only` to read without writing.
- **Tests never run against PostgreSQL.** The suite's settings swap in in-memory SQLite, and Django tests refuse to start on anything else. If a test run ever reports a PostgreSQL connection, a `test_` database being created, or `DATABASE_URL` being used, stop and report it to `backend-lead`; do not point the tests at the shared server, do not pass `--settings=config.settings`, and do not weaken the guard.
- Never run `flush`, `migrate`, or `migrate <app> zero` against the shared database as part of testing.

**DuckDB is a file.** Tests of statistics do not need the published snapshot and should not depend on it. Build a small fixture database in a temporary directory with the handful of rows the test needs, and open the real snapshot read-only only for a check that is about real data.

## 3. Testing a statistic

This is the part that matters most, because a plausible wrong number is the product's worst failure.

1. Put a small, known set of rows in a temporary DuckDB database. The Test Specification's fixture is the standard one (four batting records, 10 at-bats each; see `baseball-analysis-guide/references/test-cases.md`).
2. Work out the expected value **by hand from the totals** and write the arithmetic in the test (`7 / 10`), not just the result.
3. Call the function and compare.
4. Always cover the edges: both date boundaries included and the days either side excluded; a reversed range rejected; zero at-bats reported as unavailable with no exception; all filters applied together; a follow-up that changes exactly one filter.
5. Run it twice. The same inputs must give the same output.

When checking an answer in the running app, recompute it yourself from the same totals the calculation-details view shows, and confirm the text, the table and the chart all show the same value.

## 4. Unit and module tests

```
uv run --locked python -m unittest discover                       # everything
uv run --locked python -m unittest tests.test_accounts            # one module
uv run --locked python -m unittest tests.test_accounts.<TestCase>.<test_name>
uv run --locked python manage.py test                             # also safe, same in-memory database
```

All tests live in `tests/`: account tests in `tests/test_accounts.py`, ingestion and HTTP regressions beside them. A test that needs Django's database uses the shared setup helper in `tests/django_db.py` rather than building its own. Ingestion regressions exercise the public service and CLI. Cover verified results, invalid inputs, missing data and publication as applicable. A new behaviour gets a test beside it, including its refusal path (the wrong owner, the bad input, the missing data). For a focused probe, write a temporary test file, run it, then delete it and confirm `git status --short` is clean. Do not leave probes behind.

External services are never called from a test. The LLM, the live-score provider and `pybaseballstats` are replaced with test doubles that return fixed responses, including a timeout and an error (MOD-05 and INT-03 are written this way).

## 5. The dev server

```
uv run --locked python manage.py runserver
```

It listens on `http://127.0.0.1:8000`. Wait for the "Starting development server" line, then `curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:8000/admin/` should print `302` (a redirect to the admin login), and with the account pages in place `/` prints `200` signed out (the welcome page) and `/dashboard/` prints `302` (a redirect to `/login/`). A missing table error after a pull means a merged migration has not been applied to the shared database; that is not a bug in the branch, and the fix is the migration owner's.

## 6. In the browser

Use the Chrome tools (load them in one ToolSearch call, get tab context, open a new tab, close it when done). Check, at minimum:

- The page the change touches, against its Prototype figure, with the labels word for word.
- The states beyond the happy path: loading, empty, error, unavailable data, a validation failure.
- For anything behind login: signed out (it should refuse), signed in as the owner, and signed in as a different account asking for the first account's item by id.
- The console, filtered on `error|warn`, after a fresh load.
- Firefox as well as Chrome when layout or JavaScript behaviour is new.

The opt-in browser acceptance suite is documented in [`documentation/browser-testing.md`](../../../documentation/browser-testing.md). It runs with the guarded Django test runner and the `browser-tests` dependency group; keep it separate from `unittest discover` so the offline suite does not require browser binaries.

Read exact text and ordering with `find` or `read_page` rather than guessing from a screenshot.

## 7. Running a Test Specification case

The 25 cases (UNIT, MOD, INT, SYS, ACC) are the team's own definition of "works". When a feature has a case, run its steps as written and compare with its expected outcome, quoting both. Several system and acceptance cases need a staging environment or fixtures that do not exist yet; report those as "could not run" with the reason, never as passed.

## 8. Clean up

Stop the dev server (kill the process listening on 8000). Delete temporary test files and fixture databases. Remove every throwaway row you created in the shared database and confirm with a query that none is left. Return to the branch you started on. `git status --short` must be empty of anything you did not mean to keep. Report what you cleaned up along with what you found.

## Reporting

Lead with the verdict, then evidence: exact counts from the test run, the hand calculation beside each statistic, what each browser check showed, console state, anything you could not verify and why. If something failed, paste the output. Do not round "I read the code" up to "it works".
