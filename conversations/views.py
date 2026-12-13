from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods


@never_cache
@login_required
@require_http_methods(["GET"])
def new_conversation(request):
    """A blank chat draft (Prototype H28, UC 3).

    It is rendered from nothing but the template, so it can never carry
    context from an earlier conversation. Drafts stay in the browser.
    """
    return render(request, "conversations/new.html")
