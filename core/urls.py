from django.contrib import admin
from django.urls import include, path

from core.views import fastapi_docs, home

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", home, name="home"),
    path("docs/", fastapi_docs, name="docs"),
    path("api/", include("apps.api_app.urls")),
    path("auth/", include("apps.auth_app.urls")),
    path("chat/", include("apps.chat_app.urls")),
]

