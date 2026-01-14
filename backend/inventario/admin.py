from django.contrib import admin
from .models import Ingrediente


@admin.register(Ingrediente)
class IngredienteAdmin(admin.ModelAdmin):
    list_display = (
        'nombre',
        'unidad_compra',
        'cantidad_compra',
        'costo_compra',
        'cantidad_base',
        'costo_unitario_base',
        'activo',
    )
    search_fields = ('nombre',)
    list_filter = ('activo', 'unidad_compra')
