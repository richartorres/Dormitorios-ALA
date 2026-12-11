from django.contrib import admin
from .models import Category, Product


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "is_active")
    list_filter = ("is_active",)
    search_fields = ("name",)


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "category",
        "size_label",
        "color",
        "public_price",
        "reseller_price",
        "estimated_cost",
        "is_active",
    )
    list_filter = ("category", "is_active")
    search_fields = ("name", "size_label", "color")
    list_editable = ("public_price", "reseller_price", "estimated_cost", "is_active")