"""GET /api/search/: player and team search for the search box.

A thin wrapper over `search_subjects` (ingestion/queries/search.py), which
sits beside the exact-match `Service.resolve_subjects` and runs through the
same service, snapshot pinning, timeout and unavailable reporting. Matching
and its parameterised SQL stay in the query layer; this view validates the
request, calls it, and shapes the JSON. The response carries names, ids and
the years each subject appears in the data, never a statistic.

The contract is written out for the front end in the "Search API" section of
.claude/skills/backend-conventions/SKILL.md.
"""

import logging
import sqlite3
import unicodedata

import duckdb
from django.http import JsonResponse
from django.views.decorators.cache import never_cache

from ingestion.acquisition.sources import ROOT
from ingestion.queries.search import search_subjects
from ingestion.queries.service import Service

MIN_LENGTH = 2
MAX_LENGTH = 100
DEFAULT_LIMIT = 10
MAX_LIMIT = 25
KINDS = ("player", "team")
PARAMETERS = ("q", "type", "limit")

UNAVAILABLE = {
    "snapshot_unavailable": "Search is unavailable because no statistics snapshot is active on this server.",
    "missing_dataset": "Search is unavailable because the active snapshot does not include the player or team names.",
    "timed_out": "The search took too long and was stopped. Try again.",
    "cancelled": "The search was stopped before it finished. Try again.",
    "memory_budget": "The search ran out of memory and was stopped. Try again with more of the name.",
    "query_failed": "Search could not read the statistics data. Try again.",
}
logger = logging.getLogger(__name__)

UNAVAILABLE_DEFAULT = "Search is unavailable right now. Try again."


class Invalid(Exception):
    def __init__(self, field, message):
        super().__init__(message)
        self.field = field
        self.message = message


def parse(params):
    """Validate the query string. Returns (q, kind or None, limit) or raises Invalid."""
    for key in params:
        if key not in PARAMETERS:
            raise Invalid(key[:40], "Unknown parameter. Use q, type and limit.")
        if len(params.getlist(key)) > 1:
            raise Invalid(key, f"Give {key} only once.")

    q = params.get("q", "").strip()
    if not q:
        raise Invalid("q", "Enter a player or team name to search.")
    if len(q) < MIN_LENGTH:
        raise Invalid("q", f"Enter at least {MIN_LENGTH} characters to search.")
    if len(q) > MAX_LENGTH:
        raise Invalid("q", f"Search text can be at most {MAX_LENGTH} characters.")
    if any(unicodedata.category(c) == "Cc" for c in q):
        raise Invalid("q", "Search text contains characters that cannot be searched.")

    kind = params.get("type", "")
    if kind and kind not in KINDS:
        raise Invalid("type", "Type must be player or team, or left out to search both.")

    raw = params.get("limit", "")
    if not raw:
        limit = DEFAULT_LIMIT
    elif raw.isascii() and raw.isdigit() and 1 <= int(raw) <= MAX_LIMIT:
        limit = int(raw)
    else:
        raise Invalid("limit", f"Limit must be a whole number from 1 to {MAX_LIMIT}.")
    return q, kind or None, limit


def unavailable(q, kind, reasons, delivery="completed"):
    """The /api/stats/ convention: HTTP 200, analysis "unavailable", with reasons."""
    reasons = list(reasons) or ["unavailable"]
    return JsonResponse(
        {
            "status": "unavailable",
            "delivery": delivery,
            "analysis": "unavailable",
            "reasons": reasons,
            "message": UNAVAILABLE.get(reasons[0], UNAVAILABLE_DEFAULT),
            "query": q,
            "type": kind or "all",
        }
    )


@never_cache
def search(request):
    if request.method != "GET":
        response = JsonResponse(
            {"status": "invalid", "message": "Use GET to search."},
            status=405,
        )
        response["Allow"] = "GET"
        return response
    if not request.user.is_authenticated:
        return JsonResponse(
            {
                "status": "unauthenticated",
                "error": "authentication_required",
                "message": "Log in to search.",
            },
            status=401,
        )
    try:
        q, kind, limit = parse(request.GET)
    except Invalid as exc:
        return JsonResponse(
            {"status": "invalid", "field": exc.field, "message": exc.message},
            status=400,
        )

    service = Service(
        ROOT, evidence_root=ROOT / "users" / str(request.user.pk) / "evidence"
    )
    try:
        found = search_subjects(service, q, kind=kind, limit=limit)
    except (duckdb.Error, sqlite3.Error, OSError):
        # The snapshot file or the local catalog could not be read. Logged here
        # with its detail; the user gets a plain message and no stack trace.
        logger.exception("search could not read the snapshot or catalog")
        return unavailable(q, kind, ["query_failed"], delivery="failed")
    if "matches" not in found:
        # The service reports a missing snapshot, a timeout, a memory stop or
        # a missing table as a dict of reasons instead of matches.
        return unavailable(
            q, kind, found.get("reasons", []), found.get("delivery", "completed")
        )

    matches = found["matches"]
    for match in matches:
        match["shares_name"] = match["name"] is not None and any(
            other is not match
            and other["kind"] == match["kind"]
            and other["name"] == match["name"]
            for other in matches
        )
    return JsonResponse(
        {
            "status": "ok",
            "query": q,
            "type": kind or "all",
            "snapshot_id": found["snapshot_id"],
            "ambiguous": len(matches) > 1 or found["truncated"],
            "truncated": found["truncated"],
            "results": matches,
        }
    )
