"""Signup, login and logout, run against an in-memory SQLite database.

The database setup and the guard that keeps these tests off the shared
PostgreSQL server live in tests/django_db.py.
"""

from unittest.mock import patch

from tests.django_db import setUpModule, tearDownModule  # noqa: F401  (unittest module fixtures)

from django.contrib.auth import get_user_model  # noqa: E402
from django.db import IntegrityError  # noqa: E402
from django.test import Client, TestCase  # noqa: E402

from accounts.forms import DUPLICATE_EMAIL, INVALID_LOGIN, PASSWORD_MISMATCH  # noqa: E402

PASSWORD = "curveball-ledger-4412"


def make_user(email="fan@example.com", password=PASSWORD):
    return get_user_model().objects.create_user(
        username=email, email=email, password=password
    )


def signed_in_user_id(client):
    return client.session.get("_auth_user_id")


class Signup(TestCase):
    def post(self, email="New.Fan@Example.com", password1=PASSWORD, password2=PASSWORD):
        return self.client.post(
            "/signup/",
            {"email": email, "password1": password1, "password2": password2},
        )

    def test_page_shows_the_prototype_labels(self):
        response = self.client.get("/signup/")
        self.assertEqual(response.status_code, 200)
        for text in ("Create your account", "Email", "Password", "Confirm password", "Create Account", "Log In"):
            self.assertContains(response, text)

    def test_success_creates_one_lowercased_account_and_signs_in(self):
        response = self.post()
        self.assertRedirects(response, "/dashboard/")
        user = get_user_model().objects.get()
        self.assertEqual(user.username, "new.fan@example.com")
        self.assertEqual(user.email, "new.fan@example.com")
        self.assertTrue(user.check_password(PASSWORD))
        self.assertNotEqual(user.password, PASSWORD)
        self.assertEqual(signed_in_user_id(self.client), str(user.pk))

    def test_duplicate_email_in_a_different_case_is_rejected(self):
        make_user("fan@example.com")
        response = self.post(email="FAN@Example.COM")
        self.assertEqual(response.status_code, 200)
        self.assertFormError(response.context["form"], "email", DUPLICATE_EMAIL)
        self.assertEqual(get_user_model().objects.count(), 1)
        self.assertIsNone(signed_in_user_id(self.client))

    def test_mismatched_passwords_keep_the_email_and_create_nothing(self):
        response = self.post(password2=PASSWORD + "x")
        self.assertEqual(response.status_code, 200)
        self.assertFormError(response.context["form"], "password2", PASSWORD_MISMATCH)
        self.assertContains(response, 'value="New.Fan@Example.com"')
        self.assertNotContains(response, PASSWORD)
        self.assertEqual(get_user_model().objects.count(), 0)

    def test_weak_password_fails_the_validators(self):
        response = self.post(password1="12345678", password2="12345678")
        self.assertEqual(response.status_code, 200)
        errors = response.context["form"].errors["password1"]
        self.assertIn("This password is too common.", errors)
        self.assertIn("This password is entirely numeric.", errors)
        self.assertEqual(get_user_model().objects.count(), 0)

    def test_password_too_close_to_the_email_is_rejected(self):
        response = self.post(email="slugger@example.com", password1="slugger@example", password2="slugger@example")
        self.assertEqual(response.status_code, 200)
        self.assertIn("password1", response.context["form"].errors)
        self.assertEqual(get_user_model().objects.count(), 0)

    def test_session_key_rotates_on_signup(self):
        before = self.client.session.session_key
        self.assertIsNotNone(before)
        self.assertRedirects(self.post(), "/dashboard/")
        after = self.client.session.session_key
        self.assertIsNotNone(after)
        self.assertNotEqual(before, after)

    def test_integrity_error_on_save_is_a_duplicate_email_and_signs_nobody_in(self):
        # Another request creating the same email between validation and save.
        with patch.object(
            get_user_model().objects, "create_user", side_effect=IntegrityError("duplicate key")
        ):
            response = self.post()
        self.assertEqual(response.status_code, 200)
        self.assertFormError(response.context["form"], "email", DUPLICATE_EMAIL)
        self.assertEqual(get_user_model().objects.count(), 0)
        self.assertIsNone(signed_in_user_id(self.client))

    def test_csrf_is_enforced(self):
        client = Client(enforce_csrf_checks=True)
        response = client.post(
            "/signup/",
            {"email": "a@example.com", "password1": PASSWORD, "password2": PASSWORD},
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(get_user_model().objects.count(), 0)


class Login(TestCase):
    def setUp(self):
        self.user = make_user("fan@example.com")

    def test_success_with_any_email_case_signs_in(self):
        response = self.client.post("/login/", {"username": "Fan@Example.com", "password": PASSWORD})
        self.assertRedirects(response, "/dashboard/")
        self.assertEqual(signed_in_user_id(self.client), str(self.user.pk))

    def test_wrong_password_and_unknown_email_get_the_same_message(self):
        wrong = self.client.post("/login/", {"username": "fan@example.com", "password": "nope-nope-nope"})
        unknown = self.client.post("/login/", {"username": "nobody@example.com", "password": PASSWORD})
        for response in (wrong, unknown):
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.context["form"].non_field_errors(), [INVALID_LOGIN])
            self.assertContains(response, INVALID_LOGIN)
        self.assertIsNone(signed_in_user_id(self.client))

    def test_session_key_rotates_on_login(self):
        before = self.client.session.session_key
        self.assertIsNotNone(before)
        self.client.post("/login/", {"username": "fan@example.com", "password": PASSWORD})
        after = self.client.session.session_key
        self.assertEqual(signed_in_user_id(self.client), str(self.user.pk))
        self.assertNotEqual(before, after)

    def test_signed_in_user_with_next_pointing_at_login_goes_to_dashboard(self):
        self.client.force_login(self.user)
        for target in ("/login/", "/login/?next=/login/"):
            response = self.client.get("/login/", {"next": target})
            self.assertRedirects(response, "/dashboard/", msg_prefix=target)

    def test_login_with_next_pointing_at_login_goes_to_dashboard(self):
        response = self.client.post(
            "/login/?next=/login/",
            {"username": "fan@example.com", "password": PASSWORD},
        )
        self.assertRedirects(response, "/dashboard/")

    def test_safe_next_is_followed(self):
        response = self.client.post(
            "/login/?next=/dashboard/%3Ftab%3D1",
            {"username": "fan@example.com", "password": PASSWORD},
        )
        self.assertRedirects(response, "/dashboard/?tab=1", fetch_redirect_response=False)

    def test_offsite_next_is_ignored(self):
        for target in ("https://evil.example.com/", "//evil.example.com/", "/\\evil.example.com"):
            self.client.logout()
            response = self.client.post(
                "/login/",
                {"username": "fan@example.com", "password": PASSWORD, "next": target},
            )
            self.assertRedirects(response, "/dashboard/", msg_prefix=target)


