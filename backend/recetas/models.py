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
        # Nota: ya no es solo ingrediente; puede ser subreceta
        for item in self.items.select_related("ingrediente", "subreceta").all():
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


class RecetaItem(models.Model):
    receta = models.ForeignKey(RecetaBase, on_delete=models.CASCADE, related_name="items")

    # Exactamente UNO de estos dos:
    ingrediente = models.ForeignKey("inventario.Ingrediente", null=True, blank=True, on_delete=models.PROTECT)
    subreceta = models.ForeignKey("recetas.RecetaBase", null=True, blank=True, on_delete=models.PROTECT, related_name="usada_en")

    cantidad = models.DecimalField(max_digits=10, decimal_places=2)

    class Meta:
        constraints = [
            models.CheckConstraint(
                check=(
                    (models.Q(ingrediente__isnull=False) & models.Q(subreceta__isnull=True)) |
                    (models.Q(ingrediente__isnull=True) & models.Q(subreceta__isnull=False))
                ),
                name="recetaitem_exactamente_uno",
            ),
            # Evita repetir el mismo item dos veces en una receta (por ingrediente o por subreceta)
            models.UniqueConstraint(fields=["receta", "ingrediente"], name="uniq_receta_ingrediente"),
            models.UniqueConstraint(fields=["receta", "subreceta"], name="uniq_receta_subreceta"),
        ]

    def __str__(self):
        if self.ingrediente_id:
            return f"{self.receta} - {self.ingrediente}"
        return f"{self.receta} - {self.subreceta}"

    @property
    def costo_unitario(self):
        # Caso ingrediente: costo unitario base del inventario
        if self.ingrediente_id:
            return self.ingrediente.costo_unitario_base()

        # Caso subreceta: costo por gramo/ml de la subreceta
        if self.subreceta_id and self.subreceta.peso_total > 0:
            return self.subreceta.costo_total / self.subreceta.peso_total

        return Decimal("0")

    @property
    def costo_total(self):
        return self.cantidad * self.costo_unitario
