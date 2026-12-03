"""Django session-authenticated adapters for the shared service."""

import json

from django.http import JsonResponse
from django.views.decorators.http import require_POST

from .service import Service, fields
from ..acquisition.sources import ROOT
from ..database.snapshots import identifier


@require_POST
def dispatch(request, operation):
    if not request.user.is_authenticated:
        return JsonResponse({"error": "authentication_required"}, status=401)
    service = Service(
        ROOT, evidence_root=ROOT / "users" / str(request.user.pk) / "evidence"
    )
    try:
        body = json.loads(request.body)
        if isinstance(body, dict) and "snapshot_id" in body:
            identifier(body["snapshot_id"])
        if operation == "query_stats":
            result = service.query_stats(body)
        elif operation == "analyze_events":
            result = service.analyze_events(body)
        elif operation == "get_analysis_evidence":
            fields(body, ("analysis_id", "offset", "limit"), ("analysis_id",))
            result = service.get_analysis_evidence(**body)
        elif operation == "resolve_subjects":
            fields(body, ("name", "snapshot_id"), ("name",))
            result = service.resolve_subjects(**body)
        elif operation == "get_current_schedule":
            fields(body, ("day",), ("day",))
            result = service.get_current_schedule(**body)
        elif operation == "get_live_game":
            fields(body, ("game_pk",), ("game_pk",))
            result = service.get_live_game(**body)
        elif operation == "describe_capabilities":
            fields(body, ("snapshot_id",))
            result = service.describe_capabilities(**body)
        else:
            return JsonResponse({"error": "unknown_operation"}, status=404)
    except FileNotFoundError:
        return JsonResponse({"error": "artifact_unavailable"}, status=404)
    except (ValueError, TypeError) as exc:
        return JsonResponse(
            dict(
                delivery="completed",
                analysis="invalid",
                reasons=["invalid_request"],
                message=str(exc),
            ),
            status=400,
        )
    return JsonResponse(result, safe=isinstance(result, dict))
