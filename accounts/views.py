from urllib.parse import urlsplit

from django.conf import settings
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods

from .forms import LoginForm, SignupForm
from .glossary import GLOSSARY_TERMS


@require_http_methods(["GET"])
def welcome(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    return render(request, "welcome.html")


@require_http_methods(["GET", "POST"])
def signup(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    form = SignupForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        if user is not None:
            login(request, user, backend="django.contrib.auth.backends.ModelBackend")
            return redirect("dashboard")
    return render(request, "accounts/signup.html", {"form": form})


class EmailLoginView(LoginView):
    """Django's LoginView: it only follows a `next` on this host (url_has_allowed_host_and_scheme)."""

    form_class = LoginForm
    template_name = "accounts/login.html"
    redirect_authenticated_user = True

    def get_redirect_url(self):
        """The safe `next`, unless it points back at the login page.

        A signed-in user at /login/?next=/login/ would otherwise make LoginView
        raise its redirect-loop error (a 500). Returning "" falls back to
        LOGIN_REDIRECT_URL.
        """
        url = super().get_redirect_url()
        if url and urlsplit(url).path in (self.request.path, reverse("login")):
            return ""
        return url


@require_http_methods(["GET", "POST"])
def logout_view(request):
    """GET asks for confirmation and changes nothing. Only a POST with a valid CSRF token logs out."""
    if request.method == "POST":
        logout(request)
        return redirect(settings.LOGOUT_REDIRECT_URL)
    if not request.user.is_authenticated:
        return redirect("welcome")
    return render(request, "accounts/logout_confirm.html")


@login_required
@require_http_methods(["GET"])
def dashboard(request):
    return render(request, "dashboard.html")


@login_required
@require_http_methods(["GET"])
def glossary(request):
    """List baseball terms, with an exact abbreviation lookup."""
    query = request.GET.get("q", "").strip()
    terms = GLOSSARY_TERMS
    if query:
        terms = tuple(
            term for term in terms if term["abbreviation"] == query.upper()
        )
    # "AVG, OBP, SLG and ERA", built from the terms so the subtext cannot drift.
    abbreviations = [term["abbreviation"] for term in GLOSSARY_TERMS]
    listed = ", ".join(abbreviations[:-1]) + " and " + abbreviations[-1]
    return render(
        request,
        "glossary.html",
        {"terms": terms, "query": query, "abbreviations": listed},
    )


@login_required
@require_http_methods(["GET"])
def statistics_organization(request):
    return render(request, "statistics/organization.html")
