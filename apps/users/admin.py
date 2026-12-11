from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (
        (
            "Información del ERP",
            {"fields": ("role", "phone", "is_active_seller")},
        ),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        (
            "Información del ERP",
            {"fields": ("role", "phone", "is_active_seller")},
        ),
    )
    list_display = (
        "username",
        "first_name",
        "last_name",
        "role",
        "phone",
        "is_active_seller",
        "is_active",
    )
    list_filter = ("role", "is_active_seller", "is_active")
    search_fields = ("username", "first_name", "last_name", "phone")