# Part of website_vanteras. See LICENSE file for full copyright and licensing details.
"""12 · Navegación integrada de las cinco páginas editables.

Las plantillas del módulo están en ``noupdate="1"`` para conservar las
ediciones del cliente; por eso el cambio del XML no se aplica a bases ya
instaladas. Esta migración sustituye, solo en las vistas de este módulo (la
genérica y sus copias específicas de sitio, mismas claves), la cabecera
anterior por la cabecera común: logo a Inicio con nombre accesible, Guía de
compra (/electrico-o-hibrido), Cómo importamos, Nosotros, Contacto (/contacto)
y WhatsApp destacado con mensaje contextual leído de la compañía.

- Sustitución literal exacta del bloque ``<header>`` por idioma: no interpreta
  ni reescribe el resto de la vista. Cualquier edición ajena a la cabecera
  (titular, secciones, pie, contacto) queda intacta; se verifica que al
  deshacer el reemplazo se obtiene el texto original byte a byte.
- Cada idioma de ``arch_db`` se procesa de forma independiente: un idioma
  personalizado, ambiguo, ya migrado o no textual se conserva y se registra sin
  impedir que los demás se actualicen.
- Solo actúa en un idioma si el bloque anterior aparece exactamente una vez y
  el nuevo aún no está presente; si no, lo omite y lo registra (idempotente:
  una segunda ejecución no cambia nada).
- Se omiten y registran las vistas cuyo ``arch_db`` no sea un diccionario.
- No toca ``website.page``, ``res.company``, indexación, menús nativos, el
  redirect de ``/contactus`` ni las anclas heredadas; conserva ``arch_updated``.
- Reversible: aplicar la sustitución inversa del fragmento nuevo por el
  anterior. Esta migración no crea respaldos; antes de ejecutarla en una base
  existente debe tomarse un respaldo privado fuera de Git de las vistas
  afectadas.
"""
import json
import logging

_logger = logging.getLogger(__name__)

OLD_PORTADA = (
    '                        <header class="vnt-head vnt-head--over">\n'
    '                            <a class="vnt-brand" href="/" t-att-aria-label="website.name or vnt_company.name or \'Vanteras Motors\'">\n'
    '                                <img t-att-src="vnt_logo_src" t-att-alt="website.name or vnt_company.name or \'Vanteras Motors\'" width="238"/>\n'
    '                            </a>\n'
    '                            <nav class="vnt-nav" aria-label="Navegación principal">\n'
    '                                <a href="/electrico-o-hibrido">Eléctrico o híbrido</a>\n'
    '                                <a href="/como-importamos">Cómo importamos</a>\n'
    '                                <a href="#vnt-contacto">Contacto</a>\n'
    '                            </nav>\n'
    '                            <span class="vnt-head__place">Santa Cruz de la Sierra · Bolivia</span>\n'
    '                        </header>'
)

NEW_PORTADA = (
    '                        <header class="vnt-head vnt-head--over">\n'
    '                            <a class="vnt-brand" href="/" t-att-aria-label="\'Inicio · \' + (website.name or vnt_company.name or \'Vanteras Motors\')">\n'
    '                                <img t-att-src="vnt_logo_src" t-att-alt="website.name or vnt_company.name or \'Vanteras Motors\'" width="238"/>\n'
    '                            </a>\n'
    '                            <nav class="vnt-nav" aria-label="Navegación principal">\n'
    '                                <a href="/electrico-o-hibrido">Guía de compra</a>\n'
    '                                <a href="/como-importamos">Cómo importamos</a>\n'
    '                                <a href="/nosotros">Nosotros</a>\n'
    '                                <a href="/contacto">Contacto</a>\n'
    '                                <a class="vnt-nav__wa" t-if="vnt_wa" t-att-href="\'https://wa.me/\' + vnt_wa + \'?text=\' + quote_plus(\'Hola, quiero asesoría para elegir entre eléctrico o híbrido. Vengo de la portada de Vanteras Motors.\')" target="_blank" rel="noopener noreferrer">WhatsApp</a>\n'
    '                            </nav>\n'
    '                            <span class="vnt-head__place">Santa Cruz de la Sierra · Bolivia</span>\n'
    '                        </header>'
)

