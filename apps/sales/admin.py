from django.contrib import admin
from .models import Order, OrderItem


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 1


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "customer_name",
        "neighborhood",
        "seller",
        "sale_type",
        "status",
        "delivery_fee",
        "created_at",
    )
    list_filter = ("status", "sale_type", "seller", "created_at")
    search_fields = ("customer_name", "customer_phone", "neighborhood", "address")
    list_editable = ("status",)
    inlines = [OrderItemInline]