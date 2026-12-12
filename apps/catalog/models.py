from decimal import Decimal
from django.db import models


class Category(models.Model):
    name = models.CharField(max_length=100, unique=True, verbose_name="Categoría")
    is_active = models.BooleanField(default=True, verbose_name="Activa")

    class Meta:
        verbose_name = "Categoría"
        verbose_name_plural = "Categorías"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Product(models.Model):
    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name="products",
        verbose_name="Categoría",
    )
    name = models.CharField(max_length=150, verbose_name="Nombre del producto")
    size_label = models.CharField(
        max_length=50,
        blank=True,
        verbose_name="Medida (ej. 1.90 x 1.90)",
    )
    color = models.CharField(
        max_length=60,
        blank=True,
        verbose_name="Color / Acabado (ej. Palo rosa)",
    )
    public_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        verbose_name="Precio venta al público",
    )
    reseller_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        verbose_name="Precio fábrica / revendedor",
    )
    labor_cost = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        verbose_name="Mano de obra por unidad",
    )
    estimated_cost = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        verbose_name="Costo estimado (insumos + mano de obra)",
    )
    is_active = models.BooleanField(default=True, verbose_name="Activo")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Producto"
        verbose_name_plural = "Productos"
        ordering = ["category__name", "name"]

    @property
    def recipe_supplies_cost(self) -> Decimal:
        total = Decimal("0.00")
        for item in self.recipe_items.select_related("supply").all():
            unit_cost = Decimal(str(item.supply.unit_cost or Decimal("0.00")))
            qty = Decimal(str(item.quantity_per_unit or Decimal("0.00")))
            total += unit_cost * qty
        return total.quantize(Decimal("0.01"))

    @property
    def calculated_total_cost(self) -> Decimal:
        labor = Decimal(str(self.labor_cost or Decimal("0.00")))
        return (self.recipe_supplies_cost + labor).quantize(Decimal("0.01"))

    def recalculate_estimated_cost(self, save: bool = False) -> Decimal:
        if not self.pk:
            return self.estimated_cost
        total = self.calculated_total_cost
        if total > Decimal("0.00"):
            self.estimated_cost = total
            if save:
                type(self).objects.filter(pk=self.pk).update(
                    estimated_cost=total,
                    updated_at=self.updated_at,
                )
        return self.estimated_cost

    def __str__(self):
        details = " - ".join(filter(None, [self.size_label, self.color]))
        return f"{self.name} ({details})" if details else self.name


class ProductSupply(models.Model):
    """Define cuánto de cada insumo consume 1 unidad del producto (receta / BOM)."""

    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name="recipe_items",
        verbose_name="Producto",
    )
    supply = models.ForeignKey(
        "inventory.Supply",
        on_delete=models.PROTECT,
        related_name="product_recipes",
        verbose_name="Insumo",
    )
    quantity_per_unit = models.DecimalField(
        max_digits=12,
        decimal_places=4,
        verbose_name="Cantidad por unidad (en unidad base del insumo)",
    )

    class Meta:
        verbose_name = "Insumo de receta"
        verbose_name_plural = "Insumos de receta"
        constraints = [
            models.UniqueConstraint(
                fields=["product", "supply"],
                name="unique_supply_per_product_recipe",
            )
        ]

    @property
    def line_cost(self) -> Decimal:
        unit_cost = Decimal(str(self.supply.unit_cost or Decimal("0.00")))
        qty = Decimal(str(self.quantity_per_unit or Decimal("0.00")))
        return (unit_cost * qty).quantize(Decimal("0.01"))

    def __str__(self):
        return (
            f"{self.product.name} -> {self.quantity_per_unit} "
            f"{self.supply.unit_name} de {self.supply.name}"
        )