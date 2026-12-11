from decimal import Decimal
from django.db import transaction
from django.utils import timezone
from inventory.models import StockMovement
from sales.models import Order
from .models import ProductionOrder


@transaction.atomic
def complete_production_order(prod_order: ProductionOrder) -> ProductionOrder:
    """Marca la orden como terminada y descuenta insumos configurados una sola vez."""
    if not prod_order.stock_deducted:
        requirements = prod_order.product.supply_requirements.select_related("supply").all()
        for req in requirements:
            used_qty = (req.quantity_per_unit or Decimal("0.00")) * prod_order.quantity
            supply = req.supply
            supply.stock_quantity = (supply.stock_quantity or Decimal("0.00")) - used_qty
            supply.save(update_fields=["stock_quantity"])

            StockMovement.objects.create(
                supply=supply,
                movement_type=StockMovement.MovementType.PRODUCCION,
                quantity=-used_qty,
                notes=f"Producción OP #{prod_order.id} ({prod_order.quantity}x {prod_order.product})",
            )
        prod_order.stock_deducted = True

    prod_order.status = ProductionOrder.Status.TERMINADA
    if prod_order.completed_at is None:
        prod_order.completed_at = timezone.now()
    prod_order.save(update_fields=["status", "stock_deducted", "completed_at"])

    if prod_order.order and prod_order.order.status == Order.Status.EN_PRODUCCION:
        prod_order.order.status = Order.Status.LISTO_ENVIO
        prod_order.order.save(update_fields=["status", "updated_at"])

    return prod_order