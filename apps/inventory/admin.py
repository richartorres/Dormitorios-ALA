from django.contrib import admin
from .models import StockMovement, Supply


@admin.register(Supply)
class SupplyAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "unit_name",
        "pack_size",
        "last_pack_price",
        "unit_cost",
        "stock_quantity",
        "min_stock",
        "is_active",
    )
    list_filter = ("is_active",)
    search_fields = ("name", "unit_name")


@admin.register(StockMovement)
class StockMovementAdmin(admin.ModelAdmin):
    list_display = ("supply", "movement_type", "quantity", "notes", "created_at")
    list_filter = ("movement_type", "created_at")
    search_fields = ("supply__name", "notes")