"""The in-app glossary and exact abbreviation lookup."""

from tests.django_db import setUpModule, tearDownModule  # noqa: F401

from django.contrib.auth import get_user_model
from django.test import TestCase


class Glossary(TestCase):
    def setUp(self):
        user = get_user_model().objects.create_user(
            username="fan@example.test",
            email="fan@example.test",
            password="curveball-ledger-4412",
        )
        self.client.force_login(user)

    def test_page_lists_the_four_initial_terms(self):
        response = self.client.get("/help/")
        self.assertEqual(response.status_code, 200)
        for abbreviation in ("AVG", "OBP", "SLG", "ERA"):
            self.assertContains(response, abbreviation)
        self.assertContains(response, "How often a batter gets a hit in an at-bat.")

    def test_abbreviation_lookup_is_case_insensitive_and_exact(self):
        response = self.client.get("/help/", {"q": "obp"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "On-base percentage")
        self.assertContains(response, "hit by pitch")
        self.assertNotContains(response, "Batting average")
        self.assertNotContains(response, "Earned run average")

    def test_unknown_abbreviation_has_an_empty_state(self):
        response = self.client.get("/help/", {"q": "XYZ"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "No glossary term matches")

    def test_page_requires_login(self):
        self.client.logout()
        response = self.client.get("/help/")
        self.assertRedirects(response, "/login/?next=/help/")
