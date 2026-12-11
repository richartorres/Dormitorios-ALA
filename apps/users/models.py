from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = "ADMIN", "Administrador (Fábrica)"
        VENDEDOR = "VENDEDOR", "Vendedor / Revendedor"
        PRODUCCION = "PRODUCCION", "Producción / Taller"
        DOMICILIARIO = "DOMICILIARIO", "Domiciliario / Logística"

    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.VENDEDOR,
        verbose_name="Rol",
    )
    phone = models.CharField(max_length=20, blank=True, verbose_name="Teléfono")
    is_active_seller = models.BooleanField(
        default=True,
        verbose_name="Vendedor activo",
    )

    def __str__(self):
        return f"{self.get_full_name() or self.username} ({self.get_role_display()})"