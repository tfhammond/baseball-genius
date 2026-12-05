# 2026-12-05: signup, login and logout

Asked by Elisha (work plan "Eli Mcduffie", owner of F3 to F5, the Django and PostgreSQL foundation), through the main session. Branch `feature/auth-signup-login-logout`. Committed, not pushed, no PR (the main session's instruction).

## What was built

- `accounts/` app, no models, no migration. Built-in `django.contrib.auth` User; the stripped, lowercased email is stored as both `username` and `email`. `AUTH_USER_MODEL` unchanged.
- Routes: `/` welcome (signed-in users go to `/dashboard/`), `/signup/`, `/login/` (Django `LoginView` with an email form, so `next` is checked by `url_has_allowed_host_and_scheme`), `/logout/` (GET shows the H42 confirmation and changes nothing; POST with CSRF logs out to `/`), `/dashboard/` (login required). `LOGIN_URL`, `LOGIN_REDIRECT_URL`, `LOGOUT_REDIRECT_URL` in settings. `/api/stats/<operation>/` untouched.
- Templates: project `templates/` (`base.html`, `welcome.html`, `dashboard.html`, `form_fields.html`) plus `accounts/templates/accounts/`. Plain structure for frontend-lead to restyle.
- Scope rule from Elisha mid-task: only welcome, signup, login, logout confirmation and a minimal dashboard. Signed-in nav is Dashboard plus Log out. Dashboard is the heading and the user's email, no H07 widgets. No routes or placeholders for unbuilt screens.

## Test pattern (reuse this)

`tests/settings.py` now imports `config.settings` after setting throwaway `DJANGO_SECRET_KEY` and `DATABASE_URL` defaults, then replaces `DATABASES` with in-memory SQLite and uses the MD5 hasher. `tests/test_accounts.py` calls `django.setup()`, refuses to run unless the database is in-memory SQLite, and builds and destroys its own test database with `connection.creation.create_test_db` in `setUpModule`. So `python -m unittest discover` never touches the shared Postgres. `manage.py test` (which would create `test_` on the shared server) was not run and is still unverified.

## Open

- Signup says "An account with this email already exists", which reveals that an email is registered (login does not). Product decision.
- No login rate limiting or lockout.
- Brand text is the Figma's "Baseball Analysis", not BatLab; frontend-lead to confirm.
- No email verification or password reset.
- Dev server and browser not exercised.
