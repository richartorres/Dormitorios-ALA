from decimal import Decimal, InvalidOperation
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from inventory.models import Supply
from users.models import User
from .models import Purchase, Supplier
from .services import register_purchase, register_supplier_payment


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
def purchasing_dashboard(request):
    suppliers = Supplier.objects.prefetch_related("purchases", "payments").filter(
        is_active=True
    )
    supplies = Supply.objects.filter(is_active=True)
    recent_purchases = Purchase.objects.select_related("supplier", "supply")[:15]

    total_debt = sum((s.pending_balance for s in suppliers), Decimal("0.00"))

    if request.method == "POST":
        if not _is_admin(request.user):
            messages.error(request, "Solo el administrador puede gestionar compras, proveedores o insumos.")
            return redirect("purchasing:dashboard")

        action = (request.POST.get("action") or "").strip()

        if action == "create_supplier":
            name = (request.POST.get("name") or "").strip()
            phone = (request.POST.get("phone") or "").strip()
            if not name:
                messages.error(request, "El nombre del proveedor es obligatorio.")
                return redirect("purchasing:dashboard")

            supplier, created = Supplier.objects.get_or_create(
                name__iexact=name,
                defaults={
                    "name": name,
                    "phone": phone,
                    "is_active": True,
                },
            )
            if not created:
                supplier.name = name
                if phone:
                    supplier.phone = phone
                supplier.is_active = True
                supplier.save(update_fields=["name", "phone", "is_active"])
                messages.success(request, f"Proveedor '{supplier.name}' actualizado y activo.")
            else:
                messages.success(request, f"Proveedor '{supplier.name}' creado correctamente.")
            return redirect("purchasing:dashboard")

        if action == "create_supply":
            name = (request.POST.get("name") or "").strip()
            unit_name = (request.POST.get("unit_name") or "unidad").strip() or "unidad"
            pack_size = _parse_decimal(request.POST.get("pack_size", "1"), Decimal("1"))
            min_stock = _parse_decimal(request.POST.get("min_stock", "0"), Decimal("0"))

            if pack_size <= Decimal("0"):
                pack_size = Decimal("1")
            if min_stock < Decimal("0"):
                min_stock = Decimal("0")

            if not name:
                messages.error(request, "El nombre del insumo es obligatorio.")
                return redirect("purchasing:dashboard")

            supply, created = Supply.objects.get_or_create(
                name__iexact=name,
                defaults={
                    "name": name,
                    "unit_name": unit_name,
                    "pack_size": pack_size,
                    "min_stock": min_stock,
                    "is_active": True,
                },
            )
            if not created:
                supply.name = name
                supply.unit_name = unit_name
                supply.pack_size = pack_size
                supply.min_stock = min_stock
                supply.is_active = True
                supply.save(update_fields=["name", "unit_name", "pack_size", "min_stock", "is_active"])
                messages.success(request, f"Insumo '{supply.name}' actualizado.")
            else:
                messages.success(request, f"Insumo '{supply.name}' creado correctamente.")
            return redirect("purchasing:dashboard")

        if action == "create_purchase":
            supplier = get_object_or_404(Supplier, pk=request.POST.get("supplier"))
            supply = get_object_or_404(Supply, pk=request.POST.get("supply"))
            packs_qty = _parse_decimal(request.POST.get("packs_quantity", "1"), Decimal("1"))
            units_per_pack = _parse_decimal(request.POST.get("units_per_pack", "1"), Decimal("1"))
            pack_price = _parse_decimal(request.POST.get("pack_price", "0"), Decimal("0"))
            notes = request.POST.get("notes", "")

            register_purchase(
                supplier=supplier,
                supply=supply,
                packs_quantity=packs_qty,
                units_per_pack=units_per_pack,
                pack_price=pack_price,
                notes=notes,
            )
            messages.success(request, "Compra registrada e inventario actualizado.")
            return redirect("purchasing:dashboard")

        if action == "create_payment":
            supplier = get_object_or_404(Supplier, pk=request.POST.get("supplier"))
            amount = _parse_decimal(request.POST.get("amount", "0"), Decimal("0"))
            method = request.POST.get("payment_method", "Transferencia / Efectivo")
            notes = request.POST.get("notes", "")

            register_supplier_payment(
                supplier=supplier,
                amount=amount,
                payment_method=method,
                notes=notes,
            )
            messages.success(request, f"Abono de ${amount:,.0f} registrado a {supplier.name}.")
            return redirect("purchasing:dashboard")

    return render(
        request,
        "purchasing/dashboard.html",
        {
            "suppliers": suppliers,
            "supplies": supplies,
            "recent_purchases": recent_purchases,
            "total_debt": total_debt,
            "is_admin": _is_admin(request.user),
        },
    )