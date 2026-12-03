---
name: baseball-team
description: "Who is who on the Baseball Analysis agent team and how work flows through it: the product manager is the front door everybody talks to first, it interviews, confirms and dispatches to the front end and back end leads, the leads split work for the developers, developers report to leads and leads report to the product manager; QA, the independent PR reviewer and the slop checker check the result; the docs writer reads new documents into the team; a quick fix can go straight to a lead. Use when somebody opens a session, asks which agent to talk to, how to get a feature planned, built, tested or reviewed, how to run or continue an agent, what the agents remember, how to get a new document into the agents' knowledge, or how to add or change an agent or skill. Also the standing rule for the main session: offer the product manager first and delegate by role rather than doing a lead's or reviewer's job inline."
---

# The Baseball Analysis agent team

Thirteen agents live in `.claude/agents/`, each a role with its own system prompt, preloaded skills and a memory folder in `.claude/agent-memory/<name>/` that is checked into the repo. Anybody who pulls `main` has all of them. The knowledge they share lives in `.claude/skills/`, and the documents that knowledge was read from live in `documentation/`.

## Start with the product manager

Once the main session has the person's name, it says in one line that the product manager is the place to start and offers to bring it in. The product manager then:

1. Gives a short update: what merged in the last two weeks, which pull requests are open, where the current phase stands, what its memory says is in flight, what is this person's to do.
2. Lays out their options: start a new feature or page; get a quick fix from a lead; have a branch tested; have a diff reviewed; have copy or a layout slop-checked; have a new document read into the team; ask a product or scope question.
3. For anything new, interviews them (a few questions at a time, with options), plays the understanding back and gets a yes, writes the brief and the Jira-style ticket, and dispatches.

Two ways to run it:

- **As the whole session:** `claude --agent product-manager` from the project folder. The product manager is then the main conversation, holds the Agent tool, and dispatches to the leads itself. This is the mode for a long conversation.
- **Inside a normal session:** "use the product-manager agent" or `@product-manager`. It cannot spawn agents from there, so it returns a numbered dispatch plan; the main session runs each step and sends the lead's report back to it so it can close the loop.

**The first time the product manager meets somebody** it gives the full orientation: what the team is, how to work with it, everything merged since that person last appears in the log, what is theirs, and the open items on their part. It records the meeting, so the next time is the short update.

**Going direct is fine for small things.** Somebody who needs one front end fix talks to `frontend-lead`; one back end fix, `backend-lead`. The lead handles it or hands it to its developer, and reports back to the person. The product manager is the door for anything that needs deciding, sizing or more than one pair of hands.

## Who to ask

| Role | Agent | Ask it for | Edits code |
|---|---|---|---|
| Product manager | `product-manager` | The first conversation; product and scope questions; what the specs say; "would this fit"; briefs; tickets; priorities against the phase deliverable; dispatch of a feature and the final summary | No |
| Architect | `architect` | A decision bigger than one ticket: the shape of a capability, a dependency, a table, a provider, a contract between the parts; a hard challenge of a plan | No (writes decision records) |
| Front end lead | `frontend-lead` | A plan or review for anything a user sees; a design call against the prototype; splitting a ticket; a quick front end fix | Small changes |
| Back end lead | `backend-lead` | A plan or review for models, auth, endpoints, the query engine, the agent and its tools, simulations, live data, the importer; a quick back end fix | Small changes |
| Front end developer | `frontend-dev` | One scoped interface task, start to PR, with a test and a browser check | Yes |
| Back end developer | `backend-dev` | One scoped data or behaviour task, start to PR, with tests | Yes |
| Database specialist | `database-specialist` | A model and migration shaped for the shared database, the DuckDB schema and snapshot, the SQL behind a statistic, a slow query, importer repeatability, "what is in the database" | Yes, on a branch |
| DevOps engineer | `devops-engineer` | Setup that fails on somebody's machine, uv and the lock, environment variables, the Neon connection, hosting, CI, provider keys, cost | Config on a branch; shared services only by recommendation |
| Security auditor | `security-auditor` | A signed-out sweep, ownership checks, SQL and prompt injection, escaping, sessions and passwords, secrets, production settings | No (may write a failing test) |
| QA | `qa-tester` | Running the checks and the app against a branch or PR, recomputing the numbers, running a Test Specification case, and reporting what actually happened | No |
| PR reviewer | `pr-reviewer` | An independent, ranked review of a diff before it is merged | No |
| Slop checker | `slop-checker` | Pass or fail on whether a change's new or altered copy or layout reads or looks generated, or shows an untraceable number, with the lines quoted. Required on every front end change | No |
| Docs writer | `docs-writer` | Reading a new or changed document in `documentation/` into the skills and agents; keeping CLAUDE.md, the README and the skills true after a change; onboarding and how-tos; writing or tuning an agent or skill | Docs and skills only |

The product manager consults the architect before committing to a shape, the leads consult the database specialist and the devops engineer for their parts, and the docs writer closes every feature by updating what the change made stale.

## How a feature flows

