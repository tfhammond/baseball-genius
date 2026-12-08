"""GET /health/, run against an in-memory SQLite database and a temporary ingestion root.

No test here reaches the shared PostgreSQL server (see tests/django_db.py) or
the real local snapshot: every snapshot case builds its own catalog in a
temporary directory.
"""

import hashlib
import sqlite3
import tempfile
import uuid
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from tests.django_db import setUpModule, tearDownModule  # noqa: F401  (unittest module fixtures)

from django.db import OperationalError  # noqa: E402
from django.test import TestCase, override_settings  # noqa: E402

from ingestion.database.snapshots import control, path_for  # noqa: E402

# Looks like a credential so a leak into the body would be caught by the assertions.
LEAKY_ERROR = "could not connect to postgres://batlab:hunter2@db.internal.example:5432/app"


@contextmanager
def broken_database(exc=None):
    """Replace the view's database connection with one whose cursor raises."""
    with patch("config.health.connection") as fake:
        fake.cursor.side_effect = exc or OperationalError(LEAKY_ERROR)
        yield


def publish_fixture_snapshot(root, *, published=1, with_file=True, contents=b"fixture, not a real DuckDB file"):
    """Write a catalog in `root` naming one active snapshot, the way adopt leaves it.

    The snapshot file is placeholder bytes: the check only looks at presence and size.
    """
    version = uuid.uuid4().hex
    with control(root) as db:
        db.execute(
            "insert into versions(id, base, checksum, published) values(?,?,?,?)",
            (version, 0, "0" * 64, published),
        )
        db.execute("update active set generation=1, id=?", (version,))
    if with_file:
        path = path_for(root, version)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(contents)
    return version


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class HealthCase(TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        override = override_settings(INGESTION_DATA=self.root)
        override.enable()
        self.addCleanup(override.disable)
        self.addCleanup(self.tmp.cleanup)


class Healthy(HealthCase):
    def setUp(self):
        super().setUp()
        publish_fixture_snapshot(self.root)

    def test_ok_with_both_checks(self):
        response = self.client.get("/health/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/json")
        self.assertEqual(
            response.json(),
            {"status": "ok", "checks": {"database": "ok", "statistics_snapshot": "ok"}},
        )

    def test_not_cached(self):
        response = self.client.get("/health/")
        self.assertIn("no-store", response["Cache-Control"])

    def test_head_is_allowed(self):
        self.assertEqual(self.client.head("/health/").status_code, 200)

    def test_needs_no_login_and_sets_no_cookie(self):
        response = self.client.get("/health/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.cookies), 0)
        self.assertNotIn("Set-Cookie", response.headers)

    def test_one_read_only_query_and_no_session_row(self):
        from django.contrib.sessions.models import Session

        with self.assertNumQueries(1):
            self.client.get("/health/")
        self.assertEqual(Session.objects.count(), 0)

    def test_same_answer_twice(self):
        first = self.client.get("/health/").json()
        self.assertEqual(first, self.client.get("/health/").json())

    def test_works_with_debug_off(self):
        with self.settings(DEBUG=False):
            self.assertEqual(self.client.get("/health/").status_code, 200)


class ReadOnly(HealthCase):
    """The snapshot check must not change the catalog or open the DuckDB file."""

    def test_catalog_bytes_unchanged_and_no_journal_left(self):
        publish_fixture_snapshot(self.root)
        catalog = self.root / "catalog.sqlite3"
        before = digest(catalog)
        listing = sorted(p.name for p in self.root.iterdir())
        self.assertEqual(self.client.get("/health/").status_code, 200)
        self.assertEqual(digest(catalog), before)
        self.assertEqual(sorted(p.name for p in self.root.iterdir()), listing)
        self.assertFalse(any(self.root.glob("catalog.sqlite3-*")))

    def test_duckdb_is_never_opened(self):
        publish_fixture_snapshot(self.root)
        with patch("duckdb.connect", side_effect=AssertionError("DuckDB opened")):
            response = self.client.get("/health/")
        self.assertEqual(response.json()["checks"]["statistics_snapshot"], "ok")


class DatabaseSettings(TestCase):
    def test_project_settings_set_a_connect_timeout(self):
        from config import settings as project

        self.assertEqual(project.DATABASES["default"]["OPTIONS"]["connect_timeout"], 10)


class Methods(HealthCase):
    def test_post_is_405_not_403_even_with_csrf_enforced(self):
        from django.test import Client

        client = Client(enforce_csrf_checks=True)
        for method in (client.post, client.put, client.delete, client.patch):
            response = method("/health/")
            self.assertEqual(response.status_code, 405, method.__name__)
            self.assertEqual(sorted(response["Allow"].split(", ")), ["GET", "HEAD"])


class DatabaseDown(HealthCase):
    def setUp(self):
        super().setUp()
        publish_fixture_snapshot(self.root)
        self.enterContext(broken_database())

    def test_503_with_a_safe_body(self):
        with self.assertLogs("config.health", level="ERROR") as logs:
            response = self.client.get("/health/")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(
            response.json(),
            {
                "status": "unavailable",
                "checks": {"database": "unavailable", "statistics_snapshot": "ok"},
            },
        )
        # The failure is logged on the server, with the traceback.
        self.assertIn("database query failed", logs.output[0])
        self.assertIn("OperationalError", logs.output[0])

    def test_no_exception_text_or_secret_in_the_body(self):
        with self.assertLogs("config.health", level="ERROR"):
            body = self.client.get("/health/").content.decode()
        for leak in ("hunter2", "postgres://", "db.internal", "5432", "OperationalError", "Traceback", str(self.root)):
            self.assertNotIn(leak, body)
        self.assertNotIn("Set-Cookie", self.client.get("/health/").headers)

    def test_any_exception_is_caught(self):
        with broken_database(RuntimeError(LEAKY_ERROR)):
            with self.assertLogs("config.health", level="ERROR"):
                response = self.client.get("/health/")
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("hunter2", response.content.decode())


class SnapshotUnavailable(HealthCase):
    """A missing snapshot is reported, not hidden, and does not take the process down."""

    def assert_degraded(self):
        response = self.client.get("/health/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {
                "status": "degraded",
                "checks": {"database": "ok", "statistics_snapshot": "unavailable"},
            },
        )
        return response

    def test_no_catalog(self):
        self.assert_degraded()
        # The check is read-only: it must not create the catalog it looked for.
        self.assertFalse((self.root / "catalog.sqlite3").exists())

    def test_catalog_with_nothing_active(self):
        with control(self.root):
            pass
        self.assert_degraded()

    def test_active_snapshot_not_published(self):
        publish_fixture_snapshot(self.root, published=0)
        self.assert_degraded()

    def test_published_snapshot_file_missing(self):
        publish_fixture_snapshot(self.root, with_file=False)
        self.assert_degraded()

    def test_empty_snapshot_file(self):
        publish_fixture_snapshot(self.root, contents=b"")
        self.assert_degraded()

    def test_active_id_that_is_a_path_is_rejected(self):
        with control(self.root) as db:
            db.execute(
                "insert into versions(id, base, checksum, published) values(?,?,?,?)",
                ("../x", 0, "0" * 64, 1),
            )
            db.execute("update active set generation=1, id=?", ("../x",))
        with self.assertLogs("config.health", level="ERROR"):
            response = self.assert_degraded()
        self.assertNotIn("../x", response.content.decode())

    def test_locked_catalog_is_a_warning_without_traceback(self):
        publish_fixture_snapshot(self.root)
        holder = sqlite3.connect(self.root / "catalog.sqlite3")
        self.addCleanup(holder.close)
        holder.execute("begin exclusive")
        self.addCleanup(holder.rollback)
        with patch("config.health.CATALOG_TIMEOUT", 0.05):
            with self.assertLogs("config.health", level="WARNING") as logs:
                self.assert_degraded()
        self.assertEqual([r.levelname for r in logs.records], ["WARNING"])
        self.assertIn("locked", logs.output[0])
        self.assertIsNone(logs.records[0].exc_info)

    def test_unreadable_catalog_is_logged_not_shown(self):
        (self.root / "catalog.sqlite3").write_bytes(b"not a sqlite database")
        with self.assertLogs("config.health", level="ERROR"):
            response = self.assert_degraded()
        self.assertNotIn(str(self.root), response.content.decode())

    def test_unreadable_data_directory_is_degraded_not_a_crash(self):
        # is_file() raises PermissionError when the directory cannot be read. A
        # patch stands in for chmod, which does not block reads on Windows.
        denied = PermissionError(13, "Permission denied", str(self.root))
        with patch.object(Path, "is_file", side_effect=denied):
            with self.assertLogs("config.health", level="ERROR"):
                response = self.assert_degraded()
        self.assertNotIn(str(self.root), response.content.decode())

    def test_database_down_and_no_snapshot(self):
        with broken_database():
            with self.assertLogs("config.health", level="ERROR"):
                response = self.client.get("/health/")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(
            response.json(),
            {
                "status": "unavailable",
                "checks": {"database": "unavailable", "statistics_snapshot": "unavailable"},
            },
        )
