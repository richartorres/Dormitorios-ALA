from decimal import Decimal
from django.db import models
from inventory.models import Supply


class Supplier(models.Model):
    name = models.CharField(max_length=150, verbose_name="Proveedor / Empresa")
    contact_name = models.CharField(max_length=120, blank=True, verbose_name="Contacto")
    phone = models.CharField(max_length=30, blank=True, verbose_name="Teléfono")
    notes = models.TextField(blank=True, verbose_name="Notas")
    is_active = models.BooleanField(default=True, verbose_name="Activo")

    class Meta:
        verbose_name = "Proveedor"
        verbose_name_plural = "Proveedores"
        ordering = ["name"]

    def __str__(self):
        return self.name

    @property
    def total_purchased(self):
        return sum((p.total_amount for p in self.purchases.all()), Decimal("0.00"))

    @property
    def total_paid(self):
        return sum((pay.amount for pay in self.payments.all()), Decimal("0.00"))

    @property
    def pending_balance(self):
        return self.total_purchased - self.total_paid


class Purchase(models.Model):
    """Compra de un insumo a un proveedor (puede comprarse en paquetes)."""

    supplier = models.ForeignKey(
        Supplier,
        on_delete=models.PROTECT,
        related_name="purchases",
        verbose_name="Proveedor",
    )
    supply = models.ForeignKey(
        Supply,
        on_delete=models.PROTECT,
        related_name="purchases",
        verbose_name="Insumo",
    )
    packs_quantity = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("1.00"),
        verbose_name="Cantidad de paquetes / lotes",
    )
    units_per_pack = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("1.00"),
        verbose_name="Unidades por paquete",
    )
    pack_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        verbose_name="Precio por paquete ($)",
    )
    notes = models.CharField(max_length=255, blank=True, verbose_name="Observaciones")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Fecha de compra")

    class Meta:
        verbose_name = "Compra a proveedor"
        verbose_name_plural = "Compras a proveedores"
        ordering = ["-created_at"]

    def __str__(self):
        return f"Compra #{self.id or 'Nueva'} - {self.supplier.name} ({self.supply.name})"

    @property
    def total_units(self):
        return self.packs_quantity * self.units_per_pack

    @property
    def total_amount(self):
        return self.packs_quantity * self.pack_price


class SupplierPayment(models.Model):
    """Abono o pago realizado a un proveedor para reducir la deuda."""

    supplier = models.ForeignKey(
        Supplier,
        on_delete=models.CASCADE,
        related_name="payments",
        verbose_name="Proveedor",
    )
    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        verbose_name="Monto abonado ($)",
    )
    payment_method = models.CharField(
        max_length=50,
        blank=True,
        default="Transferencia / Efectivo",
        verbose_name="Medio de pago",
    )
    notes = models.CharField(max_length=255, blank=True, verbose_name="Notas")
    paid_at = models.DateTimeField(auto_now_add=True, verbose_name="Fecha de abono")

    class Meta:
        verbose_name = "Abono a proveedor"
        verbose_name_plural = "Abonos a proveedores"
        ordering = ["-paid_at"]

    def __str__(self):
        return f"Abono ${self.amount} a {self.supplier.name}"