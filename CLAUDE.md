# BatLab

A web application for asking baseball statistics questions in plain language and getting answers computed from real data, with the working shown. A five-person senior project, built in four phases. The Python package is `batlab`. The original specifications refer to BatLab as Baseball Analysis or Baseball AI Analyst.

This checkout includes the historical ingestion pipeline, statistical query tools, evidence store and Django adapters. The account pages (welcome, signup, login, logout, a minimal dashboard) are server-rendered templates in `accounts/` and `templates/`, and the dashboard's `Start a Conversation` button opens a blank chat draft in `conversations/` (nothing is sent or saved on the server; the typed draft is kept in the browser by `static/js/draft.js`). The Statistics Organization page at `/statistics/` (`templates/statistics/organization.html`) searches players and teams through `GET /api/search/`, and the Help glossary at `/help/` (`templates/glossary.html`, terms in `accounts/glossary.py`) defines AVG, OBP, SLG and ERA. The conversation agent and the other product screens remain planned. **Most of the product is still a design**: the specifications in `documentation/` describe what is to be built. Always say which one you are describing, the code or the design. [Ingestion guide](ingestion/README.md)

## Before anything else

1. **Ask the person their name and wait for the answer.** Five people share this repo. Do not infer it from git config, the commit history or the machine.
2. **Offer the product manager.** Say in one line that the agent team starts with `product-manager`, and offer to bring it in. It gives a status update and routes the work. A small fix can go straight to `frontend-lead` or `backend-lead`.
3. **Update, sync and branch before any edit**, including documentation:
   ```
   git fetch origin && git switch main && git merge --ff-only origin/main
   uv sync --locked
   git switch -c <short-descriptive-name>
   ```

## Rules that do not bend

- **Never edit `main`.** Branch, commit, push, open a pull request, and stop. **No agent merges, for anyone.** A person merges on GitHub. Never force-push.
- **The PostgreSQL database is shared by the whole team.** Never run `manage.py migrate`, `flush` or any destructive command against it. A migration is committed with its model and applied by the migration owner. Do not leave test rows in it.
- **Never commit or print a secret.** `.env`, the database URL and provider keys stay out of git, out of output, out of prompts, and out of skills and memory.
- **No statistic is ever invented.** A number in an answer, a test, a fixture or a document comes from retrieved data or a stated calculation, or it is labelled illustrative. The language model explains numbers; it never produces them.
- **Unavailable is not zero.** Missing data and a zero denominator are reported as unavailable, never as `0`, never as a guess, never as a crash.
- **Simulated, predicted, live and historical values are labelled and never mixed.**
- **A user sees only their own conversations, history and preferences**, enforced on the server.
- **`pyproject.toml` and `uv.lock` change together.** A model and its migration change together.
- **No em dashes** in anything written here: code comments, copy, commit messages, PR text, memory.
- **Report what you verified and what you did not.** A test you did not run did not pass.

## Commands

Everything runs through `uv run --locked`, from the repository root.

```
uv sync --locked                                        # install the locked environment
uv run --locked python manage.py check                  # Django system check
uv run --locked python manage.py migrate --check        # are migrations pending? (read-only)
uv run --locked python manage.py makemigrations --check --dry-run   # model changed without a migration?
uv run --locked python -m unittest discover             # all tests, on in-memory SQLite (never the shared database)
uv run --locked python manage.py runserver              # http://127.0.0.1:8000
uv run --locked python -m scripts.db_smoke setup-demo-<name> --read-only   # database connectivity
```

`.env` sits beside `manage.py` and holds `DJANGO_SECRET_KEY`, `DJANGO_DEBUG` and `DATABASE_URL`; `.env.example` lists every variable with no values. Setup for a new machine is in `documentation/batlab-environment-setup.md`.

## The stack

Python 3.12, Django 5.2, psycopg 3, django-environ and uv. PostgreSQL holds application records. The ingestion package builds read-only DuckDB snapshots from Retrosheet, Lahman, Chadwick, MLB and Baseball Savant. Savant acquisition uses PyPI `pybaseballstats==0.6.5` in the optional `ingest` group. Django exposes session-authenticated query tools and the pages built so far: server-rendered templates, one stylesheet in `static/css/site.css`, and small plain scripts in `static/js/` with no framework, library, build step or CDN. The scripts are `draft.js` (keeps the new-conversation draft in this browser) and `search.js` (the Statistics Organization search box). The rest of the browser interface and the conversation model are planned.

```
config/           Django project (settings, urls)
accounts/         signup, login, logout, welcome and dashboard
conversations/    the blank new conversation draft (H28); no models yet
templates/        site templates; static/css/site.css is the one stylesheet
scripts/          db_smoke.py
ingestion/        acquisition, database builds, statistical tools and verification
tests/            offline ingestion and HTTP tests
documentation/    specifications and guides; also the agents' source of knowledge
.claude/agents/   the agent team
.claude/skills/   what the agents know
.claude/agent-memory/   what each agent has done, checked in
```

## The agent team

Thirteen agents in `.claude/agents/`. The `baseball-team` skill has the full picture.

| Ask | Agent |
|---|---|
| Where things stand, what to build, what the specs say, a new feature | `product-manager` |
| A decision bigger than one ticket; a challenge to a plan | `architect` |
| Plan, split or review interface work; a quick front end fix | `frontend-lead` |
| Plan, split or review data and behaviour; a quick back end fix | `backend-lead` |
| Build one scoped task | `frontend-dev`, `backend-dev` |
| Models, migrations, the DuckDB schema, the SQL behind a statistic, slow queries | `database-specialist` |
| Setup failures, environment, hosting, CI | `devops-engineer` |
| Auth, ownership, injection, secrets, production settings | `security-auditor` |
| Run it and say what happened | `qa-tester` |
| An independent review of a diff | `pr-reviewer` |
| Does this copy or layout read as generated, or show an untraceable number (required on every front end change) | `slop-checker` |
| Read a new document into the team; keep docs and skills true | `docs-writer` |

When an agent exists for a job, delegate to it rather than doing a lead's planning or a reviewer's review inline.

## Documentation is the agents' source

Put any document the team should know about in `documentation/`, then say "sync the docs". The `sync-docs` skill reads what is new or changed and updates the skills and agents to match, recording each document in `documentation/.agent-sync.json`. A document that was never synced is one the agents do not know. When the code moves past a specification, the skills are updated in the same pull request.

## Where to look

- What the product is and every screen: the `baseball-overview` skill.
- How a question becomes an answer, and the accuracy rules: `baseball-analysis-guide`.
- What is built, the phases, the work plan, what is decided and what is not: `baseball-project`.
- Coding rules: `backend-conventions`, `frontend-conventions`.
- Testing: `testing-playbook`. Git and pull requests: `pr-workflow`.
