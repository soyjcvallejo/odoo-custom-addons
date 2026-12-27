# Part of website_vanteras. See LICENSE file for full copyright and licensing details.
"""15 · Ruta propia del sitio para el vídeo de portada (20.0.1.7.0).

Las vistas ``website_vanteras.vanteras_page`` ya distribuidas en 20.0.1.6.0
conservan el bloque de vídeo con la URL genérica
``/web/content/website/<id>/vanteras_hero_video`` y la condición sobre el
campo binario restringido. Esta migración sustituye, solo dentro de las vistas
de este módulo con esa clave (genérica y copias de sitio), el bloque literal
anterior por el bloque con la ruta propia ``/vanteras/hero-video`` y la bandera
pública ``vanteras_hero_video_available``.

- Sustitución literal exacta por idioma, reversible e idempotente.
- ``arch_db`` se procesa idioma por idioma solo cuando es un objeto JSONB por
  idioma; los ``arch_db`` escalares se omiten y registran sin escribir.
- Conserva ediciones ajenas al bloque y ``arch_updated``.
- No crea respaldos: antes de ejecutarla debe guardarse fuera de Git una copia
  privada de las vistas afectadas.
"""
import json
import logging

_logger = logging.getLogger(__name__)

OLD_MEDIA = (
    '                        <div class="vnt-hero__media" t-att-data-vnt-video-src="(\'/web/content/website/%s/vanteras_hero_video\' % website.id) if website.vanteras_hero_video else None">\n'
    '                            <span class="vnt-media-tag">Imagen conceptual</span>\n'
    '                            <img t-att-src="vnt_hero_src" t-att-alt="vnt_hero_alt" loading="eager" fetchpriority="high"/>\n'
    '                            <t t-if="website.vanteras_hero_video">\n'
    '                                <video id="vnt-hero-video" class="vnt-hero__video" autoplay="" muted="" loop="" playsinline="" preload="none" aria-hidden="true" tabindex="-1" disablepictureinpicture="" disableremoteplayback="" t-att-data-src="\'/web/content/website/%s/vanteras_hero_video\' % website.id"></video>\n'
    '                                <button type="button" class="vnt-hero__video-toggle" aria-controls="vnt-hero-video" aria-label="Pausar vídeo de fondo" hidden="hidden">Pausar vídeo</button>\n'
    '                            </t>\n'
    '                        </div>'
)

NEW_MEDIA = (
    '                        <div class="vnt-hero__media" t-att-data-vnt-video-src="\'/vanteras/hero-video\' if website.vanteras_hero_video_available else None">\n'
    '                            <span class="vnt-media-tag">Imagen conceptual</span>\n'
    '                            <img t-att-src="vnt_hero_src" t-att-alt="vnt_hero_alt" loading="eager" fetchpriority="high"/>\n'
    '                            <t t-if="website.vanteras_hero_video_available">\n'
    '                                <video id="vnt-hero-video" class="vnt-hero__video" autoplay="" muted="" loop="" playsinline="" preload="none" aria-hidden="true" tabindex="-1" disablepictureinpicture="" disableremoteplayback="" data-src="/vanteras/hero-video"></video>\n'
    '                                <button type="button" class="vnt-hero__video-toggle" aria-controls="vnt-hero-video" aria-label="Reproducir vídeo de fondo" hidden="hidden">Reproducir vídeo</button>\n'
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
    if replaced.replace(NEW_MEDIA, OLD_MEDIA) != arch:
        return arch, "not_reversible"
    return replaced, "migrated"


def migrate_arch_db(arch_db):
    """Procesa ``arch_db`` objeto por idioma (sin escribir escalares)."""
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
        # Instalación nueva: el XML ya trae la ruta propia del sitio.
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
                "website_vanteras: vista %s (%s) omitida en migración de ruta "
                "de vídeo: arch_db no es un diccionario (%s)",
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
                "website_vanteras: vista %s (%s, %s) omitida en migración de "
                "ruta de vídeo: %s",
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
            "website_vanteras: ruta propia de vídeo insertada en vista %s (%s), "
            "idiomas: %s",
            view_id, key, ", ".join(migrated),
        )
    _logger.info(
        "website_vanteras: migración 15 ruta de vídeo aplicada en %s de %s vistas",
        changed, len(rows),
    )
