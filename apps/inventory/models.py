from decimal import Decimal
from django.db import models


class Supply(models.Model):
    """Insumo o materia prima (ej. tela, estructura, tornillos, papel chicle, pegante)."""

    name = models.CharField(max_length=150, verbose_name="Nombre del insumo")
    unit_name = models.CharField(
        max_length=40,
        default="unidad",
        verbose_name="Unidad base (ej. unidad, metro, rollo)",
    )
    pack_size = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("1.00"),
        verbose_name="Unidades por paquete / presentación",
    )
    last_pack_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        verbose_name="Último precio del paquete / lote",
    )
    unit_cost = models.DecimalField(
        max_digits=12,
        decimal_places=4,
        default=Decimal("0.0000"),
        verbose_name="Costo unitario calculado",
    )
    stock_quantity = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        verbose_name="Stock actual (en unidad base)",
    )
    min_stock = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        verbose_name="Stock mínimo de alerta",
    )
    is_active = models.BooleanField(default=True, verbose_name="Activo")

    class Meta:
        verbose_name = "Insumo"
        verbose_name_plural = "Insumos"
        ordering = ["name"]

    @property
    def is_low_stock(self) -> bool:
        return self.stock_quantity <= self.min_stock

    def recalculate_unit_cost(self):
        if self.pack_size and self.pack_size > 0:
            self.unit_cost = self.last_pack_price / self.pack_size
        else:
            self.unit_cost = self.last_pack_price

    def save(self, *args, **kwargs):
        self.recalculate_unit_cost()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.name} ({self.stock_quantity} {self.unit_name})"


class StockMovement(models.Model):
    class MovementType(models.TextChoices):
        COMPRA = "COMPRA", "Entrada por compra"
        PRODUCCION = "PRODUCCION", "Salida por entrega / producción"
        DEVOLUCION = "DEVOLUCION", "Reingreso por devolución"
        NO_ENTREGADO = "NO_ENTREGADO", "Reingreso por no entregado"
        AJUSTE = "AJUSTE", "Ajuste de inventario"

    supply = models.ForeignKey(
        Supply,
        on_delete=models.CASCADE,
        related_name="movements",
        verbose_name="Insumo",
    )
    order = models.ForeignKey(
        "sales.Order",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="stock_movements",
        verbose_name="Pedido asociado",
    )
    movement_type = models.CharField(
        max_length=20,
        choices=MovementType.choices,
        verbose_name="Tipo de movimiento",
    )
    quantity = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        verbose_name="Cantidad (en unidad base)",
    )
    notes = models.CharField(max_length=255, blank=True, verbose_name="Motivo / detalle")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Fecha")

    class Meta:
        verbose_name = "Movimiento de inventario"
        verbose_name_plural = "Movimientos de inventario"
        ordering = ["-created_at"]

    def __str__(self):
        order_ref = f" [Pedido #{self.order_id}]" if self.order_id else ""
        return f"{self.get_movement_type_display()} - {self.supply.name} ({self.quantity}){order_ref}"