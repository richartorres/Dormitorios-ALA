from decimal import Decimal
from django.conf import settings
from django.db import models
from catalog.models import Product


class Order(models.Model):
    class Status(models.TextChoices):
        RECIBIDO = "RECIBIDO", "Recibido"
        EN_PRODUCCION = "EN_PRODUCCION", "En producción"
        LISTO_ENVIO = "LISTO_ENVIO", "Listo para envío"
        EN_CAMINO = "EN_CAMINO", "En camino"
        ENTREGADO = "ENTREGADO", "Entregado"
        NO_ENTREGADO = "NO_ENTREGADO", "No entregado"
        DEVUELTO = "DEVUELTO", "Devuelto"

    class SaleType(models.TextChoices):
        RESELLER = "RESELLER", "Venta por revendedor / vendedor"
        DIRECT = "DIRECT", "Venta directa de fábrica"

    seller = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="orders",
        verbose_name="Vendedor / Registrado por",
    )
    sale_type = models.CharField(
        max_length=15,
        choices=SaleType.choices,
        default=SaleType.RESELLER,
        verbose_name="Tipo de venta",
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.RECIBIDO,
        verbose_name="Estado del pedido",
    )

    # Datos del cliente y entrega
    customer_name = models.CharField(max_length=150, verbose_name="Nombre del cliente")
    customer_phone = models.CharField(max_length=30, verbose_name="Teléfono")
    neighborhood = models.CharField(max_length=120, verbose_name="Barrio / Sector")
    address = models.CharField(max_length=255, verbose_name="Dirección")
    notes = models.TextField(blank=True, verbose_name="Observaciones")

    # Logística contra entrega
    delivery_fee = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        verbose_name="Valor del domicilio",
    )
    courier_fee = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        verbose_name="Pago al domiciliario",
    )

    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Fecha de creación")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Última actualización")

    class Meta:
        verbose_name = "Pedido"
        verbose_name_plural = "Pedidos"
        ordering = ["-created_at"]

    def __str__(self):
        return f"Pedido #{self.id or 'Nuevo'} - {self.customer_name} ({self.get_status_display()})"

    @property
    def products_total(self):
        return sum((item.line_total for item in self.items.all()), Decimal("0.00"))

    @property
    def factory_total(self):
        return sum((item.factory_line_total for item in self.items.all()), Decimal("0.00"))

    @property
    def delivery_shortfall(self):
        """Diferencia que debe cubrir el vendedor si pagó al domiciliario más de lo cobrado."""
        diff = (self.courier_fee or Decimal("0.00")) - (
            self.delivery_fee or Decimal("0.00")
        )
        return diff if diff > Decimal("0.00") else Decimal("0.00")

    @property
    def seller_profit_total(self):
        gross_profit = sum(
            (item.seller_profit for item in self.items.all()), Decimal("0.00")
        )
        return gross_profit - self.delivery_shortfall

    @property
    def grand_total(self):
        return self.products_total + self.delivery_fee


class OrderItem(models.Model):
    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name="items",
        verbose_name="Pedido",
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.PROTECT,
        related_name="order_items",
        verbose_name="Producto",
        null=True,
        blank=True,
    )
    custom_description = models.CharField(
        max_length=255,
        blank=True,
        verbose_name="Concepto / detalle libre",
    )
    quantity = models.PositiveIntegerField(default=1, verbose_name="Cantidad")

    # Valores congelados al momento de la venta
    unit_sale_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        verbose_name="Precio unitario de venta",
    )
    unit_factory_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        verbose_name="Precio unitario fábrica / base",
    )

    class Meta:
        verbose_name = "Ítem del pedido"
        verbose_name_plural = "Ítems del pedido"

    def save(self, *args, **kwargs):
        if self.product_id:
            if self.unit_sale_price is None:
                self.unit_sale_price = self.product.public_price
            if self.unit_factory_price is None:
                self.unit_factory_price = self.product.reseller_price
        super().save(*args, **kwargs)

    @property
    def display_name(self):
        if self.product_id and self.product:
            return str(self.product)
        return (self.custom_description or "").strip() or "Ítem adicional"

    @property
    def line_total(self):
        return (self.unit_sale_price or Decimal("0.00")) * self.quantity

    @property
    def factory_line_total(self):
        return (self.unit_factory_price or Decimal("0.00")) * self.quantity

    @property
    def seller_profit(self):
        return self.line_total - self.factory_line_total

    def __str__(self):
        return f"{self.quantity}x {self.display_name}"