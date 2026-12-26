# Part of website_vanteras. See LICENSE file for full copyright and licensing details.

"""Pruebas de las páginas interiores C1–C5: guía y proceso de importación.

Cubren configuración de las páginas nativas (URL, publicación, no indexadas,
noupdate), render anónimo, contenido editorial mínimo, enlaces internos y
hacia la asesoría de la portada, contacto leído de la compañía, ausencia de
enlaces desde la portada y edición web real (editar → guardar → recargar) en
la guía. Datos de contacto ficticios dentro de la transacción de prueba.
"""

import importlib.util
import json
import os
import re

from lxml import html as lxml_html

from odoo.tests import HttpCase, tagged
from odoo.tests.common import new_test_user

from .test_website_vanteras import _JS_HARNESS

GUIDE_URL = "/electrico-o-hibrido"
PROCESS_URL = "/como-importamos"
EDITED_TITLE = "Titular C1-C5 de prueba · ¿Eléctrico, híbrido o enchufable?"

# Sesión del editor sobre la guía: abrir, editar el h1, guardar, recargar en
# un iframe nuevo y comprobar que el titular persiste y el resto no cambia.
_JS_EDIT_GUIDE = """
    (async () => {
        %(harness)s
        const PAGE = %(url)s;
        const NEW_TITLE = %(edited)s;
        const readyFrame = () => {
            const d = getIframeDoc();
            return d && d.body.getAttribute("is-ready") === "true" &&
                d.querySelector(".vnt-page--doc") ? d : null;
        };
        await waitFor("iframe con .vnt-page--doc", readyFrame);
        const initialTitle = await waitFor("titular de la guía", () => {
            const d = getIframeDoc();
            return plainText(d && d.querySelector(".vnt-page--doc h1"));
        });
        const snapshot = (d) => ({
            lede: plainText(d.querySelector(".vnt-doc-lede")),
            h2: plainText(d.querySelector("#vnt-guia-compara-t")),
            techs: d.querySelectorAll(".vnt-tech").length,
        });
        const before = snapshot(getIframeDoc());
        if (!before.lede || !before.h2 || before.techs !== 3) {
            throw new Error("Guía incompleta antes de editar: " + JSON.stringify(before));
        }
        (await waitFor(".o_edit_website_container button",
            () => document.querySelector(".o_edit_website_container button"))).click();
        await waitFor(".o_builder_sidebar_open",
            () => document.querySelector(".o_builder_sidebar_open"));
        const target = await waitFor("h1 editable dentro de .vnt-page--doc", () => {
            const d = getIframeDoc();
            const h1 = d && d.querySelector(".vnt-page--doc h1");
            const root = h1 && h1.closest("[contenteditable]");
            const viewEl = h1 && h1.closest('[data-oe-model="ir.ui.view"]');
            if (!h1 || !root || root.getAttribute("contenteditable") !== "true" ||
                    !viewEl || !viewEl.getAttribute("data-oe-id")) {
                return null;
            }
            return {d, h1, root, viewEl};
        });
        const doc = target.d;
        doc.defaultView.focus();
        target.h1.dispatchEvent(
            new doc.defaultView.MouseEvent("click", {bubbles: true})
        );
        doc.defaultView.getSelection().selectAllChildren(target.h1);
        await sleep(200);
        if (!doc.execCommand("insertText", false, NEW_TITLE)) {
            throw new Error("execCommand('insertText') devolvió false en el h1 de la guía");
        }
        await waitFor("h1 con el texto nuevo en el iframe", () => {
            const d = getIframeDoc();
            return plainText(d && d.querySelector(".vnt-page--doc h1")) === NEW_TITLE;
        });
        (await waitFor("botón Guardar del editor",
            () => document.querySelector('button[data-action="save"]'))).click();
        await waitFor("cierre del editor tras Guardar", () =>
            !document.querySelector(".o_builder_sidebar_open") &&
            !document.querySelector('button[data-action="save"]'));
        await waitFor("iframe recargado con el texto nuevo", () => {
            const d = readyFrame();
            return d && plainText(d.querySelector(".vnt-page--doc h1")) === NEW_TITLE ? d : null;
        });
        console.log(`vnt-c1 · edición guardada: ${initialTitle} -> ${NEW_TITLE}` +
            ` (${target.root.tagName}#${target.root.id}` +
            ` en ir.ui.view:${target.viewEl.getAttribute("data-oe-id")})`);

        // Recarga: documento nuevo pedido al servidor en un iframe nuevo.
        const reloadFrame = document.createElement("iframe");
        reloadFrame.id = "vnt-c1-reload";
        reloadFrame.style.cssText =
            "position:absolute;left:-9999px;top:0;width:1024px;height:768px;";
        reloadFrame.src = PAGE + "?c1_reload=" + Date.now();
        document.body.appendChild(reloadFrame);
        const reloadDoc = await waitFor("titular nuevo en la guía recargada", () => {
            const rd = reloadFrame.contentDocument;
            if (!rd || !rd.body) {
                return null;
            }
            attach(rd.defaultView);
            return rd.body.getAttribute("is-ready") === "true" &&
                plainText(rd.querySelector(".vnt-page--doc h1")) === NEW_TITLE ? rd : null;
        });
        if (initialTitle !== NEW_TITLE && !NEW_TITLE.includes(initialTitle) &&
                reloadDoc.body.innerText.includes(initialTitle)) {
            throw new Error("El titular anterior sigue visible tras recargar la guía");
        }
        const after = snapshot(reloadDoc);
        if (JSON.stringify(after) !== JSON.stringify(before)) {
            throw new Error("Contenido de la guía alterado tras recargar: " +
                JSON.stringify({before, after}));
        }
        console.log("test successful");
    })()
"""


