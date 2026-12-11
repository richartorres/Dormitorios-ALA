from decimal import Decimal
from django.conf import settings
from django.db import models
from sales.models import Order


class DeliveryRecord(models.Model):
    """Control de envío y liquidación contra entrega de un pedido."""

    class DeliveryStatus(models.TextChoices):
        ASIGNADO = "ASIGNADO", "Asignado"
        EN_RUTA = "EN_RUTA", "En ruta"
        ENTREGADO = "ENTREGADO", "Entregado y cobrado"
        NO_ENTREGADO = "NO_ENTREGADO", "No entregado"
        DEVUELTO = "DEVUELTO", "Devuelto a fábrica"

    order = models.OneToOneField(
        Order,
        on_delete=models.CASCADE,
        related_name="delivery_record",
        verbose_name="Pedido",
    )
    courier = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="deliveries",
        verbose_name="Domiciliario / Transportador",
    )
    status = models.CharField(
        max_length=15,
        choices=DeliveryStatus.choices,
        default=DeliveryStatus.ASIGNADO,
        verbose_name="Estado de entrega",
    )
    collected_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        verbose_name="Dinero recaudado contra entrega ($)",
    )
    courier_settled = models.BooleanField(
        default=False,
        verbose_name="Pago al domiciliario liquidado",
    )
    notes = models.CharField(max_length=255, blank=True, verbose_name="Novedad de entrega")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Última actualización")

    class Meta:
        verbose_name = "Registro de entrega"
        verbose_name_plural = "Registros de entrega"
        ordering = ["-updated_at"]

    def __str__(self):
        return f"Entrega Pedido #{self.order_id} - {self.get_status_display()}"

    @property
    def expected_collection(self):
        if self.status in {self.DeliveryStatus.NO_ENTREGADO, self.DeliveryStatus.DEVUELTO}:
            return Decimal("0.00")
        return self.order.grand_total