# Part of website_vanteras. See LICENSE file for full copyright and licensing details.
"""14 · Vídeo de fondo opcional en la portada, editable por sitio desde Odoo.

La plantilla ``vanteras_page`` está en ``noupdate=\"1\"`` para conservar las
ediciones del cliente; por eso el cambio del XML no se aplica a bases ya
instaladas. Esta migración sustituye, solo en las vistas de este módulo con la
clave ``website_vanteras.vanteras_page`` (la genérica y sus copias específicas
de sitio), el bloque literal ``.vnt-hero__media`` anterior por el bloque con
soporte de vídeo opcional. El bloque nuevo mantiene la imagen actual como
respaldo y no añade vídeo si el campo del sitio está vacío.

- Sustitución literal exacta por idioma: no interpreta ni reescribe el resto
  de la vista. Cualquier edición ajena (titular, cabecera, secciones, pie) queda
  intacta; se verifica que al deshacer el reemplazo se obtiene el texto original
  byte a byte.
- Idempotente: si el bloque nuevo ya está presente, no cambia nada. Si el
  bloque anterior no aparece exactamente una vez (vista editada o ambigua), se
  omite y se registra.
- ``arch_db`` se procesa idioma por idioma solo cuando es un objeto JSONB por
  idioma; los valores no textuales se conservan y los ``arch_db`` escalares se
  omiten y registran sin escribir.
- No toca ``website.page``, ``res.company``, indexación, menús nativos ni otros
  campos; conserva ``arch_updated``.
- Reversible: aplicar la sustitución inversa del bloque nuevo por el anterior.
- Esta migración no crea respaldos; antes de ejecutarla en una base existente
  debe tomarse un respaldo privado fuera de Git de las vistas afectadas.
"""
import json
import logging

_logger = logging.getLogger(__name__)

OLD_MEDIA = (
    '                        <div class="vnt-hero__media">\n'
    '                            <span class="vnt-media-tag">Imagen conceptual</span>\n'
    '                            <img t-att-src="vnt_hero_src" t-att-alt="vnt_hero_alt" loading="eager" fetchpriority="high"/>\n'
    '                        </div>'
)

NEW_MEDIA = (
    '                        <div class="vnt-hero__media" t-att-data-vnt-video-src="(\'/web/content/website/%s/vanteras_hero_video\' % website.id) if website.vanteras_hero_video else None">\n'
    '                            <span class="vnt-media-tag">Imagen conceptual</span>\n'
    '                            <img t-att-src="vnt_hero_src" t-att-alt="vnt_hero_alt" loading="eager" fetchpriority="high"/>\n'
    '                            <t t-if="website.vanteras_hero_video">\n'
    '                                <video id="vnt-hero-video" class="vnt-hero__video" autoplay="" muted="" loop="" playsinline="" preload="none" aria-hidden="true" tabindex="-1" disablepictureinpicture="" disableremoteplayback="" t-att-data-src="\'/web/content/website/%s/vanteras_hero_video\' % website.id"></video>\n'
    '                                <button type="button" class="vnt-hero__video-toggle" aria-controls="vnt-hero-video" aria-label="Pausar vídeo de fondo" hidden="hidden">Pausar vídeo</button>\n'
    '                            </t>\n'
    '                        </div>'
)

KEYS = ("website_vanteras.vanteras_page",)


def migrate_arch(arch):
    """Migra el HTML de un solo idioma.

    Devuelve ``(texto, estado)``. El texto solo cambia cuando el estado es
    ``migrated``; en cualquier otro caso se devuelve intacto.
    """
    if not isinstance(arch, str):
        return arch, "non_text"
    if NEW_MEDIA in arch:
        return arch, "already_migrated"
    occurrences = arch.count(OLD_MEDIA)
    if occurrences == 0:
        return arch, "custom_or_absent"
    if occurrences != 1:
        return arch, "ambiguous"
    replaced = arch.replace(OLD_MEDIA, NEW_MEDIA)
    # Garantía de alcance: el único cambio es el reemplazo literal.
    if replaced.replace(NEW_MEDIA, OLD_MEDIA) != arch:
        return arch, "not_reversible"
    return replaced, "migrated"


def migrate_arch_db(arch_db):
    """Procesa ``arch_db`` objeto por idioma.

    Devuelve ``(nuevo_arch_db, idiomas_migrados, omitidos)``. ``omitidos`` es
    una lista de ``(idioma, estado)``. Los idiomas no tocados se copian
    intactos; si ``arch_db`` no es un diccionario se devuelve tal cual.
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
        elif status != "already_migrated":
            skipped.append((lang, status))
    return new_arch, migrated, skipped


def migrate(cr, version):
    if not version:
        # Instalación nueva: el XML ya trae el soporte de vídeo.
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
                "website_vanteras: vista %s (%s) omitida en migración de vídeo: "
                "arch_db no es un diccionario (%s)",
                view_id, key, type(arch_db).__name__,
            )
            continue
        new_arch, migrated, skipped = migrate_arch_db(arch_db)
        for lang, status in skipped:
            if status == "ambiguous":
                detail = "bloque anterior repetido"
            elif status == "custom_or_absent":
                detail = "bloque anterior ausente o editado"
            elif status == "not_reversible":
                detail = "el reemplazo no es reversible byte a byte"
            else:
                detail = "contenido no textual"
            _logger.warning(
                "website_vanteras: vista %s (%s, %s) omitida en migración de vídeo: %s",
                view_id, key, lang, detail,
            )
        if not migrated:
            continue
        cr.execute(
            "UPDATE ir_ui_view SET arch_db = %s::jsonb, write_date = now() "
            "WHERE id = %s",
            (json.dumps(new_arch), view_id),
        )
        changed += 1
        _logger.info(
            "website_vanteras: vídeo de portada insertado en vista %s (%s), idiomas: %s",
            view_id, key, ", ".join(migrated),
        )
    _logger.info(
        "website_vanteras: migración 14 vídeo aplicada en %s de %s vistas",
        changed, len(rows),
    )
