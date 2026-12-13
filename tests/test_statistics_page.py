"""The Statistics Organization page (SCRUM-129 to 132) and the search box wiring behind it.

Runs on the in-memory SQLite database set up in tests/django_db.py. There is no JavaScript
runner in the project, so the namesake check is split in two: the API side is exercised for
real against the fixture in tests/test_search.py, and static/js/search.js is read as text to
confirm it keys team rows on franchise_id as well as id.
"""

from pathlib import Path
from unittest.mock import patch

from tests.django_db import setUpModule, tearDownModule  # noqa: F401  (unittest module fixtures)

from django.conf import settings  # noqa: E402
from django.contrib.auth import get_user_model  # noqa: E402
from django.templatetags.static import static  # noqa: E402
from django.test import TestCase  # noqa: E402
from django.urls import reverse  # noqa: E402

from ingestion.queries.service import Service  # noqa: E402
from tests.test_search import fake_connection, fixture_db  # noqa: E402

PASSWORD = "curveball-ledger-4412"
SEARCH_JS = Path(settings.BASE_DIR) / "static" / "js" / "search.js"


def make_user():
    return get_user_model().objects.create_user(
        username="fan@example.com", email="fan@example.com", password=PASSWORD
    )


class StatisticsOrganizationPage(TestCase):
    def setUp(self):
        self.user = make_user()
        self.url = reverse("statistics")

    def test_route_is_statistics(self):
        self.assertEqual(self.url, "/statistics/")

    def test_signed_out_redirects_to_login(self):
        response = self.client.get(self.url)
        self.assertRedirects(response, f"{reverse('login')}?next={self.url}", fetch_redirect_response=False)

    def test_signed_in_gets_the_page(self):
        self.client.force_login(self.user)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "<h1>Find the numbers that matter.</h1>", html=True)
        self.assertContains(response, "<title>Statistics Organization | Baseball Analysis</title>", html=True)
        self.assertContains(response, 'maxlength="100"')
        self.assertNotContains(response, 'href="#"')

    def test_sidebar_links_here_and_marks_the_current_page(self):
        self.client.force_login(self.user)
        response = self.client.get(self.url)
        self.assertContains(
            response, '<a href="/statistics/" aria-current="page">Statistics Organization</a>', html=True
        )
        dashboard = self.client.get(reverse("dashboard"))
        self.assertContains(dashboard, '<a href="/statistics/">Statistics Organization</a>', html=True)

    def test_page_includes_search_js(self):
        self.client.force_login(self.user)
        response = self.client.get(self.url)
        self.assertContains(response, f'<script src="{static("js/search.js")}"></script>', html=True)


class NamesakeTeams(TestCase):
    """Two clubs share teamID WAS; the page must be able to tell them apart."""

    def setUp(self):
        self.client.force_login(make_user())
        db = fixture_db()
        self.addCleanup(db.close)
        patcher = patch.object(Service, "connection", fake_connection(db))
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_api_gives_namesake_teams_distinct_franchise_ids(self):
        body = self.client.get("/api/search/", {"q": "WAS", "type": "team"}).json()
        self.assertEqual(body["status"], "ok")
        keys = [(r["id"], r["franchise_id"]) for r in body["results"]]
        self.assertEqual([team_id for team_id, _ in keys], ["WAS", "WAS"])
        self.assertEqual(len(set(keys)), 2)

    def test_search_js_keys_teams_on_franchise_id(self):
        source = SEARCH_JS.read_text(encoding="utf-8")
        self.assertIn("button.dataset.franchiseId = item.franchise_id", source)
        self.assertIn("selectedPanel.dataset.selectedFranchiseId = franchiseId", source)
        self.assertIn("item.shares_name", source)
        self.assertIn("item.first_year", source)
        self.assertIn("item.last_year", source)
