from django.db import models
from decimal import Decimal


class Ingrediente(models.Model):
    UNIDAD_CHOICES = [
        ('g', 'Gramos'),
        ('kg', 'Kilogramos'),
        ('ml', 'Mililitros'),
        ('l', 'Litros'),
        ('u', 'Unidad'),
    ]

    nombre = models.CharField(max_length=100, unique=True)
    unidad_compra = models.CharField(max_length=2, choices=UNIDAD_CHOICES)
    cantidad_compra = models.DecimalField(max_digits=10, decimal_places=2)
    costo_compra = models.DecimalField(max_digits=10, decimal_places=2)
    cantidad_base = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        help_text="Cantidad en gramos o ml"
    )
    activo = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def costo_unitario_base(self) -> Decimal:
        if self.cantidad_base and self.cantidad_base > 0:
            return self.costo_compra / self.cantidad_base
        return Decimal("0")

    def __str__(self):
        return self.nombre
