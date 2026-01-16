from django.contrib import admin
from .models import Ingrediente
from decimal import Decimal, ROUND_HALF_UP


@admin.register(Ingrediente)
class IngredienteAdmin(admin.ModelAdmin):
    list_display = (
        'nombre',
        'unidad_compra',
        'cantidad_compra',
        'costo_compra',
        'cantidad_base',
        'costo_unitario_base_formateado',
        'activo',
    )
    search_fields = ('nombre',)
    list_filter = ('activo', 'unidad_compra')

    def costo_unitario_base_formateado(self, obj):
        valor = obj.costo_unitario_base()
        return valor.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    costo_unitario_base_formateado.short_description = "Costo unitario base"
