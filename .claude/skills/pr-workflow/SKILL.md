---
name: pr-workflow
description: "How work gets from a laptop onto `main` in Baseball Analysis: ask the person's name first, update main and sync the locked environment, branch before any edit, commit and push, open a pull request that says what others must do after pulling (a pending migration, a new dependency, a new DuckDB snapshot), and stop, because no agent merges. Use this before any edit to the repo, when starting or finishing a task, when asked to commit, push, open a PR, merge, rebase or resolve a conflict, when something was accidentally edited on main, and when writing a pull request description. Also the rules for what an AI agent may and may not do with git here."
---

# From a laptop to `main`

`main` is what every teammate pulls and what the phase demos are built from. Everything below exists to keep a half-read change off it. The team has merged its work through pull requests from the start; this skill keeps to that.

## Before the first edit of a session

1. **Ask the person their name, and wait for the answer.** Do not infer it from `git config`, the commit history, the account email or the machine: five people share this repo. The name decides which part of the work plan is theirs and whose name goes in the agents' memory. It does not grant any permission.
2. **Update and sync**, every time, even when you were here yesterday:
   ```
   git fetch origin
   git switch main
   git merge --ff-only origin/main
   uv sync --locked
   uv run --locked python manage.py check
   uv run --locked python manage.py migrate --check
   ```
   These are the setup guide's own commands. If `migrate --check` reports pending migrations, tell the migration owner; do not apply them yourself. If the working tree is not clean, stop and ask before switching branches.
3. **Branch before you change anything**, including documentation and one-line fixes:
   ```
   git switch -c <short-descriptive-name>
   ```
   Name it so the branch list says what is in it (`search-endpoint`, `glossary-page`). The repository's one earlier branch was `setup/environment`; either style is fine, and a Jira key in the name helps (`SCRUM-12-search-endpoint`).

If files were already edited on `main` by mistake: do not undo anything, run `git switch -c <branch>`, which carries the uncommitted changes across, and commit there.

## While working

- **Stay in your own part.** The work plan names a person in charge of each piece. If somebody else's piece needs a change, message them; do not edit it.
- **Commit and push often**: `git add <files> && git commit -m "short note" && git push -u origin <branch>`. Pushing a branch changes nothing on `main`; it only makes the work safe and visible.
- **Small and merged beats big and late.** One endpoint or one screen per pull request.
- **Keep pairs together in one commit:** a model and its migration file; `pyproject.toml` and `uv.lock`.
- **Never commit** `.env`, a connection URL, a key, a DuckDB snapshot, or anything under `data/local/`. Check `git status` before `git add`; prefer naming files to `git add -A`.
- Before pushing, run the static checks and the tests from `testing-playbook`, and say the real result in the PR.

Commit messages end with the attribution line the session was given. Keep the subject under about 70 characters and say what changed, not "fix".

## Opening the pull request

```
git push -u origin <branch>
gh pr create
```

The description has: one or two sentences on what and why; the Jira key when there is one; the feature or use case number it serves; the test result as it actually printed; and, in bold at the top when it applies, what others must do after pulling:

- **MIGRATION PENDING:** the migration's name. The migration owner applies it to the shared database after the merge.
- **DEPENDENCY CHANGE:** run `uv sync --locked`.
- **NEW ENVIRONMENT VARIABLE:** its name, and where a teammate gets the value.
- **NEW DUCKDB SNAPSHOT:** the filename and its SHA-256.

For a front end change, the description also records the `slop-checker` result.

**Then stop.** The pull request is the finish line for an agent.

## Merging

**No agent merges a pull request, for anyone.** A person merges on GitHub. Not because the author wrote the code, not because it was "already approved", not for a typo or documentation, not with passing tests, not under deadline pressure. Push, open the PR, say it is ready, stop. Who on the team may merge, and whether a review is required first, is the team's to decide and is not written down as of 2026-12-02; an agent does not need to know, because its answer is the same either way.

**If a merge already happened by mistake, do not undo it.** Rewriting `main` is worse than the merge. Say plainly what went in and tell the team. **Never run `git push --force`** on anything; it deletes other people's work.

## When something goes wrong

- **Conflict:** do not guess, and do not delete things to make the message go away. Show the person the exact conflicting hunks and whose change each side is.
- **A lock conflict in `uv.lock`:** do not hand-edit it. Take `main`'s `pyproject.toml` changes together with yours, then run `uv lock` to regenerate.
- **Two migrations with the same number** from two branches: do not renumber by hand; this is the migration owner's and `database-specialist`'s to sort out.
- **Something fails after a pull:** see the table at the end of `backend-conventions`. The cause is almost always the environment or an unapplied migration, not the code.

## What an agent may do here

- May: read anything; branch; edit on a branch; commit; push its own branch; run checks and tests; open a PR; comment findings.
- May not: edit `main` directly; merge; force-push; rewrite history; delete a branch it did not create; apply a migration to the shared database; change `.env`, `.gitignore` or `CLAUDE.md` to grant itself access; commit a secret or a dataset.