OLD_GUIA = (
    '                    <header class="vnt-doc-head">\n'
    '                        <div class="vnt-doc-head__inner">\n'
    '                            <a class="vnt-brand" href="/" t-att-aria-label="website.name or vnt_company.name or \'Vanteras Motors\'">\n'
    '                                <img t-att-src="vnt_logo_src" t-att-alt="website.name or vnt_company.name or \'Vanteras Motors\'" width="238"/>\n'
    '                            </a>\n'
    '                            <nav class="vnt-doc-nav" aria-label="Navegación de la guía">\n'
    '                                <a href="/">Inicio</a>\n'
    '                                <a href="/como-importamos">Cómo importamos</a>\n'
    '                                <a class="vnt-doc-nav__cta" href="/#vnt-contacto">Asesoría</a>\n'
    '                            </nav>\n'
    '                        </div>\n'
    '                    </header>'
)

NEW_GUIA = (
    '                    <header class="vnt-doc-head">\n'
    '                        <div class="vnt-doc-head__inner">\n'
    '                            <a class="vnt-brand" href="/" t-att-aria-label="\'Inicio · \' + (website.name or vnt_company.name or \'Vanteras Motors\')">\n'
    '                                <img t-att-src="vnt_logo_src" t-att-alt="website.name or vnt_company.name or \'Vanteras Motors\'" width="238"/>\n'
    '                            </a>\n'
    '                            <nav class="vnt-doc-nav" aria-label="Navegación principal">\n'
    '                                <a href="/electrico-o-hibrido" aria-current="page">Guía de compra</a>\n'
    '                                <a href="/como-importamos">Cómo importamos</a>\n'
    '                                <a href="/nosotros">Nosotros</a>\n'
    '                                <a href="/contacto">Contacto</a>\n'
    '                                <a class="vnt-doc-nav__cta" t-if="vnt_wa" t-att-href="\'https://wa.me/\' + vnt_wa + \'?text=\' + quote_plus(\'Hola, leí la guía de compra y quiero asesoría según mi uso y mis recorridos.\')" target="_blank" rel="noopener noreferrer">WhatsApp</a>\n'
    '                            </nav>\n'
    '                        </div>\n'
    '                    </header>'
)

OLD_COMO = (
    '                    <header class="vnt-doc-head">\n'
    '                        <div class="vnt-doc-head__inner">\n'
    '                            <a class="vnt-brand" href="/" t-att-aria-label="website.name or vnt_company.name or \'Vanteras Motors\'">\n'
    '                                <img t-att-src="vnt_logo_src" t-att-alt="website.name or vnt_company.name or \'Vanteras Motors\'" width="238"/>\n'
    '                            </a>\n'
    '                            <nav class="vnt-doc-nav" aria-label="Navegación de la importación">\n'
    '                                <a href="/">Inicio</a>\n'
    '                                <a href="/electrico-o-hibrido">¿Eléctrico o híbrido?</a>\n'
    '                                <a class="vnt-doc-nav__cta" href="/#vnt-contacto">Asesoría</a>\n'
    '                            </nav>\n'
    '                        </div>\n'
    '                    </header>'
)

NEW_COMO = (
    '                    <header class="vnt-doc-head">\n'
    '                        <div class="vnt-doc-head__inner">\n'
    '                            <a class="vnt-brand" href="/" t-att-aria-label="\'Inicio · \' + (website.name or vnt_company.name or \'Vanteras Motors\')">\n'
    '                                <img t-att-src="vnt_logo_src" t-att-alt="website.name or vnt_company.name or \'Vanteras Motors\'" width="238"/>\n'
    '                            </a>\n'
    '                            <nav class="vnt-doc-nav" aria-label="Navegación principal">\n'
    '                                <a href="/electrico-o-hibrido">Guía de compra</a>\n'
    '                                <a href="/como-importamos" aria-current="page">Cómo importamos</a>\n'
    '                                <a href="/nosotros">Nosotros</a>\n'
    '                                <a href="/contacto">Contacto</a>\n'
    '                                <a class="vnt-doc-nav__cta" t-if="vnt_wa" t-att-href="\'https://wa.me/\' + vnt_wa + \'?text=\' + quote_plus(\'Hola, quiero consultar sobre la importación bajo pedido de un vehículo.\')" target="_blank" rel="noopener noreferrer">WhatsApp</a>\n'
    '                            </nav>\n'
    '                        </div>\n'
    '                    </header>'
)

