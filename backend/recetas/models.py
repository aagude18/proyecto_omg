from decimal import Decimal
from django.db import models


class RecetaBase(models.Model):
    numero = models.CharField(max_length=10, unique=True)
    nombre = models.CharField(max_length=120)
    fecha = models.DateField(null=True, blank=True)

    margen_seguridad_pct = models.DecimalField(
        max_digits=5, decimal_places=2, default=Decimal("3.00")
    )
    porciones = models.PositiveIntegerField(default=1)

    activo = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.numero} - {self.nombre}"

    @property
    def peso_total(self):
        return self.items.aggregate(total=models.Sum("cantidad"))["total"] or Decimal("0")

    @property
    def costo_total(self):
        total = Decimal("0")
        for item in self.items.select_related("ingrediente").all():
            total += item.costo_total
        return total

    @property
    def costo_unitario_gramo(self):
        if self.peso_total > 0:
            return self.costo_total / self.peso_total
        return Decimal("0")

    @property
    def costo_con_margen(self):
        return self.costo_total * (Decimal("1") + (self.margen_seguridad_pct / Decimal("100")))

    @property
    def costo_por_porcion(self):
        if self.porciones > 0:
            return self.costo_con_margen / Decimal(str(self.porciones))
        return Decimal("0")


class RecetaIngrediente(models.Model):
    receta = models.ForeignKey(RecetaBase, on_delete=models.CASCADE, related_name="items")
    ingrediente = models.ForeignKey("inventario.Ingrediente", on_delete=models.PROTECT)
    cantidad = models.DecimalField(max_digits=10, decimal_places=2)

    class Meta:
        unique_together = ("receta", "ingrediente")

    @property
    def costo_gramo(self):
        return self.ingrediente.costo_unitario_base()

    @property
    def costo_total(self):
        return self.cantidad * self.costo_gramo
