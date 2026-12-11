from decimal import Decimal, InvalidOperation
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from catalog.models import Product
from sales.models import Order
from users.models import User
from .models import ProductionOrder
from .services import complete_production_order


def _is_admin(user) -> bool:
    return user.is_superuser or getattr(user, "role", None) == User.Role.ADMIN


def _parse_decimal(raw_value: str, default: Decimal = Decimal("0.00")) -> Decimal:
    cleaned = (raw_value or "").strip().replace(",", ".")
    if not cleaned:
        return default
    try:
        return Decimal(cleaned)
    except InvalidOperation:
        return default


def _parse_positive_int(raw_value: str, default: int = 1) -> int:
    try:
        val = int((raw_value or "").strip())
        return val if val > 0 else default
    except ValueError:
        return default


@login_required
def production_dashboard(request):
    if not _is_admin(request.user):
        return redirect("core:seller_portal")

    if request.method == "POST":
        action = (request.POST.get("action") or "").strip()

        if action == "create_op":
            product = get_object_or_404(Product, pk=request.POST.get("product"))
            qty = _parse_positive_int(request.POST.get("quantity", "1"), 1)
            labor = _parse_decimal(
                request.POST.get("labor_cost_per_unit", "0"), Decimal("0.00")
            )
            order_id = (request.POST.get("order") or "").strip() or None
            worker_id = (request.POST.get("worker") or "").strip() or None
            notes = (request.POST.get("notes") or "").strip()

            order_obj = (
                get_object_or_404(Order, pk=order_id) if order_id is not None else None
            )
            worker_obj = (
                get_object_or_404(User, pk=worker_id, is_active=True)
                if worker_id is not None
                else None
            )

            ProductionOrder.objects.create(
                product=product,
                quantity=qty,
                labor_cost_per_unit=labor,
                order=order_obj,
                worker=worker_obj,
                status=ProductionOrder.Status.EN_PROCESO,
                notes=notes,
            )
            messages.success(request, "Orden de producción creada.")
            return redirect("production:dashboard")

        if action == "complete_op":
            op = get_object_or_404(ProductionOrder, pk=request.POST.get("op_id"))
            complete_production_order(op)
            messages.success(request, f"OP #{op.id} terminada e insumos descontados.")
            return redirect("production:dashboard")

    products = list(Product.objects.filter(is_active=True).select_related("category"))
    open_orders = list(
        Order.objects.exclude(
            status__in=[Order.Status.ENTREGADO, Order.Status.DEVUELTO]
        )
        .prefetch_related("items__product")
        .order_by("-created_at")[:25]
    )
    workers = list(User.objects.filter(is_active=True).order_by("username"))

    selected_worker_id = (request.GET.get("worker") or "").strip()
    selected_status = (request.GET.get("status") or "").strip()
    valid_statuses = {choice[0] for choice in ProductionOrder.Status.choices}
    if selected_status not in valid_statuses:
        selected_status = ""

    base_ops_qs = ProductionOrder.objects.select_related(
        "product", "worker", "order"
    ).prefetch_related("order__items__product")

    # Resumen de carga activa por operario para ver rápido qué le toca a cada quien
    active_ops = list(
        base_ops_qs.exclude(status=ProductionOrder.Status.TERMINADA)
    )
    worker_load_map: dict[int, dict] = {}
    unassigned_active_count = 0
    for op in active_ops:
        if op.worker_id:
            entry = worker_load_map.setdefault(
                op.worker_id,
                {
                    "worker": op.worker,
                    "ops_count": 0,
                    "units_count": 0,
                },
            )
            entry["ops_count"] += 1
            entry["units_count"] += op.quantity
        else:
            unassigned_active_count += 1

    filtered_ops_qs = base_ops_qs
    if selected_worker_id == "unassigned":
        filtered_ops_qs = filtered_ops_qs.filter(worker__isnull=True)
    elif selected_worker_id.isdigit():
        filtered_ops_qs = filtered_ops_qs.filter(worker_id=int(selected_worker_id))
    else:
        selected_worker_id = ""

    if selected_status:
        filtered_ops_qs = filtered_ops_qs.filter(status=selected_status)

    prod_orders = list(filtered_ops_qs[:30])

    return render(
        request,
        "production/dashboard.html",
        {
            "products": products,
            "open_orders": open_orders,
            "workers": workers,
            "prod_orders": prod_orders,
            "statuses": ProductionOrder.Status.choices,
            "selected_worker_id": selected_worker_id,
            "selected_status": selected_status,
            "worker_loads": list(worker_load_map.values()),
            "unassigned_active_count": unassigned_active_count,
            "active_ops_count": len(active_ops),
        },
    )