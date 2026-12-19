from datetime import date
from decimal import Decimal, InvalidOperation
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from xhtml2pdf import pisa

from catalog.models import Product
from users.models import User
from .models import Order
from .services import (
    create_order_with_items,
    filter_orders_by_period,
    filter_orders_by_scope,
    summarize_orders,
    update_order_status,
)


def _is_admin(user) -> bool:
    return user.is_superuser or getattr(user, "role", None) == User.Role.ADMIN


def _parse_iso_date(raw_value: str):
    if not raw_value:
        return None
    try:
        return date.fromisoformat(raw_value.strip())
    except ValueError:
        return None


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
        value = int((raw_value or "").strip())
        return value if value > 0 else default
    except ValueError:
        return default


def _build_items_from_post(post_data, active_products_map: dict[int, Product]) -> list[dict]:
    items_data: list[dict] = []

    # 1. Ítems de catálogo (múltiples filas o campo único de compatibilidad)
    product_ids = post_data.getlist("product_id[]") or post_data.getlist("product_id")
    quantities = post_data.getlist("quantity[]") or post_data.getlist("quantity")
    sale_prices = post_data.getlist("product_sale_price[]") or post_data.getlist(
        "product_sale_price"
    )

    if not product_ids and post_data.get("product"):
        product_ids = [post_data.get("product")]
        quantities = [post_data.get("quantity", "1")]
        sale_prices = [post_data.get("product_sale_price", "")]

    for idx, raw_pid in enumerate(product_ids):
        pid_str = (raw_pid or "").strip()
        if not pid_str:
            continue
        try:
            pid = int(pid_str)
        except ValueError:
            continue
        product = active_products_map.get(pid)
        if not product:
            continue
        qty = _parse_positive_int(quantities[idx] if idx < len(quantities) else "1", 1)

        raw_sale = (sale_prices[idx] if idx < len(sale_prices) else "").strip()
        item_payload = {
            "product": product,
            "quantity": qty,
        }
        if raw_sale != "":
            item_payload["unit_sale_price"] = _parse_decimal(
                raw_sale, product.public_price
            )

        items_data.append(item_payload)

    # 2. Ítems libres / extras (ej. "2 patas extra", "Almohadas")
    extra_descriptions = post_data.getlist("extra_description[]") or post_data.getlist(
        "extra_description"
    )
    extra_quantities = post_data.getlist("extra_quantity[]") or post_data.getlist(
        "extra_quantity"
    )
    extra_sale_prices = post_data.getlist("extra_sale_price[]") or post_data.getlist(
        "extra_sale_price"
    )
    extra_factory_prices = post_data.getlist("extra_factory_price[]") or post_data.getlist(
        "extra_factory_price"
    )

    for idx, raw_desc in enumerate(extra_descriptions):
        desc = (raw_desc or "").strip()
        if not desc:
            continue
        qty = _parse_positive_int(
            extra_quantities[idx] if idx < len(extra_quantities) else "1", 1
        )
        sale_price = _parse_decimal(
            extra_sale_prices[idx] if idx < len(extra_sale_prices) else "0",
            Decimal("0.00"),
        )
        factory_price = _parse_decimal(
            extra_factory_prices[idx] if idx < len(extra_factory_prices) else "0",
            Decimal("0.00"),
        )
        items_data.append(
            {
                "product": None,
                "custom_description": desc,
                "quantity": qty,
                "unit_sale_price": sale_price,
                "unit_factory_price": factory_price,
            }
        )

    return items_data