class Logout(TestCase):
    def setUp(self):
        self.user = make_user()
        self.client.force_login(self.user)

    def test_get_shows_confirmation_and_stays_signed_in(self):
        response = self.client.get("/logout/")
        self.assertEqual(response.status_code, 200)
        for text in (
            "Log out of your account?",
            "Your saved conversations will be available when you sign in again.",
            "Log Out",
            "Cancel",
        ):
            self.assertContains(response, text)
        self.assertEqual(signed_in_user_id(self.client), str(self.user.pk))
        self.assertEqual(self.client.get("/dashboard/").status_code, 200)

    def test_post_signs_out_and_returns_to_welcome(self):
        response = self.client.post("/logout/")
        self.assertRedirects(response, "/")
        self.assertIsNone(signed_in_user_id(self.client))
        self.assertRedirects(self.client.get("/dashboard/"), "/login/?next=/dashboard/")

    def test_anonymous_post_ignores_an_offsite_next(self):
        self.client.logout()
        response = self.client.post(
            "/logout/?next=https://evil.example.com/",
            {"next": "https://evil.example.com/"},
        )
        self.assertRedirects(response, "/")

    def test_post_without_csrf_token_is_refused(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.user)
        self.assertEqual(client.post("/logout/").status_code, 403)
        self.assertEqual(client.get("/dashboard/").status_code, 200)


