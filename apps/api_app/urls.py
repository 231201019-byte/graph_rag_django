from django.urls import path

from .views import api_root, health, whoami

urlpatterns = [
    path("", api_root, name="api_root"),
    path("health/", health, name="api_health"),
    path("whoami/", whoami, name="api_whoami"),
]
