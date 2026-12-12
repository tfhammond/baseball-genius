"""GET /health/: is the web process up, and can it reach what it needs.

Two checks, both read-only and cheap:

- database: `SELECT 1` through Django's default connection. If it fails the
  application cannot serve accounts, so the response is 503.
- statistics_snapshot: "ok" means the local ingestion catalog names an
  active, published snapshot whose file is present and non-empty; its
  contents are not verified. The catalog is opened read-only and the DuckDB
  file is neither opened nor hashed. A missing snapshot leaves the
  response at 200 with status "degraded": accounts still work and the
  statistics endpoints already answer "unavailable" on their own, so a host
  should not pull or restart a working process because data was not adopted.

The body never carries exception text, hosts, paths, versions or settings;
failures are logged on the server instead. The view touches neither the
session nor the user, so it creates no session row in the shared database.
"""

import logging
import sqlite3

from django.conf import settings
from django.db import connection
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_safe

from ingestion.database.snapshots import identifier, path_for

logger = logging.getLogger(__name__)

OK = "ok"
UNAVAILABLE = "unavailable"
# Seconds to wait for the catalog while an adopt or publish holds its write lock.
CATALOG_TIMEOUT = 1


def check_database():
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            row = cursor.fetchone()
    except Exception:
        logger.exception("health check: database query failed")
        return UNAVAILABLE
    if row is None or row[0] != 1:
        logger.error("health check: database returned an unexpected row")
        return UNAVAILABLE
    return OK


def snapshot_file_ok(path):
    try:
        return path.is_file() and path.stat().st_size > 0
    except OSError:
        return False


# Mirrors the lookup in ingestion.database.snapshots.open_version, without its catalog writes.
def check_statistics_snapshot(root=None):
    root = settings.INGESTION_DATA if root is None else root
    catalog = root / "catalog.sqlite3"
    try:
        # Inside the try because is_file() raises PermissionError when the data
        # directory cannot be read. A missing catalog returns quietly, since a
        # machine that has not adopted a snapshot yet is not a fault.
        if not catalog.is_file():
            return UNAVAILABLE
        db = sqlite3.connect(
            f"{catalog.as_uri()}?mode=ro", uri=True, timeout=CATALOG_TIMEOUT
        )
        try:
            row = db.execute("select id from active").fetchone()
            version = row[0] if row else None
            published = version and db.execute(
                "select 1 from versions where id=? and published=1", (version,)
            ).fetchone()
        finally:
            db.close()
        if not published:
            return UNAVAILABLE
        return OK if snapshot_file_ok(path_for(root, identifier(version))) else UNAVAILABLE
    except sqlite3.OperationalError as exc:
        if "locked" in str(exc):
            # Expected while an adopt or publish is committing; not a fault.
            logger.warning("health check: statistics snapshot catalog is locked")
        else:
            logger.exception("health check: statistics snapshot catalog unreadable")
        return UNAVAILABLE
    except (sqlite3.Error, OSError, ValueError):
        logger.exception("health check: statistics snapshot catalog unreadable")
        return UNAVAILABLE


@csrf_exempt  # GET and HEAD only, so there is no state change to protect; other methods get 405, not 403.
@never_cache
@require_safe
def health(request):
    checks = {
        "database": check_database(),
        "statistics_snapshot": check_statistics_snapshot(),
    }
    if checks["database"] != OK:
        status, code = UNAVAILABLE, 503
    elif checks["statistics_snapshot"] != OK:
        status, code = "degraded", 200
    else:
        status, code = OK, 200
    return JsonResponse({"status": status, "checks": checks}, status=code)
