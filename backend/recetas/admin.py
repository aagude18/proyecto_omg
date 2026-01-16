from decimal import Decimal, ROUND_HALF_UP
from django.contrib import admin
from .models import RecetaBase, RecetaIngrediente


class RecetaIngredienteInline(admin.TabularInline):
    model = RecetaIngrediente
    extra = 1
    autocomplete_fields = ["ingrediente"]


@admin.register(RecetaBase)
class RecetaBaseAdmin(admin.ModelAdmin):
    list_display = (
        "numero",
        "nombre",
        "fecha",
        "porciones",
        "peso_total_formateado",
        "costo_total_formateado",
        "costo_por_porcion_formateado",
        "activo",
    )
    search_fields = ("numero", "nombre")
    list_filter = ("activo", "fecha")
    inlines = [RecetaIngredienteInline]

    def _q2(self, value):
        return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    def peso_total_formateado(self, obj):
        return self._q2(obj.peso_total)
    peso_total_formateado.short_description = "Peso total"

    def costo_total_formateado(self, obj):
        return self._q2(obj.costo_total)
    costo_total_formateado.short_description = "Costo total"

    def costo_por_porcion_formateado(self, obj):
        return self._q2(obj.costo_por_porcion)
    costo_por_porcion_formateado.short_description = "Costo/porción"
