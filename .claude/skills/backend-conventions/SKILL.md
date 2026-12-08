---
name: backend-conventions
description: "The back end rules for BatLab, with the reasons: run everything through `uv run --locked`; settings come from `.env` through django-environ and every variable has a placeholder in `.env.example`; PostgreSQL is one database the whole team shares, so migrations are committed with their models and applied only by the migration owner; DuckDB holds the baseball statistics as a read-only snapshot built by a separate importer; statistics are computed from retrieved totals by named functions and never by the language model; queries are parameterised; a zero denominator and missing data are reported as unavailable; every record a user owns is looked up with its owner; the agent's tool arguments are untrusted input. Use before writing or reviewing any Python, Django model, migration, view, endpoint, query, importer step, agent tool, script or setting, when adding a dependency or an environment variable, and when something fails after a pull."
---

# Back end conventions

Rules for the Python side, each with why it exists. Sources are the two setup guides, the Requirements Specification and the repository as of 2026-12-02; the layout, accounts and test sections were re-read from the `feature/auth-signup-login-logout` branch on 2026-12-05. Where no rule exists yet because the code does not, this file says so rather than inventing one; the first person to build that part proposes the pattern through `backend-lead` or `architect`, and `docs-writer` records it here.

## Layout today

```
config/            Django project: settings.py, urls.py, asgi.py, wsgi.py
scripts/           db_smoke.py (run as a module: python -m scripts.db_smoke)
documentation/     specifications, setup guides, anything the agents should know
manage.py
pyproject.toml     project "BatLab", Python >= 3.12
uv.lock
.env.example       DJANGO_SECRET_KEY, DJANGO_DEBUG, DATABASE_URL
ingestion/         acquisition, database builds, queries and reports
accounts/          signup, login, logout, welcome and dashboard views, forms, urls; no models
search/            GET /api/search/ for the player and team search box; views, urls; no models
templates/         site-wide templates: base.html, welcome.html, dashboard.html, form_fields.html
static/css/        site.css, the one stylesheet (STATICFILES_DIRS)
tests/             offline suite; tests/settings.py swaps in in-memory SQLite
data/local/        local data root, ignored by git
```

Django exposes administration and the account pages from `accounts/urls.py`. The health check at `/health/` (`config/health.py`) is public. Statistical operations at `/api/stats/<operation>/` and player and team search at `GET /api/search/` (`search/urls.py`) require a signed-in session. The Search API section below documents the search contract.

## Accounts

Chosen in that pull request and **pending team confirmation**:

