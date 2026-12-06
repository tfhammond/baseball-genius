"""Isolated Django settings for the offline suite: no shared database, no provider credentials.

The project settings are imported so the tests exercise the real apps, middleware,
URLs and password validators. The two required variables get throwaway values
first, and DATABASES is then replaced with an in-memory SQLite database, so no
test can reach the team's shared PostgreSQL server.
"""

import os

os.environ.setdefault("DJANGO_SECRET_KEY", "local-test-only")
os.environ.setdefault("DATABASE_URL", "postgres://offline-tests@127.0.0.1:1/unused")

from config.settings import *  # noqa: E402,F403

SECRET_KEY = "local-test-only"
DATABASES = {
    "default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}
}
# A fast hasher keeps signup and login tests quick; production keeps Django's default.
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]

# manage.py test uses this runner, which refuses any database but in-memory SQLite.
TEST_RUNNER = "tests.django_db.InMemorySQLiteRunner"
