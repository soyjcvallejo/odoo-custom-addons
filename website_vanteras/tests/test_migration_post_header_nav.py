# Part of website_vanteras. See LICENSE file for full copyright and licensing details.
"""Pruebas sintéticas de idempotencia de la migración 20.0.1.2.0.

No leen ni escriben vistas reales: usan un cursor falso con filas fabricadas
para comprobar el procesamiento por idioma, la omisión registrada de casos
ambiguos/no textuales/ya migrados y la idempotencia de una segunda ejecución.
"""

import importlib.util
import json
from pathlib import Path

from odoo.tests import TransactionCase, tagged

_MIGRATION_PATH = (
    Path(__file__).resolve().parents[1]
    / "migrations"
    / "20.0.1.2.0"
    / "post-header-nav.py"
)


def _load_migration():
    spec = importlib.util.spec_from_file_location(
        "website_vanteras_post_header_nav", _MIGRATION_PATH
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


migration = _load_migration()


class _FakeCursor:
    """Cursor mínimo en memoria para ejecutar migrate() sin tocar la base."""

    def __init__(self, rows):
        # rows: lista mutable [id, key, arch_db]
        self.rows = rows
        self.executed = []
        self.updates = []
        self._selected = []

    def execute(self, sql, params=None):
        self.executed.append((sql, params))
        normalized = sql.strip().upper()
        if normalized.startswith("SELECT"):
            self._selected = list(self.rows)
        elif normalized.startswith("UPDATE"):
            self.updates.append((sql, params))
            arch = json.loads(params[0])
            view_id = params[1]
            for row in self.rows:
                if row[0] == view_id:
                    row[2] = arch

    def fetchall(self):
        return [tuple(row) for row in self._selected]


@tagged("post_install", "-at_install")
class TestPostHeaderNavMigration(TransactionCase):

    def setUp(self):
        super().setUp()
        self.old = migration.OLD
        self.new = migration.NEW
        self.key = "website_vanteras.vanteras_page"

    def _valid_arch(self, marker):
        return (
            "<div class=\"vnt-head\">\n"
            + self.old
            + "\n<p>" + marker + "</p>\n</div>"
        )

    def test_each_language_processed_independently(self):
        plain = self._valid_arch("edición propia")
        ambiguous = self.old + self.old
        already = self.new + "<p>ya migrada</p>"
        other_lang = self._valid_arch("portugués propio")
        original = {
            "es_419": plain,
            "en_US": ambiguous,
            "fr_FR": already,
            "de_DE": 42,
            "pt_BR": other_lang,
        }
        cr = _FakeCursor([[10, self.key, dict(original)]])
        with self.assertLogs(migration._logger, level="WARNING") as logs:
            migration.migrate(cr, "20.0.1.1.1")

        arch = cr.rows[0][2]
        # Idioma válido migrado conservando el resto del contenido.
        self.assertIn(self.new, arch["es_419"])
        self.assertTrue(arch["es_419"].endswith("\n<p>edición propia</p>\n</div>"))
        self.assertEqual(arch["es_419"].replace(self.new, self.old), plain)
        # Idioma válido no bloqueado por los idiomas omitidos.
        self.assertIn(self.new, arch["pt_BR"])
        self.assertEqual(arch["pt_BR"].replace(self.new, self.old), other_lang)
        # Ambiguo, ya migrado y no textual se conservan intactos.
        self.assertEqual(arch["en_US"], ambiguous)
        self.assertEqual(arch["fr_FR"], already)
        self.assertEqual(arch["de_DE"], 42)
        # Solo se actualiza una vez y se registran los idiomas omitidos.
        self.assertEqual(len(cr.updates), 1)
        text = "\n".join(logs.output)
        self.assertIn("en_US", text)
        self.assertIn("2 apariciones", text)
        self.assertIn("fr_FR", text)
        self.assertIn("ya presente", text)
        self.assertIn("de_DE", text)
        self.assertIn("no textual", text)

    def test_non_dict_arch_db_skipped_and_logged(self):
        cr = _FakeCursor([[11, self.key, "<div>contenido no diccionario</div>"]])
        with self.assertLogs(migration._logger, level="WARNING") as logs:
            migration.migrate(cr, "20.0.1.1.1")
        self.assertFalse(cr.updates)
        self.assertEqual(cr.rows[0][2], "<div>contenido no diccionario</div>")
        self.assertIn("no es un diccionario", "\n".join(logs.output))

    def test_second_run_is_idempotent(self):
        cr = _FakeCursor([[12, self.key, {"es_419": self._valid_arch("uno"),
                                          "en_US": self._valid_arch("two")}]])
        migration.migrate(cr, "20.0.1.1.1")
        self.assertEqual(len(cr.updates), 1)
        first_result = json.loads(json.dumps(cr.rows[0][2]))
        self.assertIn(self.new, first_result["es_419"])
        self.assertIn(self.new, first_result["en_US"])

        with self.assertLogs(migration._logger, level="WARNING") as logs:
            migration.migrate(cr, "20.0.1.1.1")
        self.assertEqual(len(cr.updates), 1, "La segunda ejecución no debe actualizar.")
        self.assertEqual(cr.rows[0][2], first_result)
        self.assertIn("ya presente", "\n".join(logs.output))

    def test_new_install_without_version_does_nothing(self):
        cr = _FakeCursor([[13, self.key, {"es_419": self._valid_arch("nuevo")}]])
        before = json.loads(json.dumps(cr.rows[0][2]))
        migration.migrate(cr, None)
        self.assertFalse(cr.executed)
        self.assertEqual(cr.rows[0][2], before)
