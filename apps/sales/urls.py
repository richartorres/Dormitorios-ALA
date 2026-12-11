from django.urls import path
from . import views

app_name = "sales"

urlpatterns = [
    path("", views.order_list, name="order_list"),
    path("nuevo/", views.order_create, name="order_create"),
    path("<int:pk>/estado/", views.order_update_status, name="order_update_status"),
    path("<int:pk>/factura.pdf", views.order_invoice_pdf, name="order_invoice_pdf"),
]