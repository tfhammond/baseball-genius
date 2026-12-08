"""The signed-in sidebar (SCRUM-125): Dashboard, Statistics Organization, Chat Interface and Help.

An entry appears only when its page's URL name is registered, so no link points at a page
that is not built. Runs on the in-memory SQLite database set up in tests/django_db.py.
"""

from tests.django_db import setUpModule, tearDownModule  # noqa: F401  (unittest module fixtures)

from django.contrib.auth import get_user_model  # noqa: E402
from django.test import TestCase, override_settings  # noqa: E402
from django.urls import reverse  # noqa: E402

PASSWORD = "curveball-ledger-4412"
ENTRIES = (
    ("statistics", "Statistics Organization"),
    ("new_conversation", "Chat Interface"),
    ("glossary", "Help"),
)


class SidebarNavigation(TestCase):
    def setUp(self):
        user = get_user_model().objects.create_user(
            username="fan@example.com", email="fan@example.com", password=PASSWORD
        )
        self.client.force_login(user)

    @override_settings(ROOT_URLCONF="tests.navigation_urls")
    def test_built_pages_appear_in_the_h07_order(self):
        html = self.client.get("/dashboard/").content.decode()
        positions = [html.index(">Dashboard<")]
        for name, label in ENTRIES:
            self.assertIn(f'<a href="{reverse(name)}">{label}</a>', html)
            positions.append(html.index(f">{label}<"))
        self.assertEqual(positions, sorted(positions))

    @override_settings(ROOT_URLCONF="tests.navigation_urls")
    def test_the_current_page_is_marked(self):
        for name, label in ENTRIES:
            response = self.client.get(reverse(name))
            self.assertContains(
                response, f'<a href="{reverse(name)}" aria-current="page">{label}</a>', html=True, msg_prefix=name
            )
            self.assertContains(response, '<a href="/dashboard/">Dashboard</a>', html=True, msg_prefix=name)

    @override_settings(ROOT_URLCONF="tests.navigation_urls")
    def test_every_entry_is_on_every_signed_in_page(self):
        for url in ("/dashboard/", "/logout/"):
            response = self.client.get(url)
            for _, label in ENTRIES:
                self.assertContains(response, f">{label}</a>", msg_prefix=url)

    def test_unbuilt_pages_have_no_entry(self):
        from django.urls import NoReverseMatch

        response = self.client.get("/dashboard/")
        for name, label in ENTRIES:
            try:
                reverse(name)
            except NoReverseMatch:
                self.assertNotContains(response, label)
