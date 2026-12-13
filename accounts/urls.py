from django.urls import path

from . import views

urlpatterns = [
    path("", views.welcome, name="welcome"),
    path("signup/", views.signup, name="signup"),
    path("login/", views.EmailLoginView.as_view(), name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("statistics/", views.statistics_organization, name="statistics"),
    path("help/", views.glossary, name="glossary"),
]
