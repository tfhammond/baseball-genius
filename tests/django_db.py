"""In-memory SQLite for tests that need Django's database, and the guards that keep them off PostgreSQL.

A test module that uses the database imports `setUpModule` and `tearDownModule`
from here. Under `python -m unittest discover` they build and drop an in-memory
test database; under `manage.py test` the runner below has already built one,
so they do nothing.
"""

import os

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "tests.settings")

import django  # noqa: E402

django.setup()

from django.conf import settings  # noqa: E402
from django.db import connections  # noqa: E402
from django.test.runner import DiscoverRunner  # noqa: E402
from django.test.utils import (  # noqa: E402
    setup_test_environment,
    teardown_test_environment,
)

SQLITE = "django.db.backends.sqlite3"


def refuse_unless_in_memory_sqlite():
    """Raise unless every configured database is in-memory SQLite."""
    for alias, db in settings.DATABASES.items():
        name = str(db.get("NAME", ""))
        if db.get("ENGINE") != SQLITE or not connections[alias].creation.is_in_memory_db(name):
            raise RuntimeError(
                f"Refusing to create test tables on database {alias!r}: tests must use "
                "tests.settings (in-memory SQLite), never the shared PostgreSQL server."
            )


class InMemorySQLiteRunner(DiscoverRunner):
    """Django's test runner, refusing to set up any database that is not in-memory SQLite."""

    def setup_databases(self, **kwargs):
        refuse_unless_in_memory_sqlite()
        return super().setup_databases(**kwargs)


# Under unittest discover: the names to restore, and how many modules are using the database.
_state = {"old_names": None, "users": 0}


def setUpModule():
    refuse_unless_in_memory_sqlite()
    if _state["users"]:
        _state["users"] += 1
        return
    if settings.DATABASES["default"]["NAME"] != ":memory:":
        # manage.py test already built its test database; it also tears it down.
        return
    setup_test_environment()
    old_names = []
    for alias in settings.DATABASES:
        # create_test_db returns the test name; keep the original to restore it.
        old_names.append((alias, connections[alias].settings_dict["NAME"]))
        connections[alias].creation.create_test_db(verbosity=0, autoclobber=True)
    _state["old_names"] = old_names
    _state["users"] = 1


def tearDownModule():
    if not _state["users"]:
        return
    _state["users"] -= 1
    if _state["users"]:
        return
    for alias, old_name in _state["old_names"]:
        connections[alias].creation.destroy_test_db(old_name, verbosity=0)
    _state["old_names"] = None
    teardown_test_environment()
