# Browser acceptance tests

The browser suite covers signup, login, player search, and the glossary in Chromium and Firefox. It is separate from `unittest discover`, so the normal offline suite does not need a browser installation.

Install the optional test dependency and browser binaries from the repository root:

```sh
uv lock
uv sync --locked --group browser-tests
uv run --locked --group browser-tests playwright install chromium firefox
sudo .venv/bin/playwright install-deps chromium firefox
```

Run the browser suite with Django's guarded test runner:

```sh
uv run --locked --group browser-tests python manage.py test tests.browser_acceptance
```

The runner uses `tests.settings`, which requires in-memory SQLite. The search browser test uses a temporary in-memory DuckDB fixture seeded from the checked-in 2025 Harrison Bader batting sample. It does not connect to the shared PostgreSQL database or require a published statistics snapshot.