OLD_NOSOTROS = (
    '                    <header class="vnt-doc-head">\n'
    '                        <div class="vnt-doc-head__inner">\n'
    '                            <a class="vnt-brand" href="/" t-att-aria-label="website.name or vnt_company.name or \'Vanteras Motors\'">\n'
    '                                <img t-att-src="vnt_logo_src" t-att-alt="website.name or vnt_company.name or \'Vanteras Motors\'" width="238"/>\n'
    '                            </a>\n'
    '                            <nav class="vnt-doc-nav" aria-label="Navegación de nosotros">\n'
    '                                <a href="/">Inicio</a>\n'
    '                                <a href="/electrico-o-hibrido">¿Eléctrico o híbrido?</a>\n'
    '                                <a href="/como-importamos">Cómo importamos</a>\n'
    '                                <a class="vnt-doc-nav__cta" href="/contacto">Contacto</a>\n'
    '                            </nav>\n'
    '                        </div>\n'
    '                    </header>'
)

NEW_NOSOTROS = (
    '                    <header class="vnt-doc-head">\n'
    '                        <div class="vnt-doc-head__inner">\n'
    '                            <a class="vnt-brand" href="/" t-att-aria-label="\'Inicio · \' + (website.name or vnt_company.name or \'Vanteras Motors\')">\n'
    '                                <img t-att-src="vnt_logo_src" t-att-alt="website.name or vnt_company.name or \'Vanteras Motors\'" width="238"/>\n'
    '                            </a>\n'
    '                            <nav class="vnt-doc-nav" aria-label="Navegación principal">\n'
    '                                <a href="/electrico-o-hibrido">Guía de compra</a>\n'
    '                                <a href="/como-importamos">Cómo importamos</a>\n'
    '                                <a href="/nosotros" aria-current="page">Nosotros</a>\n'
    '                                <a href="/contacto">Contacto</a>\n'
    '                                <a class="vnt-doc-nav__cta" t-if="vnt_wa" t-att-href="\'https://wa.me/\' + vnt_wa + \'?text=\' + quote_plus(\'Hola, quiero conocer más sobre Vanteras Motors.\')" target="_blank" rel="noopener noreferrer">WhatsApp</a>\n'
    '                            </nav>\n'
    '                        </div>\n'
    '                    </header>'
)

OLD_CONTACTO = (
    '                    <header class="vnt-doc-head">\n'
    '                        <div class="vnt-doc-head__inner">\n'
    '                            <a class="vnt-brand" href="/" t-att-aria-label="website.name or vnt_company.name or \'Vanteras Motors\'">\n'
    '                                <img t-att-src="vnt_logo_src" t-att-alt="website.name or vnt_company.name or \'Vanteras Motors\'" width="238"/>\n'
    '                            </a>\n'
    '                            <nav class="vnt-doc-nav" aria-label="Navegación de contacto">\n'
    '                                <a href="/">Inicio</a>\n'
    '                                <a href="/electrico-o-hibrido">¿Eléctrico o híbrido?</a>\n'
    '                                <a href="/como-importamos">Cómo importamos</a>\n'
    '                                <a href="/nosotros">Nosotros</a>\n'
    '                            </nav>\n'
    '                        </div>\n'
    '                    </header>'
)

