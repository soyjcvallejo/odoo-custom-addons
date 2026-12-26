# Part of website_vanteras. See LICENSE file for full copyright and licensing details.
"""C10 · Costo de uso: insertar la sección #vnt-costo-uso en la guía.

La vista de la guía (``website_vanteras.electrico_o_hibrido_page`` y sus
copias específicas de sitio, que comparten clave) está en ``noupdate="1"`` para
conservar las ediciones del cliente; por eso el cambio del XML no se aplica a
bases ya instaladas. Esta migración inserta la sección nueva justo antes del
bloque CTA de la guía, que cierra la zona clara de la página:

                        <section class="vnt-doc-cta" aria-labelledby="vnt-guia-cta-t">

Solo inserta; nunca sustituye ni reescribe el contenido existente. Se aplica
por igual a todos los idiomas presentes en ``arch_db`` para no perder sus
ediciones ni dejar la sección fuera de un idioma; el texto nuevo queda en
español y puede traducirse después con el editor. Si una vista ya contiene el
ancla de la sección, se omite (idempotente). Si el bloque CTA no aparece
exactamente una vez en alguno de sus idiomas, se omite la vista completa y se
registra, sin tocar ninguna versión lingüística.

- Selectiva: solo vistas con la clave de la guía; no toca ``website.page``,
  otras páginas, menús ni ``arch_updated``.
- Reversible: quitar exactamente ``SECTION`` de cada idioma restaura el texto
  original byte a byte (ver ``_remove_section``); también se puede restaurar
  una copia previa de ``ir_ui_view.arch_db``.
"""
import json
import logging

_logger = logging.getLogger(__name__)

SECTION_MARKER = 'id="vnt-costo-uso"'

ANCHOR = '                    <section class="vnt-doc-cta" aria-labelledby="vnt-guia-cta-t">'

