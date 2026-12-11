from django.contrib import admin
from .models import DeliveryRecord
from .services import update_delivery_record


@admin.register(DeliveryRecord)
class DeliveryRecordAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "order",
        "courier",
        "status",
        "collected_amount",
        "courier_settled",
        "updated_at",
    )
    list_filter = ("status", "courier_settled", "courier")

    def save_model(self, request, obj, form, change):
        update_delivery_record(
            delivery=obj,
            new_status=obj.status,
            collected_amount=obj.collected_amount,
            courier_settled=obj.courier_settled,
            notes=obj.notes,
        )