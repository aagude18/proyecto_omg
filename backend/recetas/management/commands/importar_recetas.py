from decimal import Decimal
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils.dateparse import parse_date

from recetas.models import RecetaBase, RecetaItem
from inventario.models import Ingrediente

import yaml


def _get_subreceta_fk_field_name() -> str:
    """
    Detecta el nombre del FK de RecetaItem hacia RecetaBase que NO sea 'receta'.
    Ej: 'subreceta' o 'receta_base' u otro.
    """
    candidatos = []
    for f in RecetaItem._meta.get_fields():
        # buscamos solo campos FK reales (no reverse relations)
        if getattr(f, "many_to_one", False) and getattr(f, "related_model", None) == RecetaBase:
            candidatos.append(f.name)

    if "receta" not in candidatos:
        raise CommandError(
            "No se encontró el FK 'receta' en RecetaItem. Revisa el modelo RecetaItem."
        )

    otros = [c for c in candidatos if c != "receta"]
    if len(otros) != 1:
        raise CommandError(
            "RecetaItem debe tener exactamente 2 ForeignKey hacia RecetaBase: "
            "uno llamado 'receta' (padre) y otro para la subreceta. "
            f"Detectados: {candidatos}. Si tienes más de uno, define la lógica explícita."
        )

    return otros[0]


class Command(BaseCommand):
    help = "Importa recetas base desde un archivo YAML"

    def add_arguments(self, parser):
        parser.add_argument(
            "ruta",
            type=str,
            help="Ruta al archivo .yml (ej: data/receta_base.yml)"
        )

    @transaction.atomic
    def handle(self, *args, **options):
        ruta = options["ruta"]

        try:
            with open(ruta, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f)
        except FileNotFoundError:
            raise CommandError(f"Archivo no encontrado: {ruta}")
        except Exception as e:
            raise CommandError(f"Error leyendo YAML: {e}")

        if not isinstance(data, list):
            raise CommandError("El YAML debe ser una LISTA ([- ...]).")

        sub_fk = _get_subreceta_fk_field_name()

        creadas = 0
        actualizadas = 0

        for r in data:
            numero = str(r.get("numero", "")).strip()
            nombre = str(r.get("nombre", "")).strip()

            if not numero or not nombre:
                raise CommandError("Cada receta debe incluir 'numero' y 'nombre'.")

            fecha_str = r.get("fecha")
            fecha = parse_date(str(fecha_str)) if fecha_str else None
            if fecha_str and not fecha:
                raise CommandError(f"Fecha inválida en receta {numero}: {fecha_str} (usa YYYY-MM-DD)")

            try:
                margen = Decimal(str(r.get("margen_seguridad_pct", "3.00")))
            except Exception:
                raise CommandError(f"margen_seguridad_pct inválido en receta {numero}")

            try:
                porciones = int(r.get("porciones", 1))
            except Exception:
                raise CommandError(f"porciones inválidas en receta {numero}")

            receta, created = RecetaBase.objects.update_or_create(
                numero=numero,
                defaults={
                    "nombre": nombre,
                    "fecha": fecha,
                    "margen_seguridad_pct": margen,
                    "porciones": porciones,
                    "activo": True,
                },
            )

            # Fuente de verdad: reemplazamos items
            RecetaItem.objects.filter(receta=receta).delete()

            items = r.get("ingredientes", [])
            if not isinstance(items, list):
                raise CommandError(f"'ingredientes' debe ser lista en receta {numero}")

            for it in items:
                if not isinstance(it, dict):
                    raise CommandError(f"Cada item debe ser un objeto (dict) en receta {numero}")

                ing_nombre = str(it.get("ingrediente", "")).strip()
                # Permitimos varias llaves por compatibilidad
                sub_num = str(it.get("receta_base", "")).strip() or str(it.get("subreceta", "")).strip()

                if bool(ing_nombre) == bool(sub_num):
                    raise CommandError(
                        f"En receta {numero}, cada item debe tener EXACTAMENTE uno: "
                        f"'ingrediente' o 'receta_base'. Item: {it}"
                    )

                try:
                    cantidad = Decimal(str(it.get("cantidad", "0")))
                except Exception:
                    raise CommandError(f"Cantidad inválida en receta {numero}. Item: {it}")

                if cantidad <= 0:
                    raise CommandError(f"Cantidad inválida ({cantidad}) en receta {numero}. Item: {it}")

                if ing_nombre:
                    # Item por ingrediente
                    try:
                        ing = Ingrediente.objects.get(nombre__iexact=ing_nombre)
                    except Ingrediente.DoesNotExist:
                        raise CommandError(
                            f"No existe el ingrediente '{ing_nombre}' (receta {numero})."
                        )

                    RecetaItem.objects.create(
                        receta=receta,
                        ingrediente=ing,
                        cantidad=cantidad,
                    )

                else:
                    # Item por subreceta (RecetaBase)
                    try:
                        sub = RecetaBase.objects.get(numero=sub_num)
                    except RecetaBase.DoesNotExist:
                        raise CommandError(
                            f"No existe la receta base '{sub_num}' (receta {numero})."
                        )

                    kwargs = {
                        "receta": receta,
                        sub_fk: sub,
                        "cantidad": cantidad,
                    }
                    RecetaItem.objects.create(**kwargs)

            if created:
                self.stdout.write(self.style.SUCCESS(f"[CREAR] {numero} - {nombre}"))
                creadas += 1
            else:
                self.stdout.write(self.style.WARNING(f"[ACTUALIZAR] {numero} - {nombre}"))
                actualizadas += 1

        self.stdout.write(self.style.SUCCESS(
            f"Importación completada. Creadas: {creadas}, Actualizadas: {actualizadas}"
        ))