SECTION = """                    <section class="vnt-doc-section" id="vnt-costo-uso" aria-labelledby="vnt-costo-uso-t">
                        <div class="vnt-doc-inner">
                            <p class="vnt-eyebrow">Costo de uso</p>
                            <h2 id="vnt-costo-uso-t">El costo de uso se compara con el mismo recorrido</h2>
                            <p class="vnt-doc-intro">El precio de compra es solo una parte de la decisión. Para comparar dos vehículos hay que mirar lo que cuesta usarlos durante el mismo tiempo y la misma distancia. Esta sección es de costo de uso: no calcula ni sustituye la cotización de importación. El desglose de importación, tributos y trámites se consulta en <a class="vnt-cost-link" href="/como-importamos#vnt-costos">costos de importación</a>.</p>
                            <div class="vnt-cost-grid">
                                <article class="vnt-cost-card">
                                    <h3>Primero separa tres cosas</h3>
                                    <ul class="vnt-cost-list">
                                        <li><strong>Precio inicial:</strong> cuánto cuesta adquirir el vehículo. Si se importa, el desglose de importación, tributos y trámites corresponde a la cotización y a <a class="vnt-cost-link" href="/como-importamos#vnt-costos">costos de importación</a>; no se mezcla con el costo de uso.</li>
                                        <li><strong>Costos recurrentes:</strong> energía o combustible, mantenimiento, seguro y otros gastos periódicos de operación.</li>
                                        <li><strong>Instalación y extras:</strong> si necesitas un cargador o adecuar la instalación eléctrica, cotízalos por separado. Distingue lo necesario para tu caso de los accesorios opcionales.</li>
                                    </ul>
                                </article>
                                <article class="vnt-cost-card">
                                    <h3>Usa el mismo periodo y la misma distancia</h3>
                                    <p>Elige un periodo y una distancia que se parezcan a tu recorrido real y compara ambos vehículos con esos mismos datos. Anota los supuestos que cambian el resultado: clima, carga transportada, velocidad, forma de conducir y precio de la energía o del combustible con su fecha.</p>
                                </article>
                                <article class="vnt-cost-card">
                                    <h3>Cuenta energía y combustible sin duplicar</h3>
                                    <ul class="vnt-cost-list">
                                        <li><strong>Eléctrico:</strong> solo consumo de red. Usa la energía que realmente cargas, no una cifra general.</li>
                                        <li><strong>Híbrido convencional:</strong> no se enchufa. Solo corresponde combustible; no hay línea de consumo de red.</li>
                                        <li><strong>Híbrido enchufable:</strong> en un mismo trayecto puede usar electricidad y combustible. Para el mismo periodo, suma el costo de los kWh cargados desde la red y el de los litros utilizados sobre la misma distancia. No sumes dos veces la distancia ni cuentes como compra la energía recuperada al frenar.</li>
                                    </ul>
                                </article>
                            </div>
                            <div class="vnt-cost-formula">
                                <h3>Cómo estimar con tus datos</h3>
                                <p>Con registros reales, multiplica los kWh facturados por su tarifa y los litros consumidos por su precio por litro. Separa las cargas en casa y en puntos públicos si las tarifas cambian.</p>
                                <p>Para estimar con datos de consumo, usa <code>consumo en kWh/100 km × (kilómetros del periodo / 100) × precio por kWh</code> en el eléctrico, y <code>consumo en L/100 km × (kilómetros del periodo / 100) × precio por litro</code> en el combustible. En el híbrido enchufable aplica ambas fórmulas a la misma distancia y suma los resultados. No sumes la estimación al gasto real del mismo recorrido.</p>
                            </div>
                            <p class="vnt-doc-note">El mantenimiento se calcula según el plan del fabricante y la distancia del periodo, con repuestos y mano de obra cotizados en Santa Cruz de la Sierra. Neumáticos, frenos y fluidos pueden cambiar entre vehículos; no supongas que uno cuesta menos sin una cotización. La reventa es un escenario: depende del mercado, del modelo, del kilometraje, del estado de la batería y de condiciones que hoy no se pueden fijar. Si la miras, muéstrala separada con rango, escenario y fecha; no es una garantía.</p>
                            <h3 class="vnt-cost-subtitle" id="vnt-costo-ficha-t">Ficha para comparar dos vehículos</h3>
                            <p class="vnt-cost-intro">Completa una columna por vehículo. Si un dato falta, escribe «falta»; no lo estimes en silencio.</p>
                            <div class="vnt-cost-sheet">
                                <table class="vnt-cost-table" aria-labelledby="vnt-costo-ficha-t">
                                    <caption class="visually-hidden">Ficha para comparar dos vehículos, con columnas para vehículo A y vehículo B.</caption>
                                    <thead>
                                        <tr>
                                            <th scope="col">Concepto</th>
                                            <th scope="col">Vehículo A</th>
                                            <th scope="col">Vehículo B</th>
                                        </tr>
                                    </thead>
                                    <tbody>
                                        <tr><th scope="row">Periodo (mismo para ambos)</th><td data-label="Vehículo A"></td><td data-label="Vehículo B"></td></tr>
                                        <tr><th scope="row">Distancia del periodo (misma para ambos)</th><td data-label="Vehículo A"></td><td data-label="Vehículo B"></td></tr>
                                        <tr><th scope="row">Supuestos: recorrido, clima, carga, conducción</th><td data-label="Vehículo A"></td><td data-label="Vehículo B"></td></tr>
                                        <tr><th scope="row">Precio inicial del vehículo (aparte del uso)</th><td data-label="Vehículo A"></td><td data-label="Vehículo B"></td></tr>
                                        <tr><th scope="row">Importación según cotización (aparte del uso)</th><td data-label="Vehículo A"></td><td data-label="Vehículo B"></td></tr>
                                        <tr><th scope="row">Electricidad: consumo en kWh/100 km, precio y fecha</th><td data-label="Vehículo A"></td><td data-label="Vehículo B"></td></tr>
                                        <tr><th scope="row">Electricidad: kWh facturados y costo por tarifa</th><td data-label="Vehículo A"></td><td data-label="Vehículo B"></td></tr>
                                        <tr><th scope="row">Combustible: consumo en L/100 km, precio y fecha</th><td data-label="Vehículo A"></td><td data-label="Vehículo B"></td></tr>
                                        <tr><th scope="row">Combustible: litros consumidos y costo</th><td data-label="Vehículo A"></td><td data-label="Vehículo B"></td></tr>
                                        <tr><th scope="row">Mantenimiento del periodo (cotizado)</th><td data-label="Vehículo A"></td><td data-label="Vehículo B"></td></tr>
                                        <tr><th scope="row">Seguro y otros recurrentes</th><td data-label="Vehículo A"></td><td data-label="Vehículo B"></td></tr>
                                        <tr><th scope="row"><strong>Total de costos recurrentes del periodo</strong></th><td data-label="Vehículo A"></td><td data-label="Vehículo B"></td></tr>
                                        <tr><th scope="row">Opcionales: cargador, adecuación, accesorios</th><td data-label="Vehículo A"></td><td data-label="Vehículo B"></td></tr>
                                        <tr><th scope="row">Reventa estimada: rango y escenario (separado)</th><td data-label="Vehículo A"></td><td data-label="Vehículo B"></td></tr>
                                    </tbody>
                                </table>
                            </div>
                            <p class="vnt-cost-close">No existe un ahorro igual para todos. El resultado cambia con tu recorrido, tu tarifa, el precio del combustible, la forma de carga y el mantenimiento. Si con tus datos un vehículo no muestra una ventaja clara, también es una respuesta útil. Pide los supuestos por escrito.</p>
                            <div class="vnt-actions">
                                <a class="vnt-btn vnt-btn--primary" href="/#vnt-contacto">Cuéntanos tu recorrido y tus opciones de carga<svg viewBox="0 0 16 16" fill="none" aria-hidden="true"><path d="M2 8h11M9 4l4 4-4 4" stroke="currentColor" stroke-width="1.6" stroke-linecap="square"/></svg></a>
                                <a class="vnt-btn vnt-btn--outline" href="/como-importamos#vnt-costos">Cómo se calcula la importación<svg viewBox="0 0 16 16" fill="none" aria-hidden="true"><path d="M8 2v11M4 9l4 4 4-4" stroke="currentColor" stroke-width="1.6" stroke-linecap="square"/></svg></a>
                            </div>
                        </div>
                    </section>
"""