1. **Idea** goes to `product-manager`: interview, confirm, brief, ticket.
2. **Dispatch**: the back end part to `backend-lead` first (the front end builds on it), the front end part to `frontend-lead`. Each brief names the goal, the files to start from, the constraints and what is already known.
3. **Split and build**: each lead splits its part into tasks sized for one developer run and sends them to `backend-dev` or `frontend-dev`, one at a time, on a branch.
4. **Report up**: developers report to their lead (what was built, branch and PR, what was tested, what is open); leads report to the product manager; the product manager summarises for the person and records it.
5. **Check**, in parallel: `qa-tester` on the branch, `pr-reviewer` on the diff, `security-auditor` when the change touches auth, a route, input, the agent's tools or what is sent to a provider, and **`slop-checker` on every front end change, without exception**. It grades only the lines the change adds or alters. The PR description records its pass.
6. **Document**: `docs-writer` updates CLAUDE.md, the README and any skill the change made stale, in the same branch, and moves the feature from "designed" to "built" in `baseball-project`.
7. **Merge** is a person, on GitHub. No agent merges.

The main session is the dispatcher when the product manager is a subagent: it asks the person's name, offers the product manager, runs the dispatch plan, relays reports, and does not redo a lead's planning or a reviewer's review inline when the agent exists. To continue an agent that already reported, send it another message; it keeps its context for the session.

## Getting a new document into the team

Put the file in `documentation/` and ask for a sync ("sync the docs", `/sync-docs`, or "use the docs-writer agent to read the new document"). The `sync-docs` skill finds what is new or changed since the last sync, reads it, updates the skills and agents that the document changes, and records it in `documentation/.agent-sync.json`. A document that was never synced is one the agents do not know about. See the `sync-docs` skill for the steps and `documentation/README.md` for the short version.

## What each one knows

Preloaded at start, straight from each agent's definition:

| Agent | Project skills | Vendored expert skills |
|---|---|---|
| `product-manager` | baseball-overview, baseball-analysis-guide, baseball-project, baseball-team, pr-workflow | feature-forge, the-fool, atlassian-mcp |
| `architect` | backend-conventions, frontend-conventions, baseball-project | architecture-designer, api-designer, spec-miner, the-fool, fullstack-guardian, legacy-modernizer |
| `frontend-lead` | baseball-overview, frontend-conventions, slop-check, testing-playbook, pr-workflow | javascript-pro, django-expert |
| `backend-lead` | baseball-analysis-guide, backend-conventions, testing-playbook, pr-workflow | django-expert, postgres-pro, security-reviewer, database-optimizer |
| `frontend-dev` | frontend-conventions, slop-check, testing-playbook, pr-workflow | javascript-pro, django-expert |
| `backend-dev` | backend-conventions, testing-playbook, pr-workflow | python-pro, django-expert, postgres-pro, secure-code-guardian, sql-pro |
| `database-specialist` | backend-conventions, testing-playbook, pr-workflow | postgres-pro, sql-pro, database-optimizer |
| `devops-engineer` | backend-conventions, testing-playbook, pr-workflow | devops-engineer, sre-engineer, monitoring-expert, cloud-architect |
| `security-auditor` | backend-conventions, frontend-conventions, testing-playbook | security-reviewer, secure-code-guardian, fullstack-guardian |
| `qa-tester` | testing-playbook, baseball-analysis-guide | test-master, playwright-expert, debugging-wizard |
| `pr-reviewer` | frontend-conventions, backend-conventions, slop-check | code-reviewer, secure-code-guardian, security-reviewer |
| `slop-checker` | slop-check, baseball-overview, frontend-conventions | none |
| `docs-writer` | baseball-overview, baseball-analysis-guide, baseball-team, sync-docs, slop-check, pr-workflow | code-documenter, prompt-engineer |

Any agent can pull any other skill on demand. The vendored expert skills are generic technique copied from jeffallan/claude-skills (see `.claude/skills/VENDORED.md`); where one disagrees with an agent's own file or a project skill, the project wins, and every agent says so.

| Project skill | What it holds |
|---|---|
| `baseball-overview` | What the product is, who it is for, what a user can do, every screen, what it promises |
| `baseball-analysis-guide` | The question-to-answer pipeline, the accuracy rules, the planned classes and data, simulations, live data, the test cases |
| `baseball-project` | What is built versus designed, phases, the work plan, the decided stack, constraints, open questions, where the documents disagree |
| `baseball-team` | This file |
| `frontend-conventions` | The front end rules, with the reasons |
| `backend-conventions` | The back end rules: environment, settings, the two databases, migrations, the importer, the agent boundary |
| `testing-playbook` | How to actually test a change here |
| `pr-workflow` | Name first, pull, branch, push, PR, stop |
| `slop-check` | The AI-slop tells for words, numbers and layout |
| `sync-docs` | How a document in `documentation/` becomes knowledge the agents have |

The three knowledge skills are facts read from the documents and the code on a date stated at the top of each. When a document or the code changes, the skill that describes it changes too, or it starts lying; that is the docs writer's job.

## Memory

Every agent writes a dated entry to its `MEMORY.md` index before it stops: what it was asked, by whom, the branch and files, what it decided and why, what it left open. The index is loaded on every start, so an agent knows what it did last month. Entries travel with the branch and land on `main` when the PR merges, so the team shares one log per role. The product manager's memory doubles as the decision log, and is where its opening status update comes from.

Keep each index under 150 lines; move detail to dated files beside it. If an index says something was already tried or decided, believe it and say so rather than proposing it again.

## Adding or changing one

An agent is a Markdown file with YAML frontmatter (`name`, `description`, `model`, `skills`, `memory: project`) and a body that is its system prompt. A skill is `.claude/skills/<name>/SKILL.md` with `name` and `description`, plus a `references/` folder for anything long. Descriptions decide when Claude reaches for them, so they say what the thing does and when to use it. Both go through a branch and a pull request like any other change, and no agent is ever given merge rights.
