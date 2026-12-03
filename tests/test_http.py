import json
import os
import tempfile
import unittest
import duckdb
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from django.test import RequestFactory

from ingestion.queries.evidence import FileEvidence
from ingestion.queries.http import dispatch

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "tests.settings")


class HTTP(unittest.TestCase):
    def setUp(self):
        self.factory = RequestFactory()

    def request(self, user, body, operation="get_analysis_evidence"):
        request = self.factory.post(
            "/api/stats/get_analysis_evidence/", body, content_type="application/json"
        )
        request.user = SimpleNamespace(is_authenticated=bool(user), pk=user)
        return dispatch(request, operation)

    def test_missing_snapshot_and_invalid_identifiers(self):
        with (
            tempfile.TemporaryDirectory() as folder,
            patch("ingestion.queries.http.ROOT", Path(folder)),
        ):
            req = dict(
                contract_version="1",
                domain="batting",
                metrics=["ab"],
                competition_scope="NL",
                subjects=[dict(type="player", id="p")],
                window=dict(type="season_range", start=2025, end=2025),
            )
            response = self.request(1, req, "query_stats")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(
                json.loads(response.content)["reasons"], ["snapshot_unavailable"]
            )
            for method, body in (
                ("query_stats", req),
                ("describe_capabilities", {}),
                ("resolve_subjects", dict(name="Jeter")),
                (
                    "analyze_events",
                    dict(contract_version="1", template="ends_with_pitch", games=[]),
                ),
            ):
                for bad in (None, ["wrong"], ""):
                    self.assertEqual(
                        self.request(
                            1, dict(body, snapshot_id=bad), method
                        ).status_code,
                        400,
                    )

    def test_metadata_timeouts_are_delivery_results(self):
        for method, body in (
            ("describe_capabilities", {}),
            ("resolve_subjects", {"name": "Jeter"}),
        ):
            for error in (TimeoutError(), duckdb.InterruptException("interrupted")):
                with patch(
                    "ingestion.queries.service.Service.connection", side_effect=error
                ):
                    response = self.request(1, body, method)
                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(
                        json.loads(response.content)["delivery"], "timed_out"
                    )

    def test_research_sample_cannot_be_used_as_a_multi_team_sample(self):
        with (
            tempfile.TemporaryDirectory() as folder,
            patch("ingestion.queries.http.ROOT", Path(folder)),
        ):
            aid = "b" * 32
            FileEvidence(Path(folder) / "users/1/evidence").save(
                dict(
                    analysis_id=aid,
                    request={"template": "ends_with_pitch"},
                    sample=dict(grain="plate_appearance"),
                ),
                [],
                [],
                [],
            )
            body = dict(
                contract_version="1",
                domain="team",
                competition_scope="NL",
                metrics=["wins"],
                subjects=[dict(type="team", id=x) for x in ("X", "Y")],
                sample_ref=aid,
                window=dict(
                    type="last_n_team_games",
                    season=2025,
                    n=2,
                    as_of="2025-04-01",
                    cutoff_mode="completed_games_by_end_of_date",
                ),
                benchmark=dict(window_mode="each_subject_last_n"),
            )
            response = self.request(1, body, "query_stats")
            self.assertEqual(response.status_code, 400)
            self.assertIn("multi-team", json.loads(response.content)["message"])

    def test_evidence_is_owned_by_session_user(self):
        with (
            tempfile.TemporaryDirectory() as folder,
            patch("ingestion.queries.http.ROOT", Path(folder)),
        ):
            aid = "a" * 32
            FileEvidence(Path(folder) / "users/1/evidence").save(
                dict(analysis_id=aid), [dict(id=1)], [], []
            )
            body = dict(analysis_id=aid)
            self.assertEqual(self.request(None, body).status_code, 401)
            self.assertEqual(self.request(2, body).status_code, 404)
            own = self.request(1, body)
            self.assertEqual(json.loads(own.content)["membership"], [dict(id=1)])
            self.assertEqual(self.request(1, dict(body, root=folder)).status_code, 400)
