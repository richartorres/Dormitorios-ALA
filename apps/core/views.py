from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.template.loader import render_to_string
from django.utils import timezone
from xhtml2pdf import pisa

from inventory.models import Supply
from purchasing.models import Supplier
from sales.models import Order
from users.views import is_admin_user


PRESET_PERIODS = {"all", "today", "week", "month", "last_month", "year"}


def _is_admin(user):
    return is_admin_user(user)


def _parse_iso_date(raw_str: str):
    if not raw_str:
        return None
    try:
        return date.fromisoformat(raw_str.strip())
    except ValueError:
        return None


def _resolve_date_range(request):
    today = timezone.localdate()
    raw_period = (request.GET.get("period") or "all").strip()
    start_str = (request.GET.get("start_date") or "").strip()
    end_str = (request.GET.get("end_date") or "").strip()

    parsed_start = _parse_iso_date(start_str)
    parsed_end = _parse_iso_date(end_str)

    start_date = None
    end_date = None
    label = "Todo el historial"

    if raw_period in PRESET_PERIODS and raw_period != "all":
        period = raw_period
        if period == "today":
            start_date = end_date = today
            label = f"Hoy ({today})"
        elif period == "week":
            start_date = today - timedelta(days=today.weekday())
            end_date = today
            label = f"Esta semana ({start_date} al {end_date})"
        elif period == "month":
            start_date = today.replace(day=1)
            end_date = today
            label = f"Este mes ({start_date} al {end_date})"
        elif period == "last_month":
            first_this_month = today.replace(day=1)
            last_prev_month = first_this_month - timedelta(days=1)
            start_date = last_prev_month.replace(day=1)
            end_date = last_prev_month
            label = f"Mes anterior ({start_date} al {end_date})"
        elif period == "year":
            start_date = today.replace(month=1, day=1)
            end_date = today
            label = f"Este año ({start_date} al {end_date})"
    elif raw_period == "custom" or (
        raw_period not in PRESET_PERIODS and (parsed_start or parsed_end)
    ):
        start_date = parsed_start
        end_date = parsed_end
        if start_date and end_date and start_date > end_date:
            start_date, end_date = end_date, start_date
        if start_date or end_date:
            period = "custom"
            label = f"Del {start_date or 'inicio'} al {end_date or today}"
        else:
            period = "all"
            label = "Todo el historial"
    else:
        period = "all"
        label = "Todo el historial"

    return period, start_date, end_date, label, today


