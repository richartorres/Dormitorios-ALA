from decimal import Decimal
from django.db import transaction
from django.db.models import F

from .models import StockMovement, Supply

DELIVERED_ORDER_STATUS = "ENTREGADO"
RETURN_ORDER_STATUSES = {"DEVUELTO", "NO_ENTREGADO"}


def get_product_supply_requirements(product) -> list[tuple[Supply, Decimal]]:
    """
    Devuelve [(supply, quantity_per_unit), ...] para un producto de catálogo
    a partir de su receta (`recipe_items`).
    """
    if product is None:
        return []
    recipe_mgr = getattr(product, "recipe_items", None)
    if recipe_mgr is None:
        return []

    requirements: list[tuple[Supply, Decimal]] = []
    for item in recipe_mgr.select_related("supply").filter(supply__is_active=True):
        qty = Decimal(str(item.quantity_per_unit or "0"))
        if qty > Decimal("0"):
            requirements.append((item.supply, qty))
    return requirements


@transaction.atomic
def sync_order_inventory(order, previous_status: str, new_status: str) -> dict:
    """
    Sincroniza el inventario al cambiar el estado de un pedido:
    - Al pasar a ENTREGADO: descuenta insumos una sola vez por pedido.
    - Al pasar a DEVUELTO o NO_ENTREGADO (si antes hubo salida por entrega):
      reintegra el stock una sola vez.
    """
    result = {"deducted": False, "returned": False, "items_touched": 0}
    if not order or not order.pk or previous_status == new_status:
        return result

    has_order_fk = any(f.name == "order" for f in StockMovement._meta.get_fields())
    if not has_order_fk:
        return result

    if new_status == DELIVERED_ORDER_STATUS:
        already_deducted = StockMovement.objects.filter(
            order=order,
            movement_type=StockMovement.MovementType.PRODUCCION,
        ).exists()
        if already_deducted:
            return result

        totals_to_deduct: dict[int, tuple[Supply, Decimal]] = {}
        for order_item in order.items.select_related("product").all():
            if not order_item.product_id:
                continue
            order_qty = Decimal(str(order_item.quantity or 0))
            if order_qty <= Decimal("0"):
                continue

            for supply, qty_per_unit in get_product_supply_requirements(order_item.product):
                needed = (qty_per_unit * order_qty).quantize(Decimal("0.01"))
                if needed <= Decimal("0"):
                    continue
                if supply.id in totals_to_deduct:
                    prev_supply, prev_qty = totals_to_deduct[supply.id]
                    totals_to_deduct[supply.id] = (prev_supply, prev_qty + needed)
                else:
                    totals_to_deduct[supply.id] = (supply, needed)

        for supply_id, (supply, needed) in totals_to_deduct.items():
            Supply.objects.filter(pk=supply_id).update(
                stock_quantity=F("stock_quantity") - needed
            )
            StockMovement.objects.create(
                supply=supply,
                order=order,
                movement_type=StockMovement.MovementType.PRODUCCION,
                quantity=-needed,
                notes=f"Salida por entrega pedido #{order.id} ({order.customer_name})",
            )
            result["items_touched"] += 1

        result["deducted"] = result["items_touched"] > 0
        return result

    if new_status in RETURN_ORDER_STATUSES:
        movement_type = (
            StockMovement.MovementType.DEVOLUCION
            if new_status == "DEVUELTO"
            else StockMovement.MovementType.NO_ENTREGADO
        )

        already_returned = StockMovement.objects.filter(
            order=order,
            movement_type__in=[
                StockMovement.MovementType.DEVOLUCION,
                StockMovement.MovementType.NO_ENTREGADO,
            ],
        ).exists()
        if already_returned:
            return result

        deduction_movements = list(
            StockMovement.objects.filter(
                order=order,
                movement_type=StockMovement.MovementType.PRODUCCION,
            ).select_related("supply")
        )
        if not deduction_movements:
            return result

        totals_to_return: dict[int, tuple[Supply, Decimal]] = {}
        for mov in deduction_movements:
            qty_back = abs(Decimal(str(mov.quantity or "0"))).quantize(Decimal("0.01"))
            if qty_back <= Decimal("0"):
                continue
            sid = mov.supply_id
            if sid in totals_to_return:
                s_obj, q_acc = totals_to_return[sid]
                totals_to_return[sid] = (s_obj, q_acc + qty_back)
            else:
                totals_to_return[sid] = (mov.supply, qty_back)

        for supply_id, (supply, qty_back) in totals_to_return.items():
            Supply.objects.filter(pk=supply_id).update(
                stock_quantity=F("stock_quantity") + qty_back
            )
            StockMovement.objects.create(
                supply=supply,
                order=order,
                movement_type=movement_type,
                quantity=qty_back,
                notes=f"Reintegro ({new_status}) pedido #{order.id} ({order.customer_name})",
            )
            result["items_touched"] += 1

        result["returned"] = result["items_touched"] > 0
        return result

    return result