from django.conf import settings
from django.shortcuts import redirect, render
from django.views.generic import RedirectView
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_http_methods


@never_cache
@ensure_csrf_cookie
@require_http_methods(["GET"])
def home(request):
    if request.user.is_authenticated:
        return render(request, "dashboard.html")
    return redirect("auth_page")


@require_http_methods(["GET"])
def fastapi_docs(request):
    """Redirect /docs (Django) to FastAPI Swagger docs."""
    target = f"{getattr(settings, 'FASTAPI_BASE_URL', 'http://127.0.0.1:8001').rstrip('/')}/docs"
    return RedirectView.as_view(url=target, permanent=False)(request)

