from decimal import Decimal
from django.db import transaction
from inventory.models import StockMovement
from .models import Purchase, SupplierPayment


@transaction.atomic
def register_purchase(
    *,
    supplier,
    supply,
    packs_quantity: Decimal,
    units_per_pack: Decimal,
    pack_price: Decimal,
    notes: str = "",
) -> Purchase:
    purchase = Purchase.objects.create(
        supplier=supplier,
        supply=supply,
        packs_quantity=packs_quantity,
        units_per_pack=units_per_pack,
        pack_price=pack_price,
        notes=notes.strip(),
    )

    total_units = purchase.total_units

    # Actualiza precio de paquete, costo unitario y stock del insumo
    supply.pack_size = units_per_pack
    supply.last_pack_price = pack_price
    supply.stock_quantity = (supply.stock_quantity or Decimal("0.00")) + total_units
    supply.save()

    StockMovement.objects.create(
        supply=supply,
        movement_type=StockMovement.MovementType.COMPRA,
        quantity=total_units,
        notes=f"Compra #{purchase.id} a {supplier.name} ({packs_quantity} x {units_per_pack})",
    )
    return purchase


def register_supplier_payment(
    *,
    supplier,
    amount: Decimal,
    payment_method: str = "Transferencia / Efectivo",
    notes: str = "",
) -> SupplierPayment:
    if amount <= 0:
        raise ValueError("El monto del abono debe ser mayor a cero.")
    return SupplierPayment.objects.create(
        supplier=supplier,
        amount=amount,
        payment_method=payment_method.strip() or "Transferencia / Efectivo",
        notes=notes.strip(),
    )