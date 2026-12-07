"""GET /health/: is the web process up, and can it reach what it needs.

Two checks, both read-only and cheap:

- database: `SELECT 1` through Django's default connection. If it fails the
  application cannot serve accounts, so the response is 503.
- statistics_snapshot: the local ingestion catalog names an active, published
  snapshot and its file is on disk. The catalog is opened read-only and the
  DuckDB file is neither opened nor hashed. A missing snapshot leaves the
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


def check_statistics_snapshot(root=None):
    root = settings.INGESTION_DATA if root is None else root
    catalog = root / "catalog.sqlite3"
    if not catalog.is_file():
        # Opening a missing file read-only fails anyway; this skips the log noise
        # on a machine that has not adopted a snapshot yet.
        return UNAVAILABLE
    try:
        db = sqlite3.connect(f"{catalog.as_uri()}?mode=ro", uri=True, timeout=1)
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
        return OK if path_for(root, identifier(version)).is_file() else UNAVAILABLE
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
