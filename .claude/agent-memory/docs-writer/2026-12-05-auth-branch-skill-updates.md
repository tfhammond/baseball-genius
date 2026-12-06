# 2026-12-05: skills updated for the accounts branch

**Asked by:** the main session, on behalf of the person working the `feature/auth-signup-login-logout` branch (their name was not passed to me). backend-lead was editing code and tests on the same branch in parallel.

**Branch:** `feature/auth-signup-login-logout` (no push, no PR; the main session owns that).

**Files changed:** `.claude/skills/frontend-conventions/SKILL.md`, `testing-playbook/SKILL.md`, `backend-conventions/SKILL.md`, `baseball-project/SKILL.md`, `baseball-overview/SKILL.md`, `baseball-analysis-guide/SKILL.md`, and `CLAUDE.md` (overview line, stack line, the test command comment, the layout block).

**What and why:**
- Accounts (welcome, signup, login, logout, minimal dashboard) recorded as built on the branch, with the note that it is on `main` only after merge.
- Recorded as "chosen in this PR, pending team confirmation", not as team decisions: email login with the built-in User, server-rendered templates plus one CSS file, pages only when their feature is built, signup reveals an existing email, no login rate limit (security-auditor before public deploy), no password reset or email verification. New section "Chosen, pending team confirmation" in baseball-project; "Accounts" section in backend-conventions.
- Removed every instruction to run `manage.py test` against Postgres. Main command is `python -m unittest discover`; `manage.py test` documented as also safe because of the in-memory SQLite `TEST_RUNNER` in `tests/django_db.py` that backend-lead was adding while I worked (I read their uncommitted diff; I did not run the tests).

**Left open:**
- Agent files still say there is no front end code (`frontend-lead.md` line 19) and that `main` is a skeleton (`backend-lead.md` line 20). I was told to edit only skills and CLAUDE.md, so they need a follow-up.
- The sidebar link reads `Log out` while the prototype label list says `Log Out` (the H42 confirm button does use `Log Out`). Flagged, not changed.
- When the PR merges, drop the "on the branch" qualifiers.
