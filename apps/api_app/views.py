from django.conf import settings
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods


@never_cache
@require_http_methods(["GET"])
def api_root(request):
    base_url = request.build_absolute_uri("/").rstrip("/")
    return JsonResponse(
        {
            "name": "graph_rag_django api",
            "status": "ok",
            "endpoints": {
                "health": f"{base_url}/api/health/",
                "whoami": f"{base_url}/api/whoami/",
                "docs": f"{base_url}/docs/",
                "fastapi_docs": f"{getattr(settings, 'FASTAPI_BASE_URL', 'http://127.0.0.1:8001').rstrip('/')}/docs",
            },
        }
    )


@never_cache
@require_http_methods(["GET"])
def health(request):
    return JsonResponse(
        {
            "status": "ok",
            "service": "django",
            "authenticated": bool(request.user.is_authenticated),
        }
    )


@never_cache
@require_http_methods(["GET"])
def whoami(request):
    if not request.user.is_authenticated:
        return JsonResponse({"authenticated": False})

    return JsonResponse(
        {
            "authenticated": True,
            "user_id": request.user.id,
            "username": request.user.get_username(),
            "email": request.user.email,
        }
    )
