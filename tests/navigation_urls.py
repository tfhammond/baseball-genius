"""A URL configuration for tests/test_navigation.py only.

It is the real project URLs plus stand-in pages named statistics, new_conversation and glossary,
so the sidebar can be tested as if Statistics Organization, the chat draft and Help were built.
The tests look each link up with reverse(), so they still pass once a real page takes the name.
"""

from django.shortcuts import render
from django.urls import path

from config.urls import urlpatterns as project_urlpatterns


def stand_in(request):
    return render(request, "base.html")


urlpatterns = list(project_urlpatterns) + [
    path("test-statistics/", stand_in, name="statistics"),
    path("test-chat/", stand_in, name="new_conversation"),
    path("test-help/", stand_in, name="glossary"),
]