def _build_summary_context(request, period, start_date, end_date, period_label, today):
    orders_qs = (
        Order.objects.prefetch_related("items__product__recipe_items__supply")
        .select_related("seller")
        .all()
    )
    if start_date:
        orders_qs = orders_qs.filter(created_at__date__gte=start_date)
    if end_date:
        orders_qs = orders_qs.filter(created_at__date__lte=end_date)

    active_orders = list(
        orders_qs.exclude(
            status__in=[Order.Status.DEVUELTO, Order.Status.NO_ENTREGADO]
        )
    )
    delivered_orders = [
        o for o in active_orders if o.status == Order.Status.ENTREGADO
    ]

    gross_sales = sum(
        (Decimal(str(o.products_total or "0.00")) for o in active_orders),
        Decimal("0.00"),
    ).quantize(Decimal("0.01"))

    factory_total = sum(
        (Decimal(str(o.factory_total or "0.00")) for o in active_orders),
        Decimal("0.00"),
    ).quantize(Decimal("0.01"))

    seller_profit_total = sum(
        (Decimal(str(o.seller_profit_total or "0.00")) for o in active_orders),
        Decimal("0.00"),
    ).quantize(Decimal("0.01"))

    direct_sales_total = sum(
        (
            Decimal(str(o.products_total or "0.00"))
            for o in active_orders
            if o.sale_type == Order.SaleType.DIRECT
        ),
        Decimal("0.00"),
    ).quantize(Decimal("0.01"))

    reseller_factory_total = sum(
        (
            Decimal(str(o.factory_total or "0.00"))
            for o in active_orders
            if o.sale_type == Order.SaleType.RESELLER
        ),
        Decimal("0.00"),
    ).quantize(Decimal("0.01"))

    supplies_cost_total = Decimal("0.00")
    labor_total = Decimal("0.00")

    for order in active_orders:
        for item in order.items.all():
            qty = Decimal(str(item.quantity or "0"))
            product = getattr(item, "product", None)
            if not product:
                continue
            supplies_cost_total += (
                Decimal(str(product.recipe_supplies_cost or "0.00")) * qty
            )
            labor_total += Decimal(str(product.labor_cost or "0.00")) * qty

    supplies_cost_total = supplies_cost_total.quantize(Decimal("0.01"))
    labor_total = labor_total.quantize(Decimal("0.01"))
    manufacturing_cost_total = (supplies_cost_total + labor_total).quantize(
        Decimal("0.01")
    )
    factory_gross_margin = (factory_total - manufacturing_cost_total).quantize(
        Decimal("0.01")
    )

    collected_total = sum(
        (Decimal(str(o.grand_total or "0.00")) for o in delivered_orders),
        Decimal("0.00"),
    ).quantize(Decimal("0.01"))

    unsettled_courier_total = sum(
        (Decimal(str(o.courier_fee or "0.00")) for o in delivered_orders),
        Decimal("0.00"),
    ).quantize(Decimal("0.01"))

    suppliers = Supplier.objects.prefetch_related("purchases", "payments").filter(
        is_active=True
    )
    suppliers_debt = sum(
        (Decimal(str(s.pending_balance or "0.00")) for s in suppliers),
        Decimal("0.00"),
    ).quantize(Decimal("0.01"))

    low_stock_supplies = [
        sp
        for sp in Supply.objects.filter(is_active=True)
        if sp.stock_quantity <= sp.min_stock
    ]

    return {
        "period": period,
        "start_date": start_date,
        "end_date": end_date,
        "period_label": period_label,
        "today": today,
        "gross_sales": gross_sales,
        "factory_total": factory_total,
        "seller_profit_total": seller_profit_total,
        "direct_sales_total": direct_sales_total,
        "reseller_factory_total": reseller_factory_total,
        "supplies_cost_total": supplies_cost_total,
        "labor_total": labor_total,
        "manufacturing_cost_total": manufacturing_cost_total,
        "factory_gross_margin": factory_gross_margin,
        "collected_total": collected_total,
        "unsettled_courier_total": unsettled_courier_total,
        "suppliers_debt": suppliers_debt,
        "low_stock_supplies": low_stock_supplies,
    }


@login_required
def post_login_redirect(request):
    if _is_admin(request.user):
        return redirect("core:summary")
    return redirect("sales:order_list")


@login_required
def business_summary(request):
    if not _is_admin(request.user):
        return redirect("sales:order_list")

    period, start_date, end_date, period_label, today = _resolve_date_range(request)
    context = _build_summary_context(
        request, period, start_date, end_date, period_label, today
    )
    return render(request, "core/summary.html", context)


@login_required
def summary_pdf(request):
    if not _is_admin(request.user):
        return redirect("sales:order_list")

    period, start_date, end_date, period_label, today = _resolve_date_range(request)

    context = _build_summary_context(
        request, period, start_date, end_date, period_label, today
    )
    context["generated_at"] = timezone.localtime(timezone.now())

    html = render_to_string("core/summary_pdf.html", context)
    response = HttpResponse(content_type="application/pdf")
    filename = f"reporte_financiero_{period}_{today.isoformat()}.pdf"
    response["Content-Disposition"] = f'inline; filename="{filename}"'
    pisa.CreatePDF(html, dest=response)
    return response


@login_required
def seller_portal(request):
    if _is_admin(request.user):
        return redirect("core:summary")

    query_string = request.META.get("QUERY_STRING", "")
    target_url = redirect("sales:order_list").url
    if query_string:
        return redirect(f"{target_url}?{query_string}")
    return redirect("sales:order_list")