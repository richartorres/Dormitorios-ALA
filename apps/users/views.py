from django.contrib.auth import login, logout
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.urls import reverse

from .models import User


def is_admin_user(user) -> bool:
    return bool(
        user.is_authenticated
        and (user.is_superuser or getattr(user, "role", None) == User.Role.ADMIN)
    )


def login_view(request):
    if request.user.is_authenticated:
        return redirect("core:post_login_redirect")

    form = AuthenticationForm(request, data=request.POST or None)
    form.fields["username"].widget.attrs.update(
        {"placeholder": "Tu usuario o correo", "autofocus": True}
    )
    form.fields["password"].widget.attrs.update({"placeholder": "••••••••"})

    if request.method == "POST" and form.is_valid():
        login(request, form.get_user())
        next_url = request.POST.get("next") or request.GET.get("next")
        if next_url and next_url.startswith("/"):
            return redirect(next_url)
        return redirect("core:post_login_redirect")

    return render(
        request,
        "users/login.html",
        {"form": form, "next": request.GET.get("next", "")},
    )


@login_required
def logout_view(request):
    logout(request)
    return redirect("users:login")