from decimal import Decimal
from django.db import transaction
from sales.models import Order
from .models import DeliveryRecord


@transaction.atomic
def update_delivery_record(
    *,
    delivery: DeliveryRecord,
    new_status: str,
    collected_amount: Decimal | None = None,
    courier_settled: bool | None = None,
    notes: str | None = None,
) -> DeliveryRecord:
    valid_statuses = {choice[0] for choice in DeliveryRecord.DeliveryStatus.choices}
    if new_status not in valid_statuses:
        raise ValueError("Estado de entrega no válido.")

    delivery.status = new_status
    if collected_amount is not None:
        delivery.collected_amount = collected_amount
    elif new_status == DeliveryRecord.DeliveryStatus.ENTREGADO:
        delivery.collected_amount = delivery.order.grand_total
    elif new_status in {
        DeliveryRecord.DeliveryStatus.NO_ENTREGADO,
        DeliveryRecord.DeliveryStatus.DEVUELTO,
    }:
        delivery.collected_amount = Decimal("0.00")

    if courier_settled is not None:
        delivery.courier_settled = courier_settled
    if notes is not None:
        delivery.notes = notes.strip()

    delivery.save()

    # Sincroniza el estado del pedido
    status_map = {
        DeliveryRecord.DeliveryStatus.ASIGNADO: Order.Status.LISTO_ENVIO,
        DeliveryRecord.DeliveryStatus.EN_RUTA: Order.Status.EN_CAMINO,
        DeliveryRecord.DeliveryStatus.ENTREGADO: Order.Status.ENTREGADO,
        DeliveryRecord.DeliveryStatus.NO_ENTREGADO: Order.Status.NO_ENTREGADO,
        DeliveryRecord.DeliveryStatus.DEVUELTO: Order.Status.DEVUELTO,
    }
    mapped_order_status = status_map[new_status]
    if delivery.order.status != mapped_order_status:
        delivery.order.status = mapped_order_status
        delivery.order.save(update_fields=["status", "updated_at"])

    return delivery