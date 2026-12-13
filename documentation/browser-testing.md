# Browser acceptance tests

The browser suite covers signup, login, player search, and the glossary in Chromium and Firefox. It is separate from `unittest discover`, so the normal offline suite does not need a browser installation.

Install the optional test dependency and browser binaries from the repository root. `uv.lock` already includes the `browser-tests` group, so there is no `uv lock` step. These two commands are the same in a macOS or Linux terminal and in Windows PowerShell:

```sh
uv sync --locked --group browser-tests
uv run --locked --group browser-tests playwright install chromium firefox
```

On Linux and WSL only, the browsers also need system libraries. Install them once with:

```sh
sudo .venv/bin/playwright install-deps chromium firefox
```

macOS and Windows skip that step; Playwright's browser downloads already include what they need there.

Run the browser suite with Django's guarded test runner:

```sh
uv run --locked --group browser-tests python manage.py test tests.browser_acceptance
```

The runner uses `tests.settings`, which requires in-memory SQLite. The search browser test uses a temporary in-memory DuckDB fixture seeded from the checked-in 2025 Harrison Bader batting sample. It does not connect to the shared PostgreSQL database or require a published statistics snapshot.
