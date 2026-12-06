# 2026-12-05: fixes from pr-reviewer on feature/auth-signup-login-logout

Asked by the main session for Elisha, after pr-reviewer reviewed the branch at 182b5c9 (my 1c96a8c plus frontend-lead's styling). Same branch, committed, not pushed.

## Done
- `manage.py test` forces `DJANGO_SETTINGS_MODULE=tests.settings` unless `--settings` is passed. `TEST_RUNNER = "tests.django_db.InMemorySQLiteRunner"` in both `tests/settings.py` and `config/settings.py`. The runner refuses any database that is not in-memory SQLite before Django builds anything, so `--settings=config.settings` is refused too. Proven with the database setup mocked; never run against config.settings.
- `tests/django_db.py` is the shared helper: a DB test module does `from tests.django_db import setUpModule, tearDownModule`. It is reference counted and does nothing under `manage.py test`, which owns the database there.
- My own bug, found while probing: `create_test_db` returns the TEST name, not the old one. I passed it to `destroy_test_db`, so `NAME` stayed at the test name after teardown and a second DB module ran without `testserver` in `ALLOWED_HOSTS` (400s). Fixed by reading `settings_dict["NAME"]` before creating. Pinned in `tests/test_test_guards.py`.
- `EmailLoginView.get_redirect_url` drops a `next` whose path is the login page (it was a 500 for signed-in users).
- Tests added: session key rotates on login and on signup; an IntegrityError from create_user re-renders the duplicate-email error, creates nothing and signs nobody in; an anonymous logout POST ignores an offsite next; both login-loop cases. Both loop tests fail on the old view.

## Lesson
Check what a Django helper returns before using it as a restore value, and probe a two-module run before calling a test helper shared.

## Open
Same as the first entry (signup reveals existing emails, no rate limit, brand text). docs-writer is updating testing-playbook and the conventions for the SQLite test pattern in parallel.
