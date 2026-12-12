from django.urls import path

from . import views

urlpatterns = [
    path("chat/new/", views.new_conversation, name="new_conversation"),
]
