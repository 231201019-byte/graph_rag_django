from django.urls import path

from .views import auth_page, session_login, session_logout, session_signup, signup_page, whoami

urlpatterns = [
    path("", auth_page, name="auth_page"),
    path("signup/", signup_page, name="signup_page"),
    path("session/login/", session_login, name="session_login"),
    path("session/signup/", session_signup, name="session_signup"),
    path("session/logout/", session_logout, name="session_logout"),
    path("api/whoami/", whoami, name="whoami"),
]

