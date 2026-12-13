---
name: baseball-project
description: "The state and shape of the BatLab project: what is built versus only designed, the four phases and their deliverables, the initial three-week work plan, the stack that is decided (Python 3.12, Django 5.2, PostgreSQL on Neon, DuckDB, uv, pybaseballstats, JavaScript in the browser), the constraints from the requirements (accuracy, response times, security, compatibility), the team's tools (GitHub, Jira board SCRUM, Figma, Discord), the decisions already made, and the questions the documents leave open. Use when asked what phase the project is in, what is due, who is in charge of a piece, whether something was already decided, what the constraints are, whether an idea fits the scope, how big a feature is, or what is still undecided. Also the record of where the specifications disagree with each other."
---

# The project: state, plan, constraints, decisions

Knowledge, read on 2026-12-02 from the documents in `documentation/` and from the repository itself. "What exists", "Chosen, pending team confirmation" and "Not decided" were re-read on 2026-12-05 against the `feature/auth-signup-login-logout` branch, and "What exists" and "Chosen, pending team confirmation" again on 2026-12-12 against PR #12 with `main` merged in. When this skill and the code disagree about what exists, the code is right and this skill is stale; tell `docs-writer`.

## What it is, in one line

A senior project (CECS 491A, Senior Project I) by a team of five: a web application for asking baseball statistics questions in plain language and getting data-backed answers. Product detail is in `baseball-overview`; the pipeline is in `baseball-analysis-guide`.

## What exists in this checkout

| Implemented | Entry point |
|---|---|
| Django administration and authenticated statistical tools | `config/`, `ingestion/queries/http.py` |
| Retrosheet, Lahman, Chadwick, MLB and Baseball Savant acquisition | `ingestion/acquisition/` |
| DuckDB builds, publication, adoption and rollback | `python -m ingestion --help` |
| Statistical queries, research and saved evidence | `ingestion/queries/` |
| Offline tests and release verification | `tests/`, `ingestion/reports/` |
| Accounts: welcome page, signup, login and logout by email, a minimal dashboard (heading and email) | `accounts/`, `templates/`, `static/css/site.css` |
| Health check: `GET /health/`, JSON, no login, database and statistics snapshot checks (SCRUM-119) | `config/health.py` |
| Player and team search API: `GET /api/search/`, partial name matching over the active snapshot | `search/`, `ingestion/queries/search.py` |
| New conversation draft (H28) at `/chat/new/`, login required: the empty chat page with `Send` disabled; the typed draft is kept in this browser, nothing is saved on the server | `conversations/`, `static/js/draft.js` |
| Statistics Organization page (H18) at `/statistics/`, login required: the search box with loading, empty and error states and a selected player or team | `templates/statistics/organization.html`, `static/js/search.js`, `accounts/views.py` |
| Help glossary (F6 / UC 4, SCRUM-134 to 135) at `/help/`, login required, GET only: 4 terms (AVG, OBP, SLG, ERA) with plain-language definitions, an exact case-insensitive abbreviation lookup, and an empty state when nothing matches | `accounts/glossary.py`, `templates/glossary.html`, `accounts/views.py` |
| Browser acceptance tests (F3 to 6 / QA, SCRUM-136 to 140): opt-in Playwright tests in Chromium and Firefox, in the `browser-tests` dependency group, covering signup, login, search and the glossary, success and common failure, against the 2025 Harrison Bader demo sample. Not part of `unittest discover`; the recorded demo is not in PR #13 | `tests/browser_acceptance.py`, `documentation/browser-testing.md` |

