"""The New Conversation button (SCRUM-126) and the blank chat draft it opens (SCRUM-127).

Runs on the in-memory SQLite database set up in tests/django_db.py.
"""

from tests.django_db import setUpModule, tearDownModule  # noqa: F401  (unittest module fixtures)

from django.contrib.auth import get_user_model  # noqa: E402
from django.test import TestCase  # noqa: E402

PASSWORD = "curveball-ledger-4412"


class NewConversation(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="fan@example.com", email="fan@example.com", password=PASSWORD
        )

    def test_dashboard_has_the_start_button_pointing_at_the_draft(self):
        self.client.force_login(self.user)
        response = self.client.get("/dashboard/")
        self.assertContains(response, 'href="/chat/new/"')
        self.assertContains(response, "Start a Conversation")

    def test_button_opens_a_blank_draft_with_the_prototype_labels(self):
        self.client.force_login(self.user)
        response = self.client.get("/chat/new/")
        self.assertEqual(response.status_code, 200)
        for text in (
            "What would you like to know?",
            "New conversation",
            "No previous context",
            "Message your analyst",
            "Send",
        ):
            self.assertContains(response, text)

    def test_draft_starts_empty_even_if_the_url_carries_text(self):
        self.client.force_login(self.user)
        response = self.client.get("/chat/new/?message=last+question")
        self.assertNotContains(response, "last question")
        self.assertContains(response, '<textarea id="id_message" name="message" rows="2"></textarea>', html=True)

    def test_signed_out_user_is_sent_to_log_in_and_back(self):
        response = self.client.get("/chat/new/")
        self.assertRedirects(response, "/login/?next=/chat/new/", fetch_redirect_response=False)

    def test_only_get_is_allowed(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.post("/chat/new/").status_code, 405)
