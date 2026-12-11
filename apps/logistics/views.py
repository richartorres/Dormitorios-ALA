from decimal import Decimal, InvalidOperation
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from sales.models import Order
from users.models import User
from .models import DeliveryRecord
from .services import update_delivery_record


def _is_admin(user) -> bool:
    return user.is_superuser or getattr(user, "role", None) == User.Role.ADMIN


def _parse_decimal(raw_value: str):
    cleaned = (raw_value or "").strip().replace(",", ".")
    if not cleaned:
        return None
    try:
        return Decimal(cleaned)
    except InvalidOperation:
        return None


@login_required
def logistics_dashboard(request):
    if not _is_admin(request.user):
        return redirect("core:seller_portal")

    couriers = list(User.objects.filter(is_active=True).order_by("username"))
    couriers_map = {str(c.id): c for c in couriers}

    if request.method == "POST":
        order = get_object_or_404(Order, pk=request.POST.get("order_id"))
        delivery, _ = DeliveryRecord.objects.get_or_create(order=order)

        raw_courier_id = (request.POST.get("courier") or "").strip()
        if raw_courier_id and raw_courier_id in couriers_map:
            delivery.courier = couriers_map[raw_courier_id]
        else:
            delivery.courier = None
        delivery.save(update_fields=["courier"])

        new_status = (
            request.POST.get("status") or DeliveryRecord.DeliveryStatus.ASIGNADO
        ).strip()
        collected = _parse_decimal(request.POST.get("collected_amount", ""))
        settled = request.POST.get("courier_settled") == "on"
        notes = (request.POST.get("notes") or "").strip()

        update_delivery_record(
            delivery=delivery,
            new_status=new_status,
            collected_amount=collected,
            courier_settled=settled,
            notes=notes,
        )
        messages.success(request, f"Entrega del pedido #{order.id} actualizada.")
        return redirect("logistics:dashboard")

    selected_courier = (request.GET.get("courier") or "").strip()
    selected_status = (request.GET.get("status") or "").strip()
    valid_statuses = {choice[0] for choice in DeliveryRecord.DeliveryStatus.choices}
    if selected_status not in valid_statuses:
        selected_status = ""

    selected_settled = (request.GET.get("settled") or "").strip().lower()
    if selected_settled not in {"pending", "yes"}:
        selected_settled = ""

    orders_qs = (
        Order.objects.select_related("seller", "delivery_record", "delivery_record__courier")
        .prefetch_related("items__product")
        .order_by("-id")
    )

    if selected_courier == "unassigned":
        orders_qs = orders_qs.filter(delivery_record__courier__isnull=True)
    elif selected_courier.isdigit():
        orders_qs = orders_qs.filter(delivery_record__courier_id=int(selected_courier))
    else:
        selected_courier = ""

    if selected_status:
        if selected_status == DeliveryRecord.DeliveryStatus.ASIGNADO:
            orders_qs = orders_qs.filter(
                delivery_record__isnull=True
            ) | orders_qs.filter(delivery_record__status=selected_status)
        else:
            orders_qs = orders_qs.filter(delivery_record__status=selected_status)

    if selected_settled == "yes":
        orders_qs = orders_qs.filter(delivery_record__courier_settled=True)
    elif selected_settled == "pending":
        orders_qs = orders_qs.exclude(delivery_record__courier_settled=True)

    orders_list = list(orders_qs[:40])

    rows = []
    total_collected = Decimal("0.00")
    unsettled_courier_total = Decimal("0.00")
    pending_deliveries_count = 0

    for o in orders_list:
        rec = getattr(o, "delivery_record", None)
        current_status = (
            rec.status if rec else DeliveryRecord.DeliveryStatus.ASIGNADO
        )
        collected_val = rec.collected_amount if (rec and rec.collected_amount) else Decimal("0.00")
        is_settled = bool(rec and rec.courier_settled)

        total_collected += collected_val
        if not is_settled:
            unsettled_courier_total += o.courier_fee or Decimal("0.00")
        if current_status != DeliveryRecord.DeliveryStatus.ENTREGADO:
            pending_deliveries_count += 1

        rows.append(
            {
                "order": o,
                "delivery": rec,
                "current_status": current_status,
                "collected_val": collected_val,
                "is_settled": is_settled,
            }
        )

    return render(
        request,
        "logistics/dashboard.html",
        {
            "rows": rows,
            "couriers": couriers,
            "status_choices": DeliveryRecord.DeliveryStatus.choices,
            "selected_courier": selected_courier,
            "selected_status": selected_status,
            "selected_settled": selected_settled,
            "total_collected": total_collected,
            "unsettled_courier_total": unsettled_courier_total,
            "pending_deliveries_count": pending_deliveries_count,
        },
    )