NEW_CONTACTO = (
    '                    <header class="vnt-doc-head">\n'
    '                        <div class="vnt-doc-head__inner">\n'
    '                            <a class="vnt-brand" href="/" t-att-aria-label="\'Inicio · \' + (website.name or vnt_company.name or \'Vanteras Motors\')">\n'
    '                                <img t-att-src="vnt_logo_src" t-att-alt="website.name or vnt_company.name or \'Vanteras Motors\'" width="238"/>\n'
    '                            </a>\n'
    '                            <nav class="vnt-doc-nav" aria-label="Navegación principal">\n'
    '                                <a href="/electrico-o-hibrido">Guía de compra</a>\n'
    '                                <a href="/como-importamos">Cómo importamos</a>\n'
    '                                <a href="/nosotros">Nosotros</a>\n'
    '                                <a href="/contacto" aria-current="page">Contacto</a>\n'
    '                                <a class="vnt-doc-nav__cta" t-if="vnt_wa" t-att-href="\'https://wa.me/\' + vnt_wa + \'?text=\' + quote_plus(\'Hola, quiero hacer una consulta a Vanteras Motors.\')" target="_blank" rel="noopener noreferrer">WhatsApp</a>\n'
    '                            </nav>\n'
    '                        </div>\n'
    '                    </header>'
)

HEADERS = {
    "website_vanteras.vanteras_page": (OLD_PORTADA, NEW_PORTADA),
    "website_vanteras.electrico_o_hibrido_page": (OLD_GUIA, NEW_GUIA),
    "website_vanteras.como_importamos_page": (OLD_COMO, NEW_COMO),
    "website_vanteras.nosotros_page": (OLD_NOSOTROS, NEW_NOSOTROS),
    "website_vanteras.contacto_page": (OLD_CONTACTO, NEW_CONTACTO),
}


def migrate_arch(arch, key):
    """Migra el HTML de un solo idioma.

    Devuelve ``(texto, estado, apariciones)``. El texto solo cambia cuando el
    estado es ``migrated``; en cualquier otro caso se devuelve intacto.
    """
    old, new = HEADERS[key]
    if not isinstance(arch, str):
        return arch, "non_text", 0
    occurrences = arch.count(old)
    if new in arch:
        return arch, "already_migrated", occurrences
    if occurrences == 0:
        return arch, "custom_or_absent", 0
    if occurrences != 1:
        return arch, "ambiguous", occurrences
    replaced = arch.replace(old, new)
    # Garantía de alcance: el único cambio es el reemplazo literal.
    if replaced.replace(new, old) != arch:
        return arch, "not_reversible", occurrences
    return replaced, "migrated", 1


def migrate_arch_db(arch_db, key):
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
        new_value, status, occurrences = migrate_arch(arch, key)
        if status == "migrated":
            new_arch[lang] = new_value
            migrated.append(lang)
        else:
            skipped.append((lang, status, occurrences))
    return new_arch, migrated, skipped


def migrate(cr, version):
    if not version:
        # Instalación nueva: el XML ya trae la navegación integrada.
        return
    keys = tuple(HEADERS)
    cr.execute(
        "SELECT id, key, arch_db FROM ir_ui_view WHERE key IN %s ORDER BY id",
        (keys,),
    )
    rows = cr.fetchall()
    changed = 0
    for view_id, key, arch_db in rows:
        if key not in HEADERS:
            continue
        if not isinstance(arch_db, dict):
            _logger.warning(
                "website_vanteras: vista %s (%s) omitida: arch_db no es un "
                "diccionario (%s)",
                view_id, key, type(arch_db).__name__,
            )
            continue
        new_arch, migrated, skipped = migrate_arch_db(arch_db, key)
        for lang, status, occurrences in skipped:
            if status == "already_migrated":
                _logger.info(
                    "website_vanteras: vista %s (%s, %s) omitida: cabecera "
                    "nueva ya presente (ya migrada)",
                    view_id, key, lang,
                )
                continue
            if status == "ambiguous":
                detail = "%s apariciones del bloque original" % occurrences
            elif status == "custom_or_absent":
                detail = "%s apariciones del bloque original; cabecera editada o distinta" % occurrences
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
            "UPDATE ir_ui_view SET arch_db = %s::jsonb, write_date = now() "
            "WHERE id = %s",
            (json.dumps(new_arch), view_id),
        )
        changed += 1
        _logger.info(
            "website_vanteras: navegación integrada insertada en vista %s (%s), "
            "idiomas: %s",
            view_id, key, ", ".join(migrated),
        )
    _logger.info(
        "website_vanteras: migración 12 navegación aplicada en %s de %s vistas",
        changed, len(rows),
    )
