from django.urls import include, path

urlpatterns = [
    path("", include("users.urls")),
    path("", include("core.urls")),
    path("pedidos/", include("sales.urls")),
    path("compras/", include("purchasing.urls")),
    path("catalogo/", include("catalog.urls", namespace="catalog")),
    path("inventario/", include("inventory.urls", namespace="inventory")),
]