def _js_doc(url, expected_title, template=_JS_EDIT_GUIDE):
    return template % {
        "harness": _JS_HARNESS,
        "url": json.dumps(url),
        "edited": json.dumps(expected_title),
    }


@tagged("post_install", "-at_install")
class TestWebsiteVanterasGuiaImportacion(HttpCase):
    """Páginas /electrico-o-hibrido y /como-importamos (bloque C1–C5)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.website = cls.env["website"].search([], limit=1)
        cls.company = cls.website.company_id or cls.env.company
        cls.guide = cls.env.ref(
            "website_vanteras.electrico_o_hibrido_page_record",
            raise_if_not_found=False,
        )
        cls.process = cls.env.ref(
            "website_vanteras.como_importamos_page_record",
            raise_if_not_found=False,
        )
        cls.guide_view = cls.env.ref(
            "website_vanteras.electrico_o_hibrido_page",
            raise_if_not_found=False,
        )
        cls.process_view = cls.env.ref(
            "website_vanteras.como_importamos_page",
            raise_if_not_found=False,
        )

    def _pages(self):
        self.assertTrue(self.guide, "Falta la página website_vanteras.electrico_o_hibrido_page_record")
        self.assertTrue(self.process, "Falta la página website_vanteras.como_importamos_page_record")
        self.assertTrue(self.guide_view, "Falta la plantilla website_vanteras.electrico_o_hibrido_page")
        self.assertTrue(self.process_view, "Falta la plantilla website_vanteras.como_importamos_page")
        return self.guide, self.process

    def _get(self, url):
        response = self.url_open(url)
        self.assertEqual(response.status_code, 200, "GET %s no devolvió 200" % url)
        return response.text

    def _doc(self, url):
        return lxml_html.fromstring(self._get(url))

    @staticmethod
    def _text(document):
        return " ".join(document.text_content().split())

    @staticmethod
    def _main(document):
        """Contenedor editable .vnt-page--doc (excluye cabecera/pie estándar
        ocultos del sitio, que Odoo renderiza igualmente con d-none)."""
        nodes = document.xpath(
            "//*[contains(concat(' ', normalize-space(@class), ' '), ' vnt-page--doc ')]"
        )
        return nodes[0] if len(nodes) == 1 else None

    @classmethod
    def _main_html(cls, document):
        main = cls._main(document)
        return lxml_html.tostring(main, encoding="unicode") if main is not None else ""

    @classmethod
    def _main_text(cls, document):
        main = cls._main(document)
        return " ".join(main.text_content().split()) if main is not None else ""

    def test_pages_configuration_and_noupdate(self):
        """Páginas nativas, publicadas por URL, no indexadas, sin cabecera/pie
        del sitio, con oe_structure editable y xmlids noupdate."""
        guide, process = self._pages()
        for page, url, view in (
            (guide, GUIDE_URL, self.guide_view),
            (process, PROCESS_URL, self.process_view),
        ):
            with self.subTest(url=url):
                self.assertEqual(page.url, url)
                self.assertTrue(page.is_published)
                self.assertFalse(page.website_indexed, "La página no debe indexarse")
                self.assertFalse(page.header_visible)
                self.assertFalse(page.footer_visible)
                self.assertEqual(page.view_id.type, "qweb")
                self.assertIn("oe_structure", page.view_id.arch)
                self.assertIn("vnt-page--doc", page.view_id.arch)
                self.assertTrue(page.website_meta_title)
                self.assertTrue(page.website_meta_description)
        for xmlid in (
            "electrico_o_hibrido_page",
            "electrico_o_hibrido_page_record",
            "como_importamos_page",
            "como_importamos_page_record",
        ):
            data = self.env["ir.model.data"].search(
                [("module", "=", "website_vanteras"), ("name", "=", xmlid)], limit=1
            )
            self.assertTrue(data, "Falta el xmlid website_vanteras.%s" % xmlid)
            self.assertTrue(data.noupdate, "El xmlid %s debe ser noupdate" % xmlid)

    def test_rendered_noindex_and_brand_chrome(self):
        """Anónimo: 200, meta robots noindex, logo del sitio, marca y sin JS propio."""
        guide, process = self._pages()
        for url in (GUIDE_URL, PROCESS_URL):
            with self.subTest(url=url):
                document = self._doc(url)
                robots = document.xpath("//meta[@name='robots']/@content")
                self.assertTrue(any("noindex" in r for r in robots), "Falta meta noindex")
                logo = "/web/image/website/%s/logo" % self.website.id
                header_logos = document.xpath(
                    "//header[contains(concat(' ', normalize-space(@class), ' '), ' vnt-doc-head ')]//img/@src"
                )
                self.assertIn(logo, header_logos, "Falta el logo del sitio en la cabecera")
                self.assertIn("VANTERAS", self._main_text(document))
                # Sin JS dentro del contenido ni scripts de origen externo.
                scripts = document.xpath(
                    "//*[contains(concat(' ', normalize-space(@class), ' '), ' vnt-page--doc ')]//script"
                )
                self.assertFalse(scripts, "La página no debe incluir scripts propios")
                for src in document.xpath("//script/@src"):
                    self.assertFalse(
                        src.startswith(("http://", "https://")),
                        "Script externo no permitido: %s" % src,
                    )
        # La portada ya enlaza ambas páginas desde su navegación; siguen sin
        # indexar y ningún menú nativo del sitio las incluye.
        home = self._get("/")
        self.assertIn(GUIDE_URL, home)
        self.assertIn(PROCESS_URL, home)
        menus = self.env["website.menu"].search(
            [("page_id", "in", [guide.id, process.id])]
        )
        self.assertFalse(menus, "Las páginas no deben estar vinculadas desde menús")

    def test_pages_link_each_other_and_to_advisor(self):
        """Ambas se enlazan entre sí, a Inicio (/) y a la asesoría de la portada."""
        self._pages()
        guide = self._doc(GUIDE_URL)
        process = self._doc(PROCESS_URL)
        guide_links = guide.xpath("//a/@href")
        process_links = process.xpath("//a/@href")
        for links in (guide_links, process_links):
            self.assertIn("/", links)
            self.assertIn("/#vnt-contacto", links)
        self.assertIn(PROCESS_URL, guide_links)
        self.assertIn(GUIDE_URL, process_links)

    def test_guide_content(self):
        """Guía: tres tecnologías, ciudad, carga, viajes, ejemplos de uso."""
        self._pages()
        document = self._doc(GUIDE_URL)
        main = self._main(document)
        self.assertIsNotNone(main, "La guía debe tener un único contenedor .vnt-page--doc")
        text = self._main_text(document)
        self.assertEqual(self._text(main.xpath(".//h1")[0]), "¿Eléctrico, híbrido o enchufable?")
        self.assertIn("Eléctrico", text)
        self.assertIn("Híbrido convencional", text)
        self.assertIn("Híbrido enchufable", text)
        for label in ("En ciudad", "Carga", "En viajes", "Ejemplos de uso", "Cómo se carga",
                      "Antes de decidir"):
            self.assertIn(label, text, "Falta el apartado «%s» en la guía" % label)
        techs = main.xpath(
            ".//article[contains(concat(' ', normalize-space(@class), ' '), ' vnt-tech ')]"
        )
        self.assertEqual(len(techs), 3)
        uses = main.xpath(
            ".//li[contains(concat(' ', normalize-space(@class), ' '), ' vnt-use ')]"
        )
        self.assertGreaterEqual(len(uses), 4)
        self.assertNotIn("Logicargo", text)
        self.assertNotIn("testimonio", text.lower())

    def test_process_content(self):
        """Proceso: pasos China → Santa Cruz, costos, exclusiones, vigencia,
        responsabilidades, FAQ y quiénes somos sin datos inventados."""
        self._pages()
        document = self._doc(PROCESS_URL)
        main = self._main(document)
        self.assertIsNotNone(main, "El proceso debe tener un único contenedor .vnt-page--doc")
        text = self._main_text(document)
        self.assertIn("Cómo importamos tu vehículo", text)
        for step in ("Asesoría", "Búsqueda y propuesta", "Cotización por escrito",
                     "Compra al proveedor", "Logística internacional",
                     "Importación y despacho", "Llegada y entrega"):
            self.assertIn(step, text, "Falta el paso «%s»" % step)
        for block in ("Qué preguntar antes de pagar", "Costos", "incluido",
                      "Vigencia", "Responsabilidades a confirmar",
                      "Preguntas frecuentes", "Quiénes somos"):
            self.assertIn(block, text, "Falta el bloque «%s»" % block)
        faqs = main.xpath(
            ".//details[contains(concat(' ', normalize-space(@class), ' '), ' vnt-faq__item ')]"
        )
        self.assertGreaterEqual(len(faqs), 8)
        self.assertIn("Santa Cruz de la Sierra", text)
        self.assertNotIn("Logicargo", text)
        self.assertNotIn("testimonio", text.lower())

    def test_contact_comes_from_company(self):
        """El contacto de las páginas interiores sale de la compañía del sitio."""
        self._pages()
        guide, process = self._pages()
        self.company.write(
            {
                "phone": "+591 70000000",
                "email": "pruebas@example.com",
                "street": "Calle Prueba 123",
                "city": "Santa Cruz de la Sierra",
            }
        )
        for url in (GUIDE_URL, PROCESS_URL):
            with self.subTest(url=url):
                content = self._main_html(self._doc(url))
                self.assertIn("wa.me/59170000000", content)
                self.assertIn("tel:+591", content)
                self.assertIn("mailto:pruebas@example.com", content)
                self.assertIn("Calle Prueba 123", content)

    def test_address_ignores_trailing_period_and_comma(self):
        """Regresión: calle/clave con punto final no deben producir «.,» al unir
        los campos en las páginas interiores. Solo se recorta el punto/coma
        final de cada parte, sin cambiar los valores de res.company."""
        self._pages()
        self.company.write(
            {
                "street": "Av. Ficticia 1, Barrio Prueba.",
                "street2": "Calle 2 #999.",
                "city": "Ciudad Ficticia",
            }
        )
        parts = [
            p.strip().rstrip(".,")
            for p in [
                self.company.street,
                self.company.street2,
                self.company.city,
                self.company.state_id.name,
                self.company.country_id.name,
            ]
            if p
        ]
        expected = ", ".join([p for p in parts if p])
        self.assertIn("Av. Ficticia 1, Barrio Prueba, Calle 2 #999", expected)
        for url in (GUIDE_URL, PROCESS_URL):
            with self.subTest(url=url):
                document = self._doc(url)
                addresses = document.xpath(
                    "//address[contains(concat(' ', normalize-space(@class), ' '), "
                    "' vnt-foot__addr ') or contains(concat(' ', normalize-space(@class), ' '), "
                    "' vnt-about__addr ')]"
                )
                self.assertTrue(addresses, "Falta la dirección en %s" % url)
                for address in addresses:
                    rendered = " ".join(address.text_content().split())
                    self.assertNotIn(".,", rendered)
                    self.assertEqual(rendered, expected)
        self.assertEqual(self.company.street, "Av. Ficticia 1, Barrio Prueba.")
        self.assertEqual(self.company.street2, "Calle 2 #999.")

    def test_render_without_contact_data(self):
        """Sin teléfono, correo ni dirección no se generan enlaces vacíos."""
        self._pages()
        self.company.write(
            {
                "phone": False,
                "email": False,
                "street": False,
                "street2": False,
                "city": False,
                "zip": False,
                "state_id": False,
            }
        )
        for url in (GUIDE_URL, PROCESS_URL):
            with self.subTest(url=url):
                content = self._main_html(self._doc(url))
                self.assertNotIn("wa.me/", content)
                self.assertNotIn("tel:", content)
                self.assertNotIn("mailto:", content)

    def test_guide_is_editable_with_website_editor(self):
        """Ciclo real del editor en /electrico-o-hibrido: editar el h1, guardar,
        recargar en documento nuevo y conservar el resto del contenido. Todo en
        la transacción de prueba (rollback), sin tocar la página persistente."""
        self._pages()
        before = self._doc(GUIDE_URL)
        h1_before = self._text(before.xpath("//h1")[0])
        self.assertTrue(h1_before)
        lede_before = " ".join(before.xpath("string(//*[contains(@class, 'vnt-doc-lede')])").split())
        h2_before = " ".join(
            before.xpath("string(//*[@id='vnt-guia-compara-t'])").split()
        )
        self.assertTrue(lede_before and h2_before)
        generic_view = self.env.ref("website_vanteras.electrico_o_hibrido_page")
        generic_title_before = self._text(
            lxml_html.fromstring(generic_view.arch).xpath("//h1")[0]
        )
        login = "vanteras_c1_designer"
        new_test_user(
            self.env,
            login=login,
            groups="base.group_user,website.group_website_designer",
        )
        self.website.homepage_url = GUIDE_URL
        url = self.env["website"].get_client_action_url("/")
        self.browser_js(url, _js_doc(GUIDE_URL, EDITED_TITLE), login=login, timeout=120)

        self.env.invalidate_all()
        specific_views = self.env["ir.ui.view"].search(
            [("key", "=", generic_view.key), ("website_id", "=", self.website.id)]
        )
        self.assertEqual(len(specific_views), 1, "Debe quedar una única vista específica")
        self.assertIn(EDITED_TITLE, specific_views.arch)
        self.assertNotIn(EDITED_TITLE, generic_view.arch)
        self.assertEqual(
            self._text(lxml_html.fromstring(generic_view.arch).xpath("//h1")[0]),
            generic_title_before,
            "La plantilla genérica no debe cambiar al editar el sitio",
        )
        after = self._doc(GUIDE_URL)
        self.assertEqual(self._text(after.xpath("//h1")[0]), EDITED_TITLE)
        self.assertEqual(
            " ".join(after.xpath("string(//*[contains(@class, 'vnt-doc-lede')])").split()),
            lede_before,
        )
        self.assertEqual(
            " ".join(after.xpath("string(//*[@id='vnt-guia-compara-t'])").split()),
            h2_before,
        )
        self.assertEqual(
            len(after.xpath(
                "//article[contains(concat(' ', normalize-space(@class), ' '), ' vnt-tech ')]"
            )),
            3,
        )

    def test_guide_cost_of_use_section(self):
        """C10: sección breve de costo de uso, editable y sin formulario ni JS.

        Ancla, orden entre «Pregúntate esto primero» y el CTA, enlaces al
        apartado de importación existente, unidades kWh/100 km y L/100 km,
        suma del híbrido enchufable sobre la misma distancia, ficha A/B vacía
        y ausencia de cifras o promesas.
        """
        self._pages()
        document = self._doc(GUIDE_URL)
        main = self._main(document)
        self.assertIsNotNone(main, "La guía debe tener un único contenedor .vnt-page--doc")
        self.assertIn("oe_structure", main.get("class", "").split())
        self.assertIn('id="vnt-costo-uso"', self.guide_view.arch)
        sections = main.xpath("./section[@id='vnt-costo-uso']")
        self.assertEqual(len(sections), 1, "Debe existir una única sección #vnt-costo-uso")
        section = sections[0]
        classes = section.get("class", "").split()
        self.assertIn("vnt-doc-section", classes)
        self.assertNotIn("vnt-doc-section--soft", classes)
        self.assertEqual(section.get("aria-labelledby"), "vnt-costo-uso-t")
        title = section.xpath("./div/h2[@id='vnt-costo-uso-t']")
        self.assertEqual(len(title), 1)
        self.assertEqual(
            self._text(title[0]),
            "El costo de uso se compara con el mismo recorrido",
        )
        # Orden editorial: después de decidir y antes del CTA.
        order = []
        for node in main.xpath("./section"):
            node_classes = node.get("class", "").split()
            if node.get("id"):
                order.append(node.get("id"))
            elif "vnt-doc-cta" in node_classes:
                order.append("vnt-doc-cta")
        self.assertLess(order.index("vnt-guia-decidir"), order.index("vnt-costo-uso"))
        self.assertLess(order.index("vnt-costo-uso"), order.index("vnt-doc-cta"))
        # Enlaces al apartado de importación existente y a la asesoría.
        hrefs = section.xpath(".//a/@href")
        self.assertIn("/como-importamos#vnt-costos", hrefs)
        self.assertIn("/#vnt-contacto", hrefs)
        process = self._doc(PROCESS_URL)
        self.assertEqual(process.xpath("//*[@id='vnt-costos']/@id"), ["vnt-costos"])
        # Sin formulario, campos editables ni JavaScript.
        self.assertFalse(
            section.xpath(".//form | .//input | .//select | .//textarea | .//script | .//button"),
            "La ficha no debe tener formulario ni JS",
        )
        self.assertFalse(section.xpath(".//*[@onclick or @onchange or @onsubmit]"))
        # Contenido: unidades correctas, suma sin duplicar y sin cifras ni promesas.
        text = " ".join(section.text_content().split())
        self.assertIn("kWh/100 km", text)
        self.assertIn("L/100 km", text)
        self.assertIn("Híbrido enchufable", text)
        self.assertIn("sobre la misma distancia", text)
        self.assertIn("suma los resultados", text)
        self.assertIn("No sumes dos veces la distancia", text)
        lowered = text.lower()
        for promise in (
            "se paga solo",
            "siempre sale más barato",
            "cero mantenimiento",
            "ahorro asegurado",
            "reventa asegurada",
        ):
            self.assertNotIn(promise, lowered)
        self.assertNotIn("%", text)
        self.assertNotIn("$", text)
        self.assertEqual(set(re.findall(r"\d+(?:[.,]\d+)?", text)), {"100"})
        # Ficha A/B semántica, vacía y sin datos inventados.
        headers = [
            " ".join(th.text_content().split())
            for th in section.xpath(".//table//th[@scope='col']")
        ]
        self.assertEqual(headers, ["Concepto", "Vehículo A", "Vehículo B"])
        rows = section.xpath(".//table//tbody/tr")
        self.assertGreaterEqual(len(rows), 14)
        labels = [
            " ".join(row.xpath("./th[@scope='row']")[0].text_content().split())
            for row in rows
        ]
        for concept in (
            "Periodo",
            "Distancia del periodo",
            "Electricidad: consumo en kWh/100 km",
            "Combustible: consumo en L/100 km",
            "Mantenimiento del periodo",
            "Total de costos recurrentes del periodo",
            "Reventa estimada",
        ):
            self.assertTrue(
                any(concept in label for label in labels),
                "Falta el concepto «%s» en la ficha" % concept,
            )
        for row in rows:
            self.assertEqual(len(row.xpath("./th[@scope='row']")), 1)
            self.assertEqual(len(row.xpath("./td")), 2)
        for cell in section.xpath(".//table//tbody/td"):
            self.assertEqual(" ".join(cell.text_content().split()), "")

    def test_cost_of_use_migration_is_selective_idempotent_and_reversible(self):
        """Migración C10: inserta antes del CTA, conserva el resto y es reversible."""
        path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "migrations",
            "20.0.1.3.0",
            "post-costo-uso.py",
        )
        spec = importlib.util.spec_from_file_location("vnt_post_costo_uso", path)
        migration = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(migration)

        original = (
            "<div>\n"
            "  <p>Edición del cliente que debe conservarse.</p>\n"
            "  <t t-foreach=\"x in items\" t-as=\"x\">…</t>\n"
            + migration.ANCHOR
            + "\n"
            "    <p>CTA original</p>\n"
            "</section>\n"
        )
        migrated = migration._insert_section(original)
        self.assertIsNotNone(migrated)
        self.assertEqual(migrated.count('id="vnt-costo-uso"'), 1)
        self.assertIn("Edición del cliente que debe conservarse.", migrated)
        self.assertIn(migration.ANCHOR, migrated)
        self.assertIsNone(migration._insert_section(migrated), "Debe ser idempotente")
        self.assertEqual(migration._remove_section(migrated), original)
        self.assertIsNone(migration._insert_section("<div>sin ancla</div>"))
        self.assertIsNone(migration._insert_section(migration.ANCHOR * 2))
        self.assertIsNone(migration._remove_section("<div>sin sección</div>"))
