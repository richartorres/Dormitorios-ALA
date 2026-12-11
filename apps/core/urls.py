from django.urls import path
from . import views

app_name = "core"

urlpatterns = [
    path("", views.post_login_redirect, name="post_login_redirect"),
    path("resumen/", views.business_summary, name="summary"),
    path("mis-ventas/", views.seller_portal, name="seller_portal"),
    path("resumen/pdf/", views.summary_pdf, name="summary_pdf"),
]