@login_required
def order_list(request):
    is_admin = _is_admin(request.user)
    base_qs = Order.objects.prefetch_related("items__product", "seller")
    if not is_admin:
        base_qs = base_qs.filter(seller=request.user)

    has_query_params = bool(request.GET)
    default_period = "all" if is_admin else "today"
    default_scope = "active" if is_admin else "all"

    if has_query_params:
        period = (request.GET.get("period") or "all").strip()
        raw_scope = (request.GET.get("scope") or "all").strip().lower()
    else:
        period = default_period
        raw_scope = default_scope

    start_date = _parse_iso_date(request.GET.get("start_date", ""))
    end_date = _parse_iso_date(request.GET.get("end_date", ""))

    period_orders, period_label = filter_orders_by_period(
        base_qs,
        period=period,
        start_date=start_date,
        end_date=end_date,
    )

    status_filter = request.GET.get("status", "").strip()
    valid_statuses = {choice[0] for choice in Order.Status.choices}
    if status_filter not in valid_statuses:
        status_filter = ""

    scope = raw_scope if raw_scope in {"active", "closed", "all"} else default_scope

    if status_filter:
        orders = period_orders.filter(status=status_filter)
        scope_label = f"Estado: {dict(Order.Status.choices).get(status_filter)}"
    else:
        orders, scope_label = filter_orders_by_scope(period_orders, scope=scope)

    orders_list = list(orders)
    summary = summarize_orders(orders_list)
    units_sold = sum(
        (item.quantity for o in orders_list for item in o.items.all()), 0
    )

    return render(
        request,
        "sales/order_list.html",
        {
            "orders": orders_list,
            "statuses": Order.Status.choices,
            "selected_status": status_filter,
            "scope": scope,
            "scope_label": scope_label,
            "period": period,
            "period_label": period_label,
            "start_date": start_date,
            "end_date": end_date,
            "is_admin": is_admin,
            "orders_count": summary["orders_count"],
            "units_sold": units_sold,
            "total_sold": summary["total_sold"],
            "total_seller_profit": summary["total_seller_profit"],
            "total_factory": summary["total_factory"],
        },
    )


@login_required
def order_create(request):
    products_qs = Product.objects.filter(is_active=True).select_related("category")
    products = list(products_qs)
    products_map = {p.id: p for p in products}
    is_admin = _is_admin(request.user)
    default_sale_type = (
        Order.SaleType.DIRECT if is_admin else Order.SaleType.RESELLER
    )

    if request.method == "POST":
        sale_type = default_sale_type if not is_admin else request.POST.get(
            "sale_type", default_sale_type
        )
        valid_sale_types = {choice[0] for choice in Order.SaleType.choices}
        if sale_type not in valid_sale_types:
            sale_type = default_sale_type

        customer_name = request.POST.get("customer_name", "")
        customer_phone = request.POST.get("customer_phone", "")
        neighborhood = request.POST.get("neighborhood", "")
        address = request.POST.get("address", "")
        notes = request.POST.get("notes", "")

        delivery_fee = _parse_decimal(request.POST.get("delivery_fee", "0"), Decimal("0.00"))
        courier_fee = _parse_decimal(request.POST.get("courier_fee", "0"), Decimal("0.00"))

        items_data = _build_items_from_post(request.POST, products_map)
        if not items_data:
            messages.error(
                request,
                "Debes seleccionar al menos un producto del catálogo o agregar un ítem/extra.",
            )
            return render(
                request,
                "sales/order_form.html",
                {
                    "products": products,
                    "sale_types": Order.SaleType.choices,
                    "default_sale_type": default_sale_type,
                    "is_admin": is_admin,
                },
            )

        order = create_order_with_items(
            seller=request.user,
            sale_type=sale_type,
            customer_name=customer_name,
            customer_phone=customer_phone,
            neighborhood=neighborhood,
            address=address,
            items_data=items_data,
            delivery_fee=delivery_fee,
            courier_fee=courier_fee,
            notes=notes,
        )
        messages.success(request, f"Pedido #{order.id} creado correctamente.")
        return redirect("sales:order_list")

    return render(
        request,
        "sales/order_form.html",
        {
            "products": products,
            "sale_types": Order.SaleType.choices,
            "default_sale_type": default_sale_type,
            "is_admin": is_admin,
        },
    )


@login_required
def order_update_status(request, pk: int):
    if request.method != "POST":
        return redirect("sales:order_list")

    if not _is_admin(request.user):
        return HttpResponseForbidden(
            "Solo administración puede cambiar el estado de los pedidos."
        )

    order = get_object_or_404(Order, pk=pk)
    new_status = request.POST.get("status", "").strip()

    try:
        update_order_status(order=order, new_status=new_status)
        messages.success(
            request,
            f"Estado del pedido #{order.id} actualizado a {order.get_status_display()}.",
        )
    except ValueError as exc:
        messages.error(request, str(exc))

    return redirect("sales:order_list")


@login_required
def order_invoice_pdf(request, pk: int):
    order = get_object_or_404(Order.objects.prefetch_related("items__product"), pk=pk)
    if not (_is_admin(request.user) or order.seller_id == request.user.id):
        return HttpResponseForbidden("No tienes permiso para ver esta factura.")

    html = render_to_string("sales/invoice_pdf.html", {"order": order})
    response = HttpResponse(content_type="application/pdf")
    response["Content-Disposition"] = f'inline; filename="factura_pedido_{order.id}.pdf"'
    pisa.CreatePDF(html, dest=response)
    return response