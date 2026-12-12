from decimal import Decimal, InvalidOperation
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError
from django.shortcuts import get_object_or_404, redirect, render

from users.views import is_admin_user
from .models import Category, Product


def _parse_money(raw_value: str, default: Decimal = Decimal("0.00")) -> Decimal:
    cleaned = (raw_value or "").strip().replace("$", "").replace(",", ".")
    if not cleaned:
        return default
    try:
        val = Decimal(cleaned)
        return val if val >= 0 else default
    except InvalidOperation:
        return default


@login_required
def catalog_dashboard(request):
    if not is_admin_user(request.user):
        return redirect("core:seller_portal")

    if request.method == "POST":
        action = (request.POST.get("action") or "").strip()

        if action == "create_category":
            cat_name = (request.POST.get("category_name") or "").strip()
            if not cat_name:
                messages.error(request, "Escribe un nombre para la categoría.")
                return redirect("catalog:dashboard")
            try:
                Category.objects.create(name=cat_name, is_active=True)
                messages.success(request, f"Categoría '{cat_name}' creada.")
            except IntegrityError:
                messages.error(request, f"La categoría '{cat_name}' ya existe.")
            return redirect("catalog:dashboard")

        if action == "save_product":
            product_id = (request.POST.get("product_id") or "").strip()
            category_id = (request.POST.get("category") or "").strip()
            name = (request.POST.get("name") or "").strip()
            size_label = (request.POST.get("size_label") or "").strip()
            color = (request.POST.get("color") or "").strip()
            public_price = _parse_money(request.POST.get("public_price", ""))
            reseller_price = _parse_money(request.POST.get("reseller_price", ""))
            estimated_cost = _parse_money(request.POST.get("estimated_cost", ""))
            is_active = request.POST.get("is_active") == "on"

            if not name:
                messages.error(request, "El nombre del producto o combo es obligatorio.")
                return redirect("catalog:dashboard")

            category = get_object_or_404(Category, pk=category_id)

            if product_id.isdigit():
                product = get_object_or_404(Product, pk=int(product_id))
                product.category = category
                product.name = name
                product.size_label = size_label
                product.color = color
                product.public_price = public_price
                product.reseller_price = reseller_price
                product.estimated_cost = estimated_cost
                product.is_active = is_active
                product.save()
                messages.success(request, f"'{product}' actualizado.")
            else:
                product = Product.objects.create(
                    category=category,
                    name=name,
                    size_label=size_label,
                    color=color,
                    public_price=public_price,
                    reseller_price=reseller_price,
                    estimated_cost=estimated_cost,
                    is_active=is_active,
                )
                messages.success(request, f"'{product}' agregado al catálogo.")
            return redirect("catalog:dashboard")

        if action == "toggle_product":
            product = get_object_or_404(Product, pk=request.POST.get("product_id"))
            product.is_active = not product.is_active
            product.save(update_fields=["is_active", "updated_at"])
            estado = "activado" if product.is_active else "desactivado"
            messages.success(request, f"'{product}' {estado}.")
            return redirect("catalog:dashboard")

    categories = list(Category.objects.order_by("name"))
    selected_category_id = (request.GET.get("category") or "").strip()
    search_q = (request.GET.get("q") or "").strip()

    products_qs = Product.objects.select_related("category").order_by(
        "-is_active", "category__name", "name", "size_label"
    )
    if selected_category_id.isdigit():
        products_qs = products_qs.filter(category_id=int(selected_category_id))
    else:
        selected_category_id = ""

    if search_q:
        products_qs = products_qs.filter(name__icontains=search_q) | Product.objects.select_related(
            "category"
        ).filter(color__icontains=search_q)

    edit_id = (request.GET.get("edit") or "").strip()
    editing_product = (
        Product.objects.filter(pk=int(edit_id)).first() if edit_id.isdigit() else None
    )

    products_list = list(products_qs)
    active_count = sum(1 for p in products_list if p.is_active)

    return render(
        request,
        "catalog/dashboard.html",
        {
            "categories": categories,
            "products": products_list,
            "editing_product": editing_product,
            "selected_category_id": selected_category_id,
            "search_q": search_q,
            "active_count": active_count,
        },
    )