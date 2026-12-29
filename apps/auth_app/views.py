import os

from django.contrib import messages
from django.contrib.auth import authenticate
from django.contrib.auth import login as django_session_login
from django.contrib.auth import logout as django_session_logout
from django.contrib.auth.models import User
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_http_methods
from django.http import JsonResponse


@never_cache
@ensure_csrf_cookie
@require_http_methods(["GET"])
def auth_page(request):
    """Login-first page."""
    if request.user.is_authenticated:
        return redirect("home")
    return render(request, "auth_page.html")


@never_cache
@ensure_csrf_cookie
@require_http_methods(["GET"])
def signup_page(request):
    if request.user.is_authenticated:
        return redirect("home")
    return render(request, "signup.html")


@require_http_methods(["POST"])
def session_login(request):
    username = request.POST.get("username", "").strip()
    password = request.POST.get("password", "")
    user = authenticate(request, username=username, password=password)
    if user is not None:
        django_session_login(request, user)
        return redirect("home")
    messages.error(request, "Колдонуучу аты же пароль туура эмес.")
    return redirect("auth_page")


@require_http_methods(["POST"])
def session_signup(request):
    username = request.POST.get("username", "").strip()
    email = request.POST.get("email", "").strip()
    password = request.POST.get("password", "").strip()
    password2 = request.POST.get("password2", "").strip()

    if not all([username, email, password]):
        messages.error(request, "Бардык талаалар толтурулушу керек.")
        return redirect("signup_page")
    if password != password2:
        messages.error(request, "Паролдор дал келбейт.")
        return redirect("signup_page")
    if len(password) < 6:
        messages.error(request, "Пароль кеминде 6 символдон турушу керек.")
        return redirect("signup_page")
    if User.objects.filter(username=username).exists():
        messages.error(request, "Бул колдонуучу аты ээленген. Кирүү баракчасынан кириңиз.")
        return redirect("auth_page")
    if User.objects.filter(email=email).exists():
        messages.error(request, "Бул email менен катталган. Кирүү баракчасынан кириңиз.")
        return redirect("auth_page")

    user = User.objects.create_user(username=username, email=email, password=password)
    django_session_login(request, user)
    return redirect("home")


@require_http_methods(["POST"])
def session_logout(request):
    django_session_logout(request)
    return redirect("auth_page")


@require_http_methods(["GET"])
def whoami(request):
    if not request.user.is_authenticated:
        return JsonResponse({"authenticated": False})
    return JsonResponse(
        {
            "authenticated": True,
            "user_id": request.user.id,
            "username": request.user.get_username(),
        }
    )

