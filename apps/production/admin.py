from django.contrib import admin
from .models import ProductSupplyRequirement, ProductionOrder
from .services import complete_production_order


@admin.register(ProductSupplyRequirement)
class ProductSupplyRequirementAdmin(admin.ModelAdmin):
    list_display = ("product", "supply", "quantity_per_unit")
    list_filter = ("product", "supply")


@admin.register(ProductionOrder)
class ProductionOrderAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "product",
        "quantity",
        "worker",
        "labor_cost_per_unit",
        "total_labor_cost",
        "status",
        "stock_deducted",
        "created_at",
    )
    list_filter = ("status", "stock_deducted", "worker")

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        if obj.status == ProductionOrder.Status.TERMINADA and not obj.stock_deducted:
            complete_production_order(obj)