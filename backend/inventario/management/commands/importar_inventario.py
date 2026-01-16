from __future__ import annotations

from decimal import Decimal, InvalidOperation
from pathlib import Path

import yaml
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from inventario.models import Ingrediente


REQUIRED_FIELDS = {"nombre", "unidad_compra", "cantidad_compra", "costo_compra", "cantidad_base"}


def to_decimal(value, field_name: str) -> Decimal:
    try:
        return Decimal(str(value))
    except (InvalidOperation, TypeError):
        raise CommandError(f"Campo '{field_name}' inválido. Valor recibido: {value!r}")


class Command(BaseCommand):
    help = "Importa ingredientes desde un archivo YAML. Crea o actualiza por nombre."

    def add_arguments(self, parser):
        parser.add_argument("path", type=str, help="Ruta al archivo .yml/.yaml (ej: data/inventario.yml)")
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Valida y muestra acciones sin escribir en la base de datos.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        path = Path(options["path"]).expanduser().resolve()
        dry_run = bool(options["dry_run"])

        if not path.exists():
            raise CommandError(f"Archivo no encontrado: {path}")

        if path.suffix.lower() not in {".yml", ".yaml"}:
            raise CommandError("El archivo debe ser .yml o .yaml")

        with path.open("r", encoding="utf-8") as f:
            data = yaml.safe_load(f)

        if not isinstance(data, list):
            raise CommandError("El YAML debe ser una lista de ingredientes (ej: - nombre: ...).")

        created = 0
        updated = 0

        for i, item in enumerate(data, start=1):
            if not isinstance(item, dict):
                raise CommandError(f"Registro #{i} inválido: se esperaba un objeto, recibido: {type(item)}")

            missing = REQUIRED_FIELDS - set(item.keys())
            if missing:
                raise CommandError(f"Registro #{i}: faltan campos obligatorios: {sorted(missing)}")

            nombre = str(item["nombre"]).strip()
            if not nombre:
                raise CommandError(f"Registro #{i}: 'nombre' no puede estar vacío.")

            unidad_compra = str(item["unidad_compra"]).strip()
            cantidad_compra = to_decimal(item["cantidad_compra"], "cantidad_compra")
            costo_compra = to_decimal(item["costo_compra"], "costo_compra")
            cantidad_base = to_decimal(item["cantidad_base"], "cantidad_base")

            if cantidad_base <= 0:
                raise CommandError(f"Registro #{i} ({nombre}): 'cantidad_base' debe ser > 0.")
            if costo_compra < 0:
                raise CommandError(f"Registro #{i} ({nombre}): 'costo_compra' no puede ser negativo.")
            if cantidad_compra <= 0:
                raise CommandError(f"Registro #{i} ({nombre}): 'cantidad_compra' debe ser > 0.")

            # Upsert por nombre (único)
            obj, was_created = Ingrediente.objects.update_or_create(
                nombre=nombre,
                defaults={
                    "unidad_compra": unidad_compra,
                    "cantidad_compra": cantidad_compra,
                    "costo_compra": costo_compra,
                    "cantidad_base": cantidad_base,
                    "activo": True,
                },
            )

            action = "CREAR" if was_created else "ACTUALIZAR"
            self.stdout.write(f"[{action}] {obj.nombre}")

            if was_created:
                created += 1
            else:
                updated += 1

        if dry_run:
            # Revertimos todo lo hecho en la transacción
            raise CommandError("Dry-run: validación completada. No se realizaron cambios (transacción revertida).")

        self.stdout.write(self.style.SUCCESS(f"Importación completada. Creados: {created}, Actualizados: {updated}"))
