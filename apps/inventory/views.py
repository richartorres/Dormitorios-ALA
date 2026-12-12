from decimal import Decimal, InvalidOperation
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import F
from django.shortcuts import get_object_or_404, redirect, render

from catalog.models import Product, ProductSupply
from users.models import User
from .models import StockMovement, Supply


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


@login_required
def inventory_dashboard(request):
    is_admin = _is_admin(request.user)
    supplies = list(Supply.objects.filter(is_active=True).order_by("name"))
    low_stock_supplies = [s for s in supplies if s.is_low_stock]
    recent_movements = list(
        StockMovement.objects.select_related("supply", "order")[:30]
    )
    products = list(
        Product.objects.filter(is_active=True)
        .select_related("category")
        .prefetch_related("recipe_items__supply")
    )

    if request.method == "POST":
        if not is_admin:
            messages.error(
                request,
                "Solo el administrador puede realizar ajustes de inventario o modificar recetas y costos.",
            )
            return redirect("inventory:dashboard")

        action = (request.POST.get("action") or "").strip()

        if action == "adjust_stock":
            supply = get_object_or_404(Supply, pk=request.POST.get("supply_id"))
            delta = _parse_decimal(request.POST.get("delta", "0"), Decimal("0.00"))
            notes = (request.POST.get("notes") or "").strip()

            if delta == Decimal("0.00"):
                messages.error(
                    request,
                    "Ingresa una cantidad distinta de cero para el ajuste (usa signo negativo para restar).",
                )
                return redirect("inventory:dashboard")

            with transaction.atomic():
                Supply.objects.filter(pk=supply.pk).update(
                    stock_quantity=F("stock_quantity") + delta
                )
                StockMovement.objects.create(
                    supply=supply,
                    movement_type=StockMovement.MovementType.AJUSTE,
                    quantity=delta,
                    notes=notes or "Ajuste manual de inventario",
                )

            messages.success(
                request,
                f"Ajuste de {delta} {supply.unit_name} aplicado a '{supply.name}'.",
            )
            return redirect("inventory:dashboard")

        if action == "save_recipe_item":
            product = get_object_or_404(Product, pk=request.POST.get("product_id"))
            supply = get_object_or_404(Supply, pk=request.POST.get("supply_id"))
            qty_per_unit = _parse_decimal(
                request.POST.get("quantity_per_unit", "0"), Decimal("0.0000")
            )

            if qty_per_unit <= Decimal("0.0000"):
                messages.error(
                    request,
                    "La cantidad por unidad en la receta debe ser mayor a cero.",
                )
                return redirect("inventory:dashboard")

            with transaction.atomic():
                ProductSupply.objects.update_or_create(
                    product=product,
                    supply=supply,
                    defaults={"quantity_per_unit": qty_per_unit},
                )
                product.recalculate_estimated_cost(save=True)

            messages.success(
                request,
                f"Receta actualizada: {qty_per_unit} {supply.unit_name} de '{supply.name}' para {product.name}.",
            )
            return redirect("inventory:dashboard")

        if action == "remove_recipe_item":
            recipe_item = get_object_or_404(
                ProductSupply.objects.select_related("product"),
                pk=request.POST.get("recipe_item_id"),
            )
            product = recipe_item.product

            with transaction.atomic():
                recipe_item.delete()
                product.recalculate_estimated_cost(save=True)

            messages.success(
                request,
                f"Insumo eliminado de la receta de {product.name}.",
            )
            return redirect("inventory:dashboard")

        if action == "update_labor_cost":
            product = get_object_or_404(Product, pk=request.POST.get("product_id"))
            labor_cost = _parse_decimal(
                request.POST.get("labor_cost", "0"), Decimal("0.00")
            )
            if labor_cost < Decimal("0.00"):
                labor_cost = Decimal("0.00")

            with transaction.atomic():
                product.labor_cost = labor_cost
                product.save(update_fields=["labor_cost", "updated_at"])
                product.recalculate_estimated_cost(save=True)

            messages.success(
                request,
                f"Mano de obra de {product.name} actualizada a ${labor_cost:,.0f}.",
            )
            return redirect("inventory:dashboard")

    return render(
        request,
        "inventory/dashboard.html",
        {
            "supplies": supplies,
            "low_stock_supplies": low_stock_supplies,
            "low_stock_count": len(low_stock_supplies),
            "recent_movements": recent_movements,
            "products": products,
            "is_admin": is_admin,
        },
    )