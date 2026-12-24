# Part of website_vanteras. See LICENSE file for full copyright and licensing details.
"""C5 · Formato de dirección: quitar punto/coma final al ensamblar campos.

Las plantillas del módulo están en ``noupdate="1"`` para conservar las
ediciones del cliente; por eso el cambio del XML no se aplica a bases ya
instaladas. Esta migración reemplaza, solo en las vistas de este módulo (y en
sus copias específicas de sitio, mismas claves), la expresión original de
``vnt_addr`` por la nueva, mediante sustitución literal exacta:

- No interpreta ni reescribe el resto del archivo: cualquier otra edición de
  la vista queda intacta (se verifica que al deshacer el reemplazo se obtiene
  el texto original byte a byte).
- Solo actúa si la expresión original aparece exactamente una vez y la nueva
  aún no está presente; si no, omite la vista y lo registra.
- No toca ``res.company`` ni ningún otro modelo.
- Reversible: sustituir la expresión nueva por la original (y restaurar el
  respaldo ``control-web/C5-direccion-respaldo.json``).
"""
import json
import logging

_logger = logging.getLogger(__name__)

OLD = (
    "', '.join([v for v in [vnt_company.street, vnt_company.street2, "
    "vnt_company.city, vnt_company.state_id.name, vnt_company.country_id.name] "
    "if v])"
)
NEW = (
    "', '.join([v for v in [x.strip().rstrip('.,') for x in "
    "[vnt_company.street, vnt_company.street2, vnt_company.city, "
    "vnt_company.state_id.name, vnt_company.country_id.name] if x] if v])"
)

KEYS = (
    "website_vanteras.vanteras_page",
    "website_vanteras.electrico_o_hibrido_page",
    "website_vanteras.como_importamos_page",
)


def migrate(cr, version):
    if not version:
        # Instalación nueva: el XML ya trae la expresión corregida.
        return
    cr.execute(
        "SELECT id, key, arch_db FROM ir_ui_view WHERE key IN %s ORDER BY id",
        (KEYS,),
    )
    rows = cr.fetchall()
    changed = 0
    for view_id, key, arch_db in rows:
        if not isinstance(arch_db, dict):
            continue
        new_arch = {}
        touched = False
        for lang, arch in arch_db.items():
            if not isinstance(arch, str):
                new_arch[lang] = arch
                continue
            occurrences = arch.count(OLD)
            if occurrences != 1 or NEW in arch:
                _logger.warning(
                    "website_vanteras: vista %s (%s, %s) omitida: "
                    "%s apariciones de la expresión original",
                    view_id, key, lang, occurrences,
                )
                new_arch = None
                break
            replaced = arch.replace(OLD, NEW)
            # Garantía de alcance: el único cambio es el reemplazo literal.
            if replaced.replace(NEW, OLD) != arch:
                _logger.warning(
                    "website_vanteras: vista %s (%s, %s) omitida: "
                    "el reemplazo no es reversible byte a byte",
                    view_id, key, lang,
                )
                new_arch = None
                break
            new_arch[lang] = replaced
            touched = True
        if not touched or new_arch is None:
            continue
        cr.execute(
            "UPDATE ir_ui_view SET arch_db = %s::jsonb, write_date = now() WHERE id = %s",
            (json.dumps(new_arch), view_id),
        )
        changed += 1
        _logger.info(
            "website_vanteras: vnt_addr actualizado en vista %s (%s)", view_id, key
        )
    _logger.info(
        "website_vanteras: migración C5 dirección aplicada en %s de %s vistas",
        changed, len(rows),
    )
