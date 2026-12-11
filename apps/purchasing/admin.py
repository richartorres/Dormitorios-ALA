from django.contrib import admin
from .models import Purchase, Supplier, SupplierPayment
from .services import register_purchase


@admin.register(Supplier)
class SupplierAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "contact_name",
        "phone",
        "total_purchased",
        "total_paid",
        "pending_balance",
        "is_active",
    )
    list_filter = ("is_active",)
    search_fields = ("name", "contact_name", "phone")


@admin.register(Purchase)
class PurchaseAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "supplier",
        "supply",
        "packs_quantity",
        "units_per_pack",
        "pack_price",
        "total_amount",
        "created_at",
    )
    list_filter = ("supplier", "supply", "created_at")

    def save_model(self, request, obj, form, change):
        if not change and obj.pk is None:
            saved = register_purchase(
                supplier=obj.supplier,
                supply=obj.supply,
                packs_quantity=obj.packs_quantity,
                units_per_pack=obj.units_per_pack,
                pack_price=obj.pack_price,
                notes=obj.notes,
            )
            obj.pk = saved.pk
        else:
            super().save_model(request, obj, form, change)


@admin.register(SupplierPayment)
class SupplierPaymentAdmin(admin.ModelAdmin):
    list_display = ("supplier", "amount", "payment_method", "notes", "paid_at")
    list_filter = ("supplier", "paid_at")