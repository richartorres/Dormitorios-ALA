from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm
from django.db import IntegrityError
from django.shortcuts import get_object_or_404, redirect, render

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


@login_required
def manage_users(request):
    if not is_admin_user(request.user):
        return redirect("core:seller_portal")

    if request.method == "POST":
        action = (request.POST.get("action") or "").strip()

        if action == "create_user":
            username = (request.POST.get("username") or "").strip()
            full_name = (request.POST.get("full_name") or "").strip()
            password = request.POST.get("password") or ""
            role = (request.POST.get("role") or User.Role.VENDEDOR).strip()
            phone = (request.POST.get("phone") or "").strip()
            is_active_seller = request.POST.get("is_active_seller") == "on"

            valid_roles = {choice[0] for choice in User.Role.choices}
            if role not in valid_roles:
                role = User.Role.VENDEDOR

            if not username or not password:
                messages.error(request, "Debes ingresar usuario y contraseña.")
                return redirect("users:manage")

            if len(password) < 6:
                messages.error(
                    request, "La contraseña debe tener al menos 6 caracteres."
                )
                return redirect("users:manage")

            name_parts = full_name.split(maxsplit=1)
            first_name = name_parts[0] if name_parts else ""
            last_name = name_parts[1] if len(name_parts) > 1 else ""

            try:
                User.objects.create_user(
                    username=username,
                    password=password,
                    first_name=first_name,
                    last_name=last_name,
                    role=role,
                    phone=phone,
                    is_active=True,
                    is_active_seller=(
                        is_active_seller if role == User.Role.VENDEDOR else True
                    ),
                )
                messages.success(
                    request, f"Usuario '{username}' creado correctamente."
                )
            except IntegrityError:
                messages.error(
                    request, f"Ya existe un usuario con el nombre '{username}'."
                )
            return redirect("users:manage")

        if action == "toggle_active":
            target_user = get_object_or_404(User, pk=request.POST.get("user_id"))
            if target_user.pk == request.user.pk:
                messages.error(request, "No puedes desactivar tu propio usuario.")
                return redirect("users:manage")

            target_user.is_active = not target_user.is_active
            if target_user.role == User.Role.VENDEDOR:
                target_user.is_active_seller = target_user.is_active
            target_user.save(update_fields=["is_active", "is_active_seller"])
            estado = "activado" if target_user.is_active else "desactivado"
            messages.success(
                request, f"Usuario '{target_user.username}' {estado}."
            )
            return redirect("users:manage")

        if action == "reset_password":
            target_user = get_object_or_404(User, pk=request.POST.get("user_id"))
            new_password = request.POST.get("new_password") or ""
            if len(new_password) < 6:
                messages.error(
                    request, "La nueva contraseña debe tener al menos 6 caracteres."
                )
                return redirect("users:manage")

            target_user.set_password(new_password)
            target_user.save(update_fields=["password"])
            messages.success(
                request, f"Contraseña actualizada para '{target_user.username}'."
            )
            return redirect("users:manage")

    users_list = list(
        User.objects.order_by("-is_active", "role", "username")
    )
    sellers_count = sum(
        1 for u in users_list if u.is_active and u.role == User.Role.VENDEDOR
    )

    return render(
        request,
        "users/manage.html",
        {
            "users_list": users_list,
            "roles": User.Role.choices,
            "default_role": User.Role.VENDEDOR,
            "sellers_count": sellers_count,
        },
    )