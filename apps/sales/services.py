from datetime import timedelta
from decimal import Decimal
from django.db import transaction
from django.utils import timezone
from .models import Order, OrderItem
from inventory.services import sync_order_inventory


CLOSED_ORDER_STATUSES = (
    Order.Status.ENTREGADO,
    Order.Status.DEVUELTO,
)


@transaction.atomic
def create_order_with_items(
    *,
    seller,
    sale_type: str,
    customer_name: str,
    customer_phone: str,
    neighborhood: str,
    address: str,
    items_data: list[dict],
    delivery_fee: Decimal,
    courier_fee: Decimal = Decimal("0.00"),
    notes: str = "",
) -> Order:
    """Crea un pedido con uno o varios ítems (de catálogo o extras libres) congelando precios."""
    if not items_data:
        raise ValueError("El pedido debe tener al menos un ítem.")

    order = Order.objects.create(
        seller=seller,
        sale_type=sale_type,
        customer_name=customer_name.strip(),
        customer_phone=customer_phone.strip(),
        neighborhood=neighborhood.strip(),
        address=address.strip(),
        delivery_fee=delivery_fee,
        courier_fee=courier_fee,
        notes=notes.strip(),
    )

    for entry in items_data:
        product = entry.get("product")
        custom_description = (entry.get("custom_description") or "").strip()
        quantity = max(1, int(entry.get("quantity", 1) or 1))

        if not product and not custom_description:
            raise ValueError("Cada ítem debe tener un producto o una descripción libre.")

        if product is not None:
            raw_sale = entry.get("unit_sale_price")
            unit_sale_price = (
                Decimal(str(raw_sale))
                if raw_sale is not None
                else product.public_price
            )
            if unit_sale_price < Decimal("0.00"):
                raise ValueError("El precio de venta no puede ser negativo.")

            # El precio base de fábrica siempre se congela desde el catálogo
            unit_factory_price = product.reseller_price
        else:
            raw_sale = entry.get("unit_sale_price")
            raw_factory = entry.get("unit_factory_price")
            unit_sale_price = Decimal(str(raw_sale if raw_sale is not None else "0.00"))
            unit_factory_price = Decimal(str(raw_factory if raw_factory is not None else "0.00"))
            if unit_sale_price < Decimal("0.00") or unit_factory_price < Decimal("0.00"):
                raise ValueError("Los precios de los ítems libres no pueden ser negativos.")

        OrderItem.objects.create(
            order=order,
            product=product,
            custom_description=custom_description,
            quantity=quantity,
            unit_sale_price=unit_sale_price,
            unit_factory_price=unit_factory_price,
        )

    return order


@transaction.atomic
def create_order_with_item(
    *,
    seller,
    sale_type: str,
    customer_name: str,
    customer_phone: str,
    neighborhood: str,
    address: str,
    product,
    quantity: int,
    delivery_fee: Decimal,
    courier_fee: Decimal = Decimal("0.00"),
    notes: str = "",
) -> Order:
    """Compatibilidad para crear un pedido de un solo producto de catálogo."""
    return create_order_with_items(
        seller=seller,
        sale_type=sale_type,
        customer_name=customer_name,
        customer_phone=customer_phone,
        neighborhood=neighborhood,
        address=address,
        items_data=[
            {
                "product": product,
                "quantity": quantity,
            }
        ],
        delivery_fee=delivery_fee,
        courier_fee=courier_fee,
        notes=notes,
    )


@transaction.atomic
def update_order_status(*, order: Order, new_status: str) -> Order:
    """Actualiza el estado del pedido si es un estado válido y sincroniza inventario."""
    valid_statuses = {choice[0] for choice in Order.Status.choices}
    if new_status not in valid_statuses:
        raise ValueError("Estado de pedido no válido.")

    previous_status = order.status
    order.status = new_status
    order.save(update_fields=["status", "updated_at"])

    sync_order_inventory(
        order=order,
        previous_status=previous_status,
        new_status=new_status,
    )
    return order


def filter_orders_by_scope(queryset, scope: str = "active"):
    """Filtra pedidos por bandeja operativa: activos (pendientes), cerrados o todos."""
    normalized = (scope or "active").strip().lower()
    if normalized == "closed":
        return queryset.filter(status__in=CLOSED_ORDER_STATUSES), "Historial (cerrados)"
    if normalized == "all":
        return queryset, "Todos los pedidos"
    return queryset.exclude(status__in=CLOSED_ORDER_STATUSES), "Activos (en proceso)"


def filter_orders_by_period(queryset, period: str = "all", start_date=None, end_date=None):
    """Filtra un queryset de Order por período predefinido o rango de fechas."""
    now = timezone.localtime(timezone.now())
    today = now.date()

    if start_date or end_date:
        if start_date:
            queryset = queryset.filter(created_at__date__gte=start_date)
        if end_date:
            queryset = queryset.filter(created_at__date__lte=end_date)
        return queryset, "Rango personalizado"

    if period == "today":
        return queryset.filter(created_at__date=today), "Hoy"
    if period == "week":
        week_start = today - timedelta(days=today.weekday())
        return queryset.filter(created_at__date__gte=week_start), "Esta semana"
    if period == "month":
        month_start = today.replace(day=1)
        return queryset.filter(created_at__date__gte=month_start), "Este mes"
    if period == "last_month":
        first_this_month = today.replace(day=1)
        last_prev_month = first_this_month - timedelta(days=1)
        first_prev_month = last_prev_month.replace(day=1)
        return queryset.filter(
            created_at__date__gte=first_prev_month,
            created_at__date__lte=last_prev_month,
        ), "Mes anterior"
    if period == "year":
        year_start = today.replace(month=1, day=1)
        return queryset.filter(created_at__date__gte=year_start), "Este año"

    return queryset, "Todo el historial"


def summarize_orders(orders) -> dict:
    """Calcula totales clave de un conjunto de pedidos."""
    total_sold = Decimal("0.00")
    total_seller_profit = Decimal("0.00")
    total_factory = Decimal("0.00")
    count = 0

    for order in orders:
        count += 1
        total_sold += order.products_total
        total_seller_profit += order.seller_profit_total
        total_factory += order.factory_total

    return {
        "orders_count": count,
        "total_sold": total_sold,
        "total_seller_profit": total_seller_profit,
        "total_factory": total_factory,
    }