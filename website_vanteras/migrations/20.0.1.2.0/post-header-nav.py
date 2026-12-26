# Part of website_vanteras. See LICENSE file for full copyright and licensing details.
"""C5 · Navegación de la portada: acceso a guía, proceso y contacto.

Las plantillas del módulo están en ``noupdate="1"`` para conservar las
ediciones del cliente; por eso el cambio del XML no se aplica a bases ya
instaladas. Esta migración inserta el bloque ``<nav class="vnt-nav">`` en las
vistas de la portada (``website_vanteras.vanteras_page``: la genérica y sus
copias específicas de sitio, que comparten clave), justo antes del fragmento
original de la cabecera:

    <span class="vnt-head__place">Santa Cruz de la Sierra · Bolivia</span>

- Sustitución literal exacta por idioma: no interpreta ni reescribe el resto
  del archivo; cualquier otra edición de la vista (titular, textos de proceso,
  contacto, etc.) queda intacta. Se verifica que al deshacer el reemplazo se
  obtiene el texto original byte a byte.
- Cada idioma de ``arch_db`` se procesa de forma independiente: un idioma
  ambiguo o ya migrado se omite y se registra sin impedir que los demás se
  actualicen; los idiomas no textuales se conservan tal cual.
- Solo actúa en un idioma si el fragmento original aparece exactamente una vez
  y el bloque nuevo aún no está presente; si no, lo omite y lo registra
  (idempotente: una segunda ejecución no cambia nada).
- Se omiten y registran las vistas cuyo ``arch_db`` no sea un diccionario.
- No toca ``website.page``, ``res.company``, indexación, menús ni vistas de
  otros módulos; conserva ``arch_updated``.
- Reversible: quitar el bloque nuevo (restaurar el fragmento original) y/o
  restaurar ``control-web/C5-navegacion-respaldo.json``.
"""
import json
import logging

_logger = logging.getLogger(__name__)

OLD = (
    '                            <span class="vnt-head__place">'
    'Santa Cruz de la Sierra · Bolivia</span>'
)

NEW = (
    '                            <nav class="vnt-nav" '
    'aria-label="Navegación principal">\n'
    '                                <a href="/electrico-o-hibrido">'
    'Eléctrico o híbrido</a>\n'
    '                                <a href="/como-importamos">'
    'Cómo importamos</a>\n'
    '                                <a href="#vnt-contacto">Contacto</a>\n'
    '                            </nav>\n'
) + OLD

KEYS = ("website_vanteras.vanteras_page",)


def migrate_arch(arch):
    """Migra el HTML de un solo idioma.

    Devuelve ``(texto, estado)`` donde estado es ``migrated``,
    ``already_migrated``, ``ambiguous``, ``not_reversible`` o ``non_text``.
    En cualquier estado distinto de ``migrated`` el texto se devuelve intacto.
    """
    if not isinstance(arch, str):
        return arch, "non_text"
    if "vnt-nav" in arch or NEW in arch:
        return arch, "already_migrated"
    occurrences = arch.count(OLD)
    if occurrences != 1:
        return arch, "ambiguous"
    replaced = arch.replace(OLD, NEW)
    # Garantía de alcance: el único cambio es el reemplazo literal.
    if replaced.replace(NEW, OLD) != arch:
        return arch, "not_reversible"
    return replaced, "migrated"


def migrate_arch_db(arch_db):
    """Procesa ``arch_db`` idioma por idioma.

    Devuelve ``(nuevo_arch_db, idiomas_migrados, omitidos)``. ``omitidos`` es
    una lista de ``(idioma, estado, apariciones)``. Los idiomas no tocados se
    copian intactos; si ``arch_db`` no es un diccionario se devuelve tal cual.
    """
    if not isinstance(arch_db, dict):
        return arch_db, [], []
    new_arch = dict(arch_db)
    migrated = []
    skipped = []
    for lang, arch in arch_db.items():
        new_value, status = migrate_arch(arch)
        if status == "migrated":
            new_arch[lang] = new_value
            migrated.append(lang)
        else:
            occurrences = arch.count(OLD) if isinstance(arch, str) else 0
            skipped.append((lang, status, occurrences))
    return new_arch, migrated, skipped


def migrate(cr, version):
    if not version:
        # Instalación nueva: el XML ya trae la navegación.
        return
    cr.execute(
        "SELECT id, key, arch_db FROM ir_ui_view WHERE key IN %s ORDER BY id",
        (KEYS,),
    )
    rows = cr.fetchall()
    changed = 0
    for view_id, key, arch_db in rows:
        if not isinstance(arch_db, dict):
            _logger.warning(
                "website_vanteras: vista %s (%s) omitida: arch_db no es un "
                "diccionario (%s)",
                view_id, key, type(arch_db).__name__,
            )
            continue
        new_arch, migrated, skipped = migrate_arch_db(arch_db)
        for lang, status, occurrences in skipped:
            if status == "ambiguous":
                detail = "%s apariciones del fragmento original" % occurrences
            elif status == "already_migrated":
                detail = "navegación vnt-nav ya presente"
            elif status == "not_reversible":
                detail = "el reemplazo no es reversible byte a byte"
            else:
                detail = "contenido no textual"
            _logger.warning(
                "website_vanteras: vista %s (%s, %s) omitida: %s",
                view_id, key, lang, detail,
            )
        if not migrated:
            continue
        cr.execute(
            "UPDATE ir_ui_view SET arch_db = %s::jsonb, write_date = now() WHERE id = %s",
            (json.dumps(new_arch), view_id),
        )
        changed += 1
        _logger.info(
            "website_vanteras: navegación vnt-nav insertada en vista %s (%s), "
            "idiomas: %s",
            view_id, key, ", ".join(migrated),
        )
    _logger.info(
        "website_vanteras: migración C5 navegación aplicada en %s de %s vistas",
        changed, len(rows),
    )
