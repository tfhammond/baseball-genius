from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.views.decorators.http import require_http_methods


@login_required
@require_http_methods(["GET"])
def new_conversation(request):
    """A blank chat draft (Prototype H28, UC 3).

    It is rendered from nothing but the template, so it can never carry
    context from an earlier conversation. Nothing is stored yet.
    """
    return render(request, "conversations/new.html")
