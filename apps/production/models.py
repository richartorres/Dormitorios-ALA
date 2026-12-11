from decimal import Decimal
from django.conf import settings
from django.db import models
from catalog.models import Product
from inventory.models import Supply
from sales.models import Order


class ProductSupplyRequirement(models.Model):
    """Insumos necesarios para fabricar 1 unidad de un producto (ej. estructura, tela, tornillos)."""

    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name="supply_requirements",
        verbose_name="Producto",
    )
    supply = models.ForeignKey(
        Supply,
        on_delete=models.PROTECT,
        related_name="product_requirements",
        verbose_name="Insumo",
    )
    quantity_per_unit = models.DecimalField(
        max_digits=10,
        decimal_places=3,
        verbose_name="Cantidad por unidad de producto",
    )

    class Meta:
        verbose_name = "Insumo por producto"
        verbose_name_plural = "Insumos por producto"
        unique_together = ("product", "supply")

    def __str__(self):
        return f"{self.product} -> {self.quantity_per_unit} {self.supply.unit_name} de {self.supply.name}"


class ProductionOrder(models.Model):
    """Orden de fabricación en taller y registro de mano de obra."""

    class Status(models.TextChoices):
        PENDIENTE = "PENDIENTE", "Pendiente"
        EN_PROCESO = "EN_PROCESO", "En proceso"
        TERMINADA = "TERMINADA", "Terminada"

    order = models.ForeignKey(
        Order,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="production_orders",
        verbose_name="Pedido asociado (opcional)",
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.PROTECT,
        related_name="production_orders",
        verbose_name="Producto a fabricar",
    )
    quantity = models.PositiveIntegerField(default=1, verbose_name="Cantidad a fabricar")
    worker = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="production_jobs",
        verbose_name="Operario / Taller",
    )
    labor_cost_per_unit = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        verbose_name="Mano de obra por unidad ($)",
    )
    status = models.CharField(
        max_length=15,
        choices=Status.choices,
        default=Status.PENDIENTE,
        verbose_name="Estado",
    )
    stock_deducted = models.BooleanField(
        default=False,
        verbose_name="Insumos descontados de inventario",
    )
    notes = models.CharField(max_length=255, blank=True, verbose_name="Notas de taller")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Fecha de creación")
    completed_at = models.DateTimeField(null=True, blank=True, verbose_name="Fecha de finalización")

    class Meta:
        verbose_name = "Orden de producción"
        verbose_name_plural = "Órdenes de producción"
        ordering = ["-created_at"]

    def __str__(self):
        return f"OP #{self.id or 'Nueva'} - {self.quantity}x {self.product} ({self.get_status_display()})"

    @property
    def total_labor_cost(self):
        return (self.labor_cost_per_unit or Decimal("0.00")) * self.quantity

    @property
    def estimated_supplies_cost(self):
        total = Decimal("0.00")
        for req in self.product.supply_requirements.select_related("supply").all():
            needed = req.quantity_per_unit * self.quantity
            total += needed * (req.supply.unit_cost or Decimal("0.00"))
        return total