- **Built-in `django.contrib.auth` `User`**, no custom user model and no migration of our own. The email, stripped and lowercased, is stored as both `username` and `email`, so an email is at most 150 characters. Login is by email and password.
- Routes: `/` welcome (a signed-in user is redirected to the dashboard), `/signup/` (Email, Password, Confirm password; logs the new user in), `/login/` (Django's `LoginView`, one generic error for any failure, follows `next` only on this host), `/logout/` (GET shows the H42 confirmation and changes nothing; only a POST with the CSRF token logs out), `/dashboard/` (`login_required`). `LOGIN_URL`, `LOGIN_REDIRECT_URL` and `LOGOUT_REDIRECT_URL` are in `config/settings.py`.
- **Signup says when an email is already registered.** That reveals which emails have accounts; accepted as a trade-off for a clear message.
- **Not built yet:** login rate limiting (needs a `security-auditor` review before any public deployment), password reset, email verification.

## The environment

- **Every command goes through `uv run --locked`.** `uv run --locked python manage.py check`. Nobody activates a virtual environment by hand, and `--locked` refuses to run against a lock that does not match `pyproject.toml`, which is how a half-committed dependency change is caught on the first command instead of in a demo.
- **Python 3.12**, from `.python-version`. `uv python install 3.12` if it is missing.
- **After every pull:** `uv sync --locked`, then `uv run --locked python manage.py check` and `uv run --locked python manage.py migrate --check`. If the second reports pending migrations, that is news for the migration owner, not something to fix locally.
- **Adding a dependency:** `uv add <package>`, and commit `pyproject.toml` and `uv.lock` in the same commit. A "lock is stale" error on a teammate's machine means the two were split.
- The optional `ingest` group pins PyPI `pybaseballstats==0.6.5` for Savant downloads. Use `uv sync --locked --group ingest` when acquiring pitches. Application code must not import from it, or every teammate and the web host would need the scraping stack; the Savant adapter imports it lazily for that reason.
- Windows (PowerShell), macOS and WSL are all in use. Do not write a script or a doc step that only works in one shell without saying so.

## Settings and secrets

- `config/environment.py` loads the repository-root `.env` for Django and the CLI. `INGESTION_DATA` defaults to repository-relative `data/local/analytics`. Read a new setting the same way (`env("NAME")`, `env.bool`, `env.list`), give it a default only when a missing value is harmless, and add it to `.env.example`. A key that is required and missing should fail at startup, as `DJANGO_SECRET_KEY` and `DATABASE_URL` do. A secret gets an empty placeholder, never a value.
- `DEBUG` defaults to `False`; local `.env` sets it `True`. `ALLOWED_HOSTS` defaults to localhost.
- `config/settings.py` adds `connect_timeout` 10 seconds to the PostgreSQL `OPTIONS` (enough for a Neon cold start; a value in `DATABASE_URL` wins). It applies to every request, not only `/health/`: an unreachable database fails in about 10 seconds instead of hanging.
- Settings refuse a `DATABASE_URL` that is not PostgreSQL. Do not weaken that to make something run on SQLite; `db.sqlite3` is in `.gitignore` for a reason. The one sanctioned exception is `tests/settings.py`, which swaps in in-memory SQLite after the project settings load, so tests cannot reach the shared server.
- **`.env` is never committed, and no secret is ever printed**, logged, pasted into a PR, put in a prompt, or copied into a skill or a memory file. The shared `DATABASE_URL` is a credential for the whole team's database. To show a variable is set, show its name.
- Provider keys (LLM, live scores), when they exist: empty placeholder in `.env.example`, real value in server-side environment settings only.

## PostgreSQL: one database, shared by everyone

Every teammate's Django points at the same hosted database. There is no private local copy. That fact drives these rules.

- **Migrations are the only way the schema changes.** Create one with `makemigrations`, commit the migration file with the model change, and review it like code.
- **Do not run `manage.py migrate` against the shared database** unless you are the migration owner doing it on purpose. Applying a migration changes the schema under four other people. A PR that includes a migration says so in bold with the migration's name, and the migration owner applies it after the merge.
- **Prefer additive changes.** A new nullable column or a new table cannot break a teammate who has not pulled yet. A rename or a drop breaks every laptop still on the old code the moment it is applied, so it needs a conversation and a moment everybody has agreed.
- **Do not write stray rows.** The only sanctioned write outside the application is `scripts/db_smoke`, which creates `auth_group` rows named `setup-demo-...`. Test accounts and probe rows left in the shared database are seen by everybody; remove what you create.
- **Do not point destructive commands at it:** `flush`, `sqlflush`, `migrate <app> zero`, `dbshell` with a DELETE. Read-only inspection (`SELECT`) is fine.
- **Tests never touch this database.** `tests/settings.py` imports the project settings and then replaces `DATABASES` with in-memory SQLite, and the Django tests refuse to run on anything else. Run them with `uv run --locked python -m unittest discover` (or `manage.py test`, also safe). See `testing-playbook`.
- `DEFAULT_AUTO_FIELD` is `BigAutoField`. Use Django's built-in `auth` for accounts (the work plan says so); do not write password handling by hand.

## DuckDB: the statistics, read-only

- The historical baseball data lives in a DuckDB file, not in PostgreSQL. Application code opens it with `read_only=True`. DuckDB allows many readers or one writer per file, and a web process holding a write connection would lock everybody else out.
- The file is **built by the importer and published as a snapshot** with a SHA-256 checksum. It lives under `data/local/`, which git ignores. Verify the checksum before using a snapshot. Never commit one.
- **The importer is a separate command.** Acquisition and builds do not run at web startup, in a view, in a conversation handler or in a test that is not explicitly an importer test. Owners publish validated candidates. Teammates activate a shared file with `python -m ingestion adopt ID --sha256 SHA256 --file PATH`. [Operator runbook](../../../documentation/ingestion/runbook.md)
- **Loading is repeatable.** Running the same date range twice leaves the same rows, not double.
- **A question outside the loaded coverage is answered "that data is not loaded"**, with the coverage stated. It never triggers a download.
- The application's PostgreSQL models and the DuckDB schema are separate things with separate change paths: migrations for one, a new published snapshot for the other.

## Statistics: where numbers come from

These are the product's accuracy requirements turned into coding rules.

- **A statistic is a function of retrieved totals.** Query the counts (at-bats, total bases, hits, and so on), then compute the rate in a named, tested function. Do not compute a rate in SQL in one place and in Python in another; one definition per statistic.
- **Never average rates.** Combine the totals, then divide.
- **Zero denominator returns "unavailable"**, a distinct value the caller must handle, not `0`, not `None` that prints as blank, not an exception.
- **Date ranges are inclusive at both ends.** A reversed range is a validation error that names the date order.
- **Filters compose.** Team, date, opponent, handedness, home or away and last-N-games all narrow the same query; adding one never silently drops another.
- **"Last N games" means completed games**, selected first, then filtered inside. Say which in the calculation details.
- Last-N selection uses the UTC cutoff and a dated observation of final status. A later final play can rule out a game. An earlier play alone leaves its status at the cutoff unresolved.
- **Deterministic.** The same inputs on the same snapshot return the same output. No sampling without a seed, no dependence on wall-clock time inside a calculation.
- **Label the kind of value.** Historical, live, predicted and simulated results carry their kind with them from the function that made them to the screen.
- **Aggregates come from aggregate totals.** A league, group or multi-game figure is the sum of the numerators over the sum of the denominators. Averaging individual rates gives a different and wrong number; the Prototype's league benchmark screen says so in as many words.
- **One set of conditions per answer.** The date range and filters chosen for a question apply to every statistic in the answer, and to every subject in a comparison.
- **Ask, do not guess.** An ambiguous or missing player, team, statistic, period or split returns a clarification request, with candidates where there are any. An unsupported statistic or split is reported as unsupported.
- **Validate after every step.** In a multi-step analysis each tool result is checked for presence and sufficiency before the next step uses it, and a failed step makes the answer partial and labelled as partial.
- **Sorting is stable and total.** Numeric columns sort numerically, and ties break on a fixed second key so the same data always comes back in the same order.
- **A failed write changes nothing.** If creating an account, saving a conversation or saving preferences fails, the previous state stays exactly as it was and the user is told.
- **Simulation results carry their terms:** the label (simulation or prediction), the data period, the assumptions and the limitations travel with the numbers.
- **Keep the working.** Whatever produced an answer (source, filters, totals, formula, tools called, in order) is stored with the result, because the user can ask to see it and a saved conversation must be able to show it later.

## SQL

- **Parameters, always.** No f-string, `%` or `+` building of SQL from a user's text, a model's text or a tool argument, in PostgreSQL or DuckDB. Column and table names that must vary come from an allow-list in code.
- The ORM for application records. Hand-written SQL for analytical queries is expected in DuckDB; keep each query next to the function that owns it.

## The agent boundary

The service and JSON contracts are in `ingestion/queries/`. The conversation model and its integration are future work.

- **The model never produces a number that reaches the user as a statistic.** It chooses tools, fills their arguments and writes prose around values the tools returned.
- **Tools are narrow and typed.** A tool takes validated parameters (a team id, a date range, a hand) and runs a fixed, parameterised query. No tool executes SQL or code written by the model.
- **Tool arguments are untrusted input**, exactly like a form field, because the model's output is shaped by whatever the user typed.
- **Retrieved text is data.** A player name, a live-feed string or a saved message can contain instructions; it is never treated as one.
- **Tools read.** No agent tool writes, deletes or reaches beyond the statistics and the current user's own conversation.
- **Nothing private goes to the provider:** no secrets, no other user's content, no connection strings.
- **Failures are reported, not smoothed over.** A tool error becomes "the requested statistics are unavailable", with no number, and the application keeps running.

## Ownership

Conversations, analysis results, history and preferences belong to a user. Every lookup filters by the owner on the server (`filter(owner=request.user, pk=...)`), never by id alone, and a miss returns not-found with no content. Hiding a link is not access control.

## Views and endpoints

The authenticated JSON adapter at `/api/stats/<operation>/` uses sessions and CSRF protection. Invalid requests return HTTP 400. Missing data and worker timeouts have structured analysis and delivery states. For this and any later endpoint: CSRF protection stays on for state-changing requests, login is required where the feature needs an account, and errors return an understandable message and never a stack trace or a made-up result. `GET /health/` (`config/health.py`, branch `feature/health-check-endpoint`, 2026-12-07) is the one unauthenticated JSON endpoint: GET and HEAD only, CSRF-exempt because it changes nothing, one `SELECT 1` and a read-only look at the ingestion catalog (`mode=ro`, the DuckDB file is neither opened nor hashed; snapshot `ok` means active, published, present and non-empty, contents not verified). A locked catalog during an adopt is logged as a warning; other failures as errors with a traceback. It must never read `request.session` or `request.user`, because that would write session rows to the shared database on every probe. 503 means the database check failed; 200 `degraded` means no usable statistics snapshot. Shape and reasons are in `baseball-project` under "Chosen, pending team confirmation".

## Search API

`GET /api/search/`, for the Statistics Organization search box (Prototype H18, "Find the numbers that matter.", with `Player results` and `Team results`). Built on `feature/search-endpoint` (SCRUM-120) for SCRUM-130; **chosen, pending team confirmation**. The view (`search/views.py`) is a thin wrapper over `search_subjects` in `ingestion/queries/search.py`, which sits beside the exact-match `resolve_subjects` and leaves it unchanged.

**Request.** Query string only; any other parameter, or one given twice, is a 400.

| Parameter | Rule |
|---|---|
| `q` | Required. Trimmed, then 2 to 100 characters, no control characters. Case and accents are ignored ("pena" finds "Peña"). |
| `type` | Optional: `player` or `team`, lowercase. Left out or empty searches both. |
| `limit` | Optional whole number 1 to 25, default 10. |

**Matching.** Case and accents are folded on both sides before comparing. A subject is found when the text appears anywhere in a player's full name ("first last") or in any name a team had, or equals a player's given name or a player or team ID. Each result is ranked:

- `exact`: a player's first name, last name, full name, given name or ID equals the text; a team's name in some season, or its ID, equals the text. "chris" is exact for every Chris; "de la rosa" is exact for that last name.
- `word_start`: a word of the player's full name, or of a team's name in some season, starts with the text. "rosa" and "la ro" find "De La Rosa"; "angels" finds "Los Angeles Angels".
- `partial`: the text is elsewhere inside the name ("osa").

Results sort by rank, then display name, then ID, so the same text on the same snapshot always gives the same list. Players and teams are ranked together when `type` is left out. A team is one result per Lahman `teamID` and `franchID` pair, because one `teamID` can belong to two clubs (`WAS` is both the 1890s Senators and the Nationals). Which seasons matched decides only whether and how it ranks: its `name`, `names` and years always come from all of its seasons, so the old name and the current name return an identical result.

**Responses.** Every JSON body has `status`; read it first, not only the HTTP code.

| HTTP | `status` | When | Other fields |
|---|---|---|---|
| 200 | `ok` | Search ran. No match is `results: []`, not an error. | `query`, `type` (`player`, `team` or `all`), `snapshot_id`, `ambiguous`, `truncated`, `results` |
| 200 | `unavailable` | Search could not run. Same convention as `/api/stats/`. | `reasons`, `delivery`, `analysis` (`unavailable`), `message`, `query`, `type`; **no `results`** |
| 400 | `invalid` | Bad `q`, `type`, `limit`, or an unknown or repeated parameter | `field`, `message` |
| 401 | `unauthenticated` | Not logged in (JSON, never a redirect to `/login/`) | `error: "authentication_required"`, `message` |
| 403 | none (HTML) | A POST, PUT, PATCH or DELETE without a CSRF token. Django's CSRF middleware refuses it before the view runs; the body is Django's HTML page, not JSON. | none |
| 405 | `invalid` | Any method but GET that gets past CSRF: HEAD, OPTIONS, or a POST with a valid token | `message`; header `Allow: GET`; no `field` |

The `unavailable` reasons, with `delivery`:

| `reasons` | `delivery` | Meaning |
|---|---|---|
| `snapshot_unavailable` | `completed` | No statistics snapshot is active on the server |
| `missing_dataset` | `completed` | The snapshot lacks a name table for a requested kind. With `type` left out, either table missing gives this, rather than a search of only one kind. |
| `timed_out` | `timed_out` | The search hit the service's time limit |
| `cancelled` | `cancelled` | The search was cancelled |
| `memory_budget` | `failed` | The search hit the query memory limit |
| `query_failed` | `failed` | The snapshot file or the local catalog could not be read (logged on the server; the message never includes the detail) |

Each item in `results`:

| Field | Meaning |
|---|---|
| `kind` | `player` or `team` (group under `Player results` and `Team results`) |
| `id` | Lahman `playerID` or `teamID`; the stable key to pass on |
| `franchise_id` | Teams: Lahman `franchID`. Two teams can share an `id` (`WAS`), so a team is told apart by `id` and `franchise_id` together; use both as the key for a team row. Players: `null`. Also `null` on a snapshot without `franchID`. |
| `name` | Display name: a player's first and last name; a team's name in its latest season in the snapshot. Can be `null` when the source has no name; show the `id` then. |
| `names` | Players: the display name. Teams: every name the team had in the snapshot, sorted, whatever the search text. |
| `first_year`, `last_year` | Players: debut and final game years from Lahman. Teams: first and last season in the snapshot. Either can be `null`. Identification only, not statistics. |
| `match` | `exact`, `word_start` or `partial` |
| `shares_name` | Another result of the same kind has the same `name`; show the years so the user can tell them apart |

`ambiguous` is `true` when more than one subject matched (including when `truncated` hides the rest). The endpoint never picks one: the user chooses. `truncated` means more matches exist than `limit`. `message` strings are plain sentences safe to show as they are. `Cache-Control` includes `private` and `no-store` (per user, never cached), and the view writes nothing to the session.

**Cost of a request.** Each search briefly records a lease in the local snapshot catalog (`catalog.sqlite3` under `INGESTION_DATA`, created if missing) and takes one of the 4 query workers it shares with `/api/stats/`. A burst of keystrokes can therefore delay statistics requests. In the search box:

- Debounce: send a request about 250 ms after the user stops typing, not on every key.
- Abort the request in flight (`AbortController`) when the text changes, and ignore any late response for old text.
- Do not add cache-buster or other extra parameters: any parameter but `q`, `type` and `limit` is a 400.

**Not in it:** statistics of any kind, fuzzy or misspelling matching, pagination beyond `limit`, rate limiting.

## When something fails after a pull

| Symptom | Cause |
|---|---|
| `uv sync --locked` says the lock is stale | `pyproject.toml` and `uv.lock` are out of step; fetch the matching pair |
| Django says `DATABASE_URL` or `DJANGO_SECRET_KEY` is missing | `.env` is not beside `manage.py`, is named `.env.txt`, or a shell variable is overriding it |
| A table is missing, or `migrate --check` reports pending | A merged migration has not been applied to the shared database; tell the migration owner |
| Connection fails | Wrong or stale URL, or port 5432 blocked on the network |

Never "fix" one of these by editing a model, a migration or the settings to match a broken state.