The account screens (F4 / UC 1 to 2), Django signup, login and logout (F3 to 5), and the health endpoint (SCRUM-119) are on `main`. So are the search endpoint (PR #8, SCRUM-120), the New Conversation button and blank chat draft (PR #9, SCRUM-126 and SCRUM-127), the sidebar navigation (PR #10, SCRUM-125) and keeping the draft in the browser (PR #11, SCRUM-128). The Statistics Organization page with player and team search (F5, SCRUM-129 to 132) is PR #12, on `main` once it merges; the rest of that screen (league leaders, filters, comparison) remains planned. The Help glossary (F6, SCRUM-134 to 135) and the opt-in browser acceptance tests (SCRUM-136 to 140) are PR #13, on `main` once it merges. Still planned: the conversation agent, other product screens and simulations. The release coverage report documents the current data. [Ingestion documentation](../../../documentation/ingestion/README.md)

## The plan

Sixteen weeks of implementation in four phases of four weeks, each ending in a demonstrable deliverable due at the end of its last week. Week 1 is the first week of implementation; the documents give no calendar date for it.

| Phase | Weeks | Deliverable |
|---|---|---|
| 1 Foundation and Setup | 1 to 4 | Working web application with baseball data loaded, login and signup, player and team search, statistical help, a basic live game display |
| 2 Statistical Query Core | 5 to 8 | Player and team statistics, date and situation filters, generated and sortable tables, a basic single-game simulation |
| 3 AI Analysis and Conversation | 9 to 12 | The AI calls query tools, multi-step analyses, follow-ups, saved history, explained results, a game outcome prediction |
| 4 Advanced Analysis, Visualization, Performance | 13 to 16 | Comparisons, charts, saved preferences, validated answers with acceptable performance, a season simulation |

"Each phase should include tests for the requirements needed." The feature and use case tables are in `baseball-overview/references/product-reference.md`.

### The initial program work plan

A three-week slice (week 1 set up, week 2 load data and connect the app, week 3 test and demo), 400 difficulty points split evenly, 80 per person. The spreadsheet in `documentation/` names the person in charge of each row; read it there rather than from memory, since assignments change.

| Scope | Points | What |
|---|---|---|
| F1 to 2 | 80 | Statcast ingestion and initial DuckDB dataset: load one short date range with pybaseballstats, build player, team, game and pitch tables, verify repeat loads, provide a read-only name lookup |
| F3 to 5 | 80 | Django and PostgreSQL foundation: migrations, Django auth for signup, login and logout, a health endpoint, one search endpoint that calls the name lookup |
| F4 / UC 1 to 2 | 60 | Account screens and app navigation: signup, login, logout interface connected to the endpoints with validation errors; navigation between dashboard, search and help |
| UC 3 | 20 | New conversation screen: a New Conversation action opening a blank chat draft, draft state kept in the browser for the initial demo |
| F5 | 80 | Player and team search interface: the Statistics Organization page connected to the search API, with loading, empty and error states |
| F6 / UC 4 | 20 | Statistical term help: an in-app glossary for AVG, OBP, SLG and ERA, found by abbreviation, with plain-language definitions |
| F3 to 6 / QA | 60 | End-to-end acceptance tests: browser tests for signup, login, search and glossary, success and common failure paths, checked against the demo sample, with the demo recorded |

The dependencies inside it: the search endpoint needs the name lookup; the account screens and the search interface need the endpoints; the acceptance tests need all of them.

## What is decided

- **Stack** (Requirements Specification, compatibility 3, and the setup guides): Python and JavaScript, Django, PostgreSQL and DuckDB, online web hosting, environment control. In the repository: Python 3.12, Django 5.2, psycopg 3, DuckDB 1.x, django-environ, uv with a committed lock.
- **Two databases, two jobs:** PostgreSQL for application records, conversations and analysis metadata; DuckDB for analytical queries over historical statistics.
- **One shared PostgreSQL database**, hosted on Neon, that every teammate connects to with a direct (unpooled) connection. Its URL is private and never committed.
- **One migration owner.** Migrations are merged with their models; applying them to the shared database is coordinated by the repository owner or one designated teammate.
- Baseball Savant downloads use PyPI `pybaseballstats==0.6.5` in the locked optional `ingest` group. Retrosheet, Lahman, Chadwick and MLB have separate adapters.
- Owners build and publish snapshots with `python -m ingestion`. Teammates run `adopt ID --sha256 SHA256 --file PATH` to verify and activate the shared file.
- **Dependencies change as a pair:** `pyproject.toml` and `uv.lock` together.
- **Design reference:** the Figma prototype. Planned architecture: the Design Specification's class diagram and site map.
- **Supported browsers:** desktop Chrome and Firefox are the ones named.

## Chosen, pending team confirmation

Chosen by the authors of the accounts pull request (`feature/auth-signup-login-logout`, 2026-12-05), not yet agreed by the team. Treat them as the current pattern, and raise a disagreement with the product manager rather than changing them in passing.

- **Login by email.** The built-in Django `User`, with the lowercased email stored as both username and email. Answers the use case 2 versus entity-relationship diagram question below for now.
- **Server-rendered Django templates, one plain CSS file** (`static/css/site.css`) **and small plain scripts in `static/js/`**, no framework, no JavaScript library, no build step, no CDN. The scripts are `draft.js` (keeps the new-conversation draft in this browser, PR #11) and `search.js` (the Statistics Organization search box, PR #12). The JSON adapter at `/api/stats/` stays for the statistical tools. Details in `frontend-conventions`.
- **Pages only when their feature is built:** no placeholders. The signed-in sidebar lists `Dashboard`, then each built page (`Statistics Organization`, `Chat Interface`, `Help`) only once its URL name is registered, then `Log out`; see `frontend-conventions`.
- **Signup reveals that an email is already registered**, an accepted trade-off for a clear message.
- **No login rate limiting yet.** `security-auditor` must review it before any public deployment.
- **Before any public deployment, for `/health/`:** each anonymous probe opens a database connection (Neon) and nothing rate-limits it; `CONN_MAX_AGE` and a rate limit are for `devops-engineer` and `security-auditor`. A host health checker that sends an IP address as the Host header gets 400 from `ALLOWED_HOSTS` until the host is configured.
- **No password reset and no email verification yet.**
- **Health check shape** (SCRUM-119, `feature/health-check-endpoint`, 2026-12-07; no document specifies it): `GET` or `HEAD /health/`, no login, `Cache-Control: no-store`, other methods 405. Body `{"status": ..., "checks": {"database": ..., "statistics_snapshot": ...}}`, each check `ok` or `unavailable`. Database down: 503 and `unavailable`. Snapshot `ok` means active, published, present and non-empty; contents not verified. Database up but snapshot not `ok`: 200 and `degraded`, because accounts still work and the statistics tools already report unavailable themselves. No exception text, host, path or version in the body; failures are logged on the server.
- **Search API contract** (`feature/search-endpoint`, 2026-12-07, by the back end lead for Elisha): `GET /api/search/?q=&type=&limit=`, session login with a JSON 401, partial case- and accent-insensitive matching ranked exact, word start, partial, results grouped by Lahman ID with years for telling namesakes apart, no statistics, and a missing snapshot reported as HTTP 200 with `status: "unavailable"` to match `/api/stats/`. Partial matching is a new `search_subjects` beside `resolve_subjects`, which keeps exact matching. Full contract in `backend-conventions`, "Search API".
- **Tests run on in-memory SQLite** through `tests/settings.py`, never against the shared PostgreSQL database; the command is `python -m unittest discover` (see `testing-playbook`).

## Constraints every plan is checked against

From the non-functional requirements:

- **Accuracy:** numbers from retrieved data only; the four kinds of value (historical, live, predicted, simulated) kept distinct; identical inputs give identical results; unverifiable means unavailable.
- **Performance:** player and team statistics in 5 seconds; an ordinary AI answer in 10 (complex analysis may take longer); tables and charts within 10 seconds of the data; 20 simultaneous users.
- **Reliability:** failed API calls, missing statistics and unavailable data are handled without crashing, with an error shown and nothing made up.
- **Security:** hashed passwords; no access to another user's data or conversations; input validated against SQL injection and cross-site scripting; HTTPS for authentication and account data.
- **Usability:** no database knowledge and no special commands needed; simple labels; understandable errors.
- **Scalability:** new statistics, teams and features without a redesign; interface, AI processing and data operations kept as separate, maintainable parts.
- **Compatibility:** the data providers' access rules are followed; analysis and simulations fit the infrastructure.
- **Process:** version control and maintained documentation throughout; tests in every phase.

The pitch names the hard parts in advance: the statistical query engine ("likely will be the most difficult part"), performance for a conversational product, and accuracy ("most important").

## The sprint meeting and Agile tool demonstration

From the course assignment "Sprint Meeting and Agile Tool Demonstration" in `documentation/`, read 2026-12-02. The team holds a sprint meeting with the instructor, run "as if you were a real Agile software development team", on the project's actual progress and the team's actual Jira data, not a hypothetical. The due date is on Canvas and is not in the document.

Agenda, in the assignment's order:

1. **Sprint progress review:** tasks completed, in progress, unfinished.
2. **Task updates:** each team member reports their progress; task statuses are updated in the Agile tool; delays, obstacles and dependencies are discussed.
3. **Problem discussion:** technical or teamwork challenges, possible solutions, and a decision on how to address what is outstanding.
4. **Next sprint planning:** goals, prioritised tasks, a person responsible for each, target completion dates.
5. **Agile tool demonstration**, which must include: the product backlog, the sprint backlog, task assignments, the project progress board, and updating task statuses during the meeting.

Expectations: every team member must participate, and an absent member receives 0 points. Be ready to explain the team's decisions, challenges and next steps. The assignment's own reminder: "The goal is not simply to demonstrate an Agile tool. The goal is to demonstrate how your team applies Agile practices."

Submission: a PDF summary of the sprint meeting. The assignment suggests recording the meeting with an AI tool, with consent, and reviewing and editing the generated summary before submitting.

What this asks of the agents: the product manager's status update (merged work, open pull requests, what is in flight) is the raw material for parts 1 and 2, and it must come from the real git and Jira state. Nothing in the summary may describe work as done that is not on `main` or in an open pull request.

## Team tools

- **GitHub:** collaboration and progress run through the team's [public BatLab repository](../../../documentation/batlab-environment-setup.md#2-clone-and-install-the-locked-python-environment).
- **Jira:** a board on `baseballanalysis.atlassian.net`, project key `SCRUM`. Tasks are assigned there.
- **Figma:** the prototype; access is requested from its owner.
- **Discord:** the team's server, for questions.

Links are in the Developer Guide and the teammate setup guide.

## Not decided in the documents

Ask the team; do not assume.

- The LLM provider, model and conversation integration.
- How the product will present MLB live scores.
- The web host, and whether there will be a staging environment (the Test Specification assumes one).
- The simulation and prediction models.
- Scope of future data expansion. The active snapshot advertises its supported methods and metrics through `describe_capabilities`.
- How the browser talks to Django: provisionally server-rendered templates plus small plain scripts that call JSON endpoints, with no framework or build step (see "Chosen, pending team confirmation"); how chat and tables will do it is open, as is the chart library.
- A linter, a formatter, CI. (The test runner is provisionally `unittest discover` on in-memory SQLite.)
- Who may merge a pull request, and whether a review is required first.
- The calendar date of week 1.

The Requirements Specification lists its own open issues, use case by use case. The ones that block design work:

- **Accounts:** the password policy beyond Django's default validators, session duration, and when email verification, account recovery and login rate limiting are built. (Registration fields are provisionally Email, Password, Confirm password.)
- **Conversations:** whether a signed-out user can hold a temporary conversation at all, and whether an empty conversation is saved.
- **Coverage:** which terms the help covers and whether explanations include formulas; which player and team statistics and which splits are supported; supported date formats and what to do with an incomplete range; how to handle players with the same or an ambiguous name.
- **Results:** how much league-wide data one response shows; the maximum rows and columns of a table; whether column reordering and multi-column sort exist; which chart types exist and whether the user picks; when a table or a chart is the better form.
- **Analysis:** the maximum number of operations in one multi-step analysis; how partial results are handled; which context a follow-up captures.
- **Calculation details:** the level of detail, and the final name of the control.
- **Simulations:** the method, supported inputs, number of runs, how uncertainty is shown, the maximum time per type.
- **Preferences:** which display preferences exist (the Prototype shows appearance, table density and default results) and limits on favourites.
- **Live data:** availability and update frequency.

`baseball-overview/references/use-cases.md` has them against each use case.

## Where the documents disagree

- **Phase placement.** The Feature List puts single-game simulation in phase 2 and conversation history in phase 3; the Requirements Specification's functional requirements put them in phases 3 and 4. Team and player comparison is phase 4 in the Feature List and phase 3 in the functional requirements.
- **Accounts.** The Feature List calls the account "optional"; the User Manual has every user log in to reach the dashboard.
- **Control labels.** `Show Details` (horizontal prototype, use case 19) against `Calculation details` (vertical prototype); `Show chart` against `View Chart`; `Save profile` against `Save Profile`.
- **The data model.** The entity-relationship diagram draws application and baseball tables as one schema with foreign keys between them, while the decided architecture splits them across PostgreSQL and DuckDB. It stores statistics as JSON per player per game, which cannot express a within-game split such as pitcher handedness, while the work plan builds pitch-level tables that can. It draws its own `user` table with a password hash, while the work plan uses Django auth. Identifiers are UUID in the class diagram and `varchar(8)` in the entity-relationship diagram. Details in `baseball-analysis-guide/references/design-reference.md`.
- **Response times.** Comparisons and reopening a conversation are given 1 to 2 seconds in their use cases, while the single-subject answers they are built from are given 5 and 10 seconds, and the general requirement gives an ordinary AI answer 10.
- **Simulation wording.** Use case 14 says a basic simulation is shown "as a prediction"; the functional requirement and the Prototype call it a simulation and keep predictions as a separate feature.
- **Login identifier.** Use case 2 and the User Manual log in with email and password; the entity-relationship diagram also has a username. The accounts branch follows use case 2 (email stored as the username), pending team confirmation.

Quote both sides when one of these matters to a task, and record the team's answer in the product manager's memory.

## Decision log

Decisions made after 2026-12-02 are recorded in `.claude/agent-memory/product-manager/` and summarised here by `docs-writer` when they change a fact above.