class Pages(TestCase):
    def test_dashboard_requires_login(self):
        self.assertRedirects(self.client.get("/dashboard/"), "/login/?next=/dashboard/")

    def test_dashboard_shows_the_signed_in_email(self):
        self.client.force_login(make_user("fan@example.com"))
        response = self.client.get("/dashboard/")
        self.assertContains(response, "Your baseball workspace")
        self.assertContains(response, "Signed in as fan@example.com")

    def test_welcome_for_visitors_and_redirect_for_members(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Baseball, understood.")
        self.client.force_login(make_user())
        self.assertRedirects(self.client.get("/"), "/dashboard/")

    def test_stats_api_route_still_resolves(self):
        from django.urls import resolve

        self.assertEqual(resolve("/api/stats/query_stats/").func.__name__, "dispatch")
        self.assertEqual(self.client.get("/api/stats/query_stats/").status_code, 405)


class Presentation(TestCase):
    """The shared stylesheet, the sidebar for each visitor, and error markup a screen reader can follow."""

    def test_every_page_links_the_one_stylesheet(self):
        for url in ["/", "/signup/", "/login/"]:
            self.assertContains(self.client.get(url), 'href="/static/css/site.css"', msg_prefix=url)
        self.client.force_login(make_user())
        for url in ["/dashboard/", "/logout/"]:
            self.assertContains(self.client.get(url), 'href="/static/css/site.css"', msg_prefix=url)

    def test_stylesheet_is_found_by_the_static_finders(self):
        from django.contrib.staticfiles import finders

        self.assertIsNotNone(finders.find("css/site.css"))

    def test_visitor_sidebar_has_the_tagline_and_no_navigation(self):
        response = self.client.get("/")
        self.assertContains(response, "Baseball questions.")
        self.assertNotContains(response, 'aria-label="Main"')
        self.assertNotContains(response, "Log out")

    def test_member_sidebar_has_dashboard_and_log_out_and_no_unbuilt_pages(self):
        self.client.force_login(make_user())
        response = self.client.get("/dashboard/")
        self.assertContains(response, '<a href="/dashboard/" aria-current="page">Dashboard</a>', html=True)
        self.assertContains(response, '<a href="/logout/">Log out</a>', html=True)
        # Statistics Organization, Chat Interface and Help are covered in tests/test_navigation.py.
        for absent in ("Simulations", "Live Games", "History", "Settings"):
            self.assertNotContains(response, absent)

    def test_logout_page_uses_the_dark_theme_and_marks_log_out(self):
        self.client.force_login(make_user())
        response = self.client.get("/logout/")
        self.assertContains(response, '<body class="theme-dark">')
        self.assertContains(response, '<a href="/logout/" aria-current="page">Log out</a>', html=True)

    def test_failed_login_keeps_the_email_and_describes_both_inputs(self):
        make_user("fan@example.com")
        response = self.client.post("/login/", {"username": "fan@example.com", "password": "nope-nope-nope"})
        self.assertContains(response, 'id="form-errors"')
        self.assertContains(response, 'value="fan@example.com"')
        self.assertContains(response, 'aria-describedby="form-errors"', count=2)
        self.assertNotContains(response, "nope-nope-nope")

    def test_field_error_is_linked_to_its_input(self):
        response = self.client.post(
            "/signup/",
            {"email": "new@example.com", "password1": PASSWORD, "password2": PASSWORD + "x"},
        )
        self.assertContains(response, 'id="id_password2_error"')
        self.assertContains(response, 'aria-describedby="id_password2_error"')
        self.assertContains(response, 'aria-invalid="true"')
        self.assertContains(response, 'value="new@example.com"')
