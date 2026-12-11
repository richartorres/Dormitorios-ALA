from decimal import Decimal
from django.db import models


class Category(models.Model):
    name = models.CharField(max_length=100, unique=True, verbose_name="Categoría")
    is_active = models.BooleanField(default=True, verbose_name="Activa")

    class Meta:
        verbose_name = "Categoría"
        verbose_name_plural = "Categorías"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Product(models.Model):
    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name="products",
        verbose_name="Categoría",
    )
    name = models.CharField(max_length=150, verbose_name="Nombre del producto")
    size_label = models.CharField(
        max_length=50,
        blank=True,
        verbose_name="Medida (ej. 1.90 x 1.90)",
    )
    color = models.CharField(
        max_length=60,
        blank=True,
        verbose_name="Color / Acabado (ej. Palo rosa)",
    )
    public_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        verbose_name="Precio venta al público",
    )
    reseller_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        verbose_name="Precio fábrica / revendedor",
    )
    estimated_cost = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        verbose_name="Costo estimado (insumos + mano de obra)",
    )
    is_active = models.BooleanField(default=True, verbose_name="Activo")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Producto"
        verbose_name_plural = "Productos"
        ordering = ["category__name", "name"]

    def __str__(self):
        details = " - ".join(filter(None, [self.size_label, self.color]))
        return f"{self.name} ({details})" if details else self.name