KEYS = ("website_vanteras.electrico_o_hibrido_page",)


def _insert_section(arch):
    """Devuelve ``arch`` con la sección insertada, o ``None`` si no aplica.

    No interpreta ni reescribe el resto del archivo: solo inserta ``SECTION``
    antes de la única aparición de ``ANCHOR``. Comprueba que al quitar la
    sección se recupera el texto original byte a byte.
    """
    if not isinstance(arch, str) or SECTION_MARKER in arch:
        return None
    if arch.count(ANCHOR) != 1:
        return None
    replaced = arch.replace(ANCHOR, SECTION + ANCHOR, 1)
    if replaced.replace(SECTION, "", 1) != arch:
        return None
    return replaced


def _remove_section(arch):
    """Reversión exacta: quita la sección insertada y devuelve el original."""
    if not isinstance(arch, str) or SECTION_MARKER not in arch:
        return None
    if arch.count(SECTION) != 1:
        return None
    restored = arch.replace(SECTION, "", 1)
    if restored.replace(ANCHOR, SECTION + ANCHOR, 1) != arch:
        return None
    return restored


def migrate(cr, version):
    if not version:
        # Instalación nueva: el XML ya trae la sección.
        return
    cr.execute(
        "SELECT id, key, arch_db FROM ir_ui_view WHERE key IN %s ORDER BY id",
        (KEYS,),
    )
    rows = cr.fetchall()
    changed = 0
    already = 0
    for view_id, key, arch_db in rows:
        if not isinstance(arch_db, dict):
            continue
        if any(
            isinstance(arch, str) and SECTION_MARKER in arch
            for arch in arch_db.values()
        ):
            already += 1
            continue
        new_arch = {}
        touched = False
        skipped = False
        for lang, arch in arch_db.items():
            if not isinstance(arch, str):
                new_arch[lang] = arch
                continue
            replaced = _insert_section(arch)
            if replaced is None:
                _logger.warning(
                    "website_vanteras: vista %s (%s, %s) omitida: "
                    "el bloque CTA no aparece exactamente una vez o el "
                    "reemplazo no es reversible byte a byte",
                    view_id, key, lang,
                )
                skipped = True
                break
            new_arch[lang] = replaced
            touched = True
        if skipped or not touched or new_arch is None:
            continue
        cr.execute(
            "UPDATE ir_ui_view SET arch_db = %s::jsonb, write_date = now() WHERE id = %s",
            (json.dumps(new_arch), view_id),
        )
        changed += 1
        _logger.info(
            "website_vanteras: sección vnt-costo-uso insertada en vista %s (%s), "
            "%s idioma(s)",
            view_id, key, len(new_arch),
        )
    _logger.info(
        "website_vanteras: migración C10 costo de uso aplicada en %s de %s vistas "
        "(%s ya tenían la sección)",
        changed, len(rows), already,
    )
