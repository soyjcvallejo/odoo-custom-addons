# Part of website_vanteras. See LICENSE file for full copyright and licensing details.

import json

from lxml import html as lxml_html

from odoo.tests import HttpCase, tagged
from odoo.tests.common import new_test_user
from odoo.tools.binary import BinaryBytes

# Texto ficticio de la prueba E9; el titular esperado se lee de la portada
# renderizada, no de un literal, para seguir valiendo si el cliente lo cambia.
EDITED_TITLE = "Titular E9 de prueba · ¿Eléctrico o híbrido?"

# Arnés JS común: captura errores y promesas rechazadas (ventana e iframes) y espera.
_JS_HARNESS = """
    const errors = [];
    const attach = (win) => {
        if (!win || win.__vntAttached) {
            return;
        }
        win.__vntAttached = true;
        win.addEventListener("error", (ev) => errors.push(String(
            ev.message || (ev.error && (ev.error.stack || ev.error.message)) ||
            "resource error"
        )), true);
        win.addEventListener("unhandledrejection", (ev) => {
            const r = ev.reason;
            errors.push(String(r && (r.stack || r.message) || r));
        });
    };
    attach(window);
    const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
    const waitFor = async (label, fn, timeout = 30000) => {
        const start = Date.now();
        while (Date.now() - start < timeout) {
            if (errors.length) {
                throw new Error("Errores capturados: " + JSON.stringify(errors));
            }
            try {
                const value = fn();
                if (value) {
                    return value;
                }
            } catch (e) {}
            await sleep(100);
        }
        throw new Error(
            `Timeout esperando ${label}. Errores: ${JSON.stringify(errors)}.` +
            ` Modal: ${(document.querySelector(".modal") || {}).innerText || ""}`
        );
    };
    const getIframeDoc = () => {
        for (const frame of document.querySelectorAll("iframe")) {
            try {
                const d = frame.contentDocument;
                if (d && d.body) {
                    attach(d.defaultView);
                    return d;
                }
            } catch (e) {}
        }
        return null;
    };
    const plainText = (el) => el ? el.textContent.replace(/\\u200b/g, "").trim() : "";
"""

# Sesión 1: abrir el editor, editar el titular real (h1 de .vnt-page) y guardar.
_JS_EDIT_SAVE = """
    (async () => {
        %(harness)s
        const EXPECTED_TITLE = %(expected)s;
        const NEW_TITLE = %(edited)s;
        const readyFrame = () => {
            const d = getIframeDoc();
            return d && d.body.getAttribute("is-ready") === "true" &&
                d.querySelector(".vnt-page") ? d : null;
        };
        await waitFor("iframe con .vnt-page y body[is-ready=true]", readyFrame);
        const initialTitle = await waitFor("titular inicial en .vnt-page h1", () => {
            const d = getIframeDoc();
            return plainText(d && d.querySelector(".vnt-page h1"));
        });
        if (initialTitle !== EXPECTED_TITLE) {
            throw new Error(`Titular inicial inesperado: ${initialTitle}`);
        }
        // Contenido real ajeno al titular que debe sobrevivir a la edición.
        const snapshot = (d) => {
            const img = d.querySelector(".vnt-hero__media img");
            return {
                flow: plainText(d.querySelector(".vnt-flow h2")),
                lede: plainText(d.querySelector(".vnt-lede")),
                hero: img ? img.getAttribute("src") : null,
            };
        };
        const before = snapshot(getIframeDoc());
        if (!before.flow || !before.lede || !before.hero) {
            throw new Error("Portada incompleta antes de editar: " + JSON.stringify(before));
        }
        (await waitFor(".o_edit_website_container button",
            () => document.querySelector(".o_edit_website_container button"))).click();
        await waitFor(".o_builder_sidebar_open",
            () => document.querySelector(".o_builder_sidebar_open"));
        const target = await waitFor("h1 editable dentro de .vnt-page", () => {
            const d = getIframeDoc();
            const h1 = d && d.querySelector(".vnt-page h1");
            // El ancestro editable más cercano del titular real debe ser
            // contenteditable="true" y estar en una vista ir.ui.view con id.
            const root = h1 && h1.closest("[contenteditable]");
            const viewEl = h1 && h1.closest('[data-oe-model="ir.ui.view"]');
            if (!h1 || root.getAttribute("contenteditable") !== "true" ||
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
            throw new Error("execCommand('insertText') devolvió false en .vnt-page h1");
        }
        await waitFor("h1 con el texto nuevo en el iframe", () => {
            const d = getIframeDoc();
            return plainText(d && d.querySelector(".vnt-page h1")) === NEW_TITLE;
        });
        (await waitFor("botón Guardar del editor",
            () => document.querySelector('button[data-action="save"]'))).click();
        await waitFor("cierre del editor tras Guardar", () =>
            !document.querySelector(".o_builder_sidebar_open") &&
            !document.querySelector('button[data-action="save"]'));
        await waitFor("iframe recargado con el texto nuevo", () => {
            const d = readyFrame();
            return d && plainText(d.querySelector(".vnt-page h1")) === NEW_TITLE ? d : null;
        });
        console.log(`vnt-e9 · edición guardada: ${initialTitle} -> ${NEW_TITLE}` +
            ` (${target.root.tagName}#${target.root.id}` +
            ` en ir.ui.view:${target.viewEl.getAttribute("data-oe-id")})`);

        // Recarga: documento nuevo de /vanteras pedido al servidor (sin estado
        // del editor) dentro de un iframe nuevo con marca de tiempo.
        const reloadFrame = document.createElement("iframe");
        reloadFrame.id = "vnt-e9-reload";
        reloadFrame.style.cssText =
            "position:absolute;left:-9999px;top:0;width:1024px;height:768px;";
        reloadFrame.src = "/vanteras?e9_reload=" + Date.now();
        document.body.appendChild(reloadFrame);
        const reloadDoc = await waitFor("titular nuevo en /vanteras recargada", () => {
            const rd = reloadFrame.contentDocument;
            if (!rd || !rd.body) {
                return null;
            }
            attach(rd.defaultView);
            return rd.body.getAttribute("is-ready") === "true" &&
                plainText(rd.querySelector(".vnt-page h1")) === NEW_TITLE ? rd : null;
        });
        if (initialTitle !== NEW_TITLE && !NEW_TITLE.includes(initialTitle) &&
                reloadDoc.body.innerText.includes(initialTitle)) {
            throw new Error("El titular anterior sigue visible tras recargar");
        }
        // El texto real y la foto se conservan tras guardar y recargar.
        const after = snapshot(reloadDoc);
        if (JSON.stringify(after) !== JSON.stringify(before)) {
            throw new Error("Contenido de la portada alterado tras recargar: " +
                JSON.stringify({before, after}));
        }
        console.log("test successful");
    })()
"""


def _js(template, expected_title):
    return template % {
        "harness": _JS_HARNESS,
        "expected": json.dumps(expected_title),
        "edited": json.dumps(EDITED_TITLE),
    }


@tagged("post_install", "-at_install")
class TestWebsiteVanteras(HttpCase):
    """Comprueba la página /vanteras: configuración, render y datos de compañía.

    Los datos de contacto usados aquí son ficticios y viven solo en la
    transacción de prueba.
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.page = cls.env.ref("website_vanteras.vanteras_page_record")
        cls.website = cls.page.website_id or cls.env["website"].search([], limit=1)
        cls.company = cls.website.company_id or cls.env.company
        cls.view_xmlid = cls.env["ir.model.data"].search(
            [
                ("module", "=", "website_vanteras"),
                ("name", "=", "vanteras_page"),
            ],
            limit=1,
        )

    def _without_hero_image(self):
        """Fixture: sin foto de portada configurada."""
        self.website.write(
            {
                "vanteras_hero_image": False,
                "vanteras_hero_image_alt": False,
            }
        )

    @staticmethod
    def _title_of(document):
        """Texto del titular (h1#vnt-titulo) de un HTML/arch o elemento lxml."""
        if isinstance(document, str):
            document = lxml_html.fromstring(document)
        return document.xpath("string(//h1[@id='vnt-titulo'])").strip()

    def _render_page(self):
        response = self.url_open("/vanteras")
        self.assertEqual(response.status_code, 200)
        document = lxml_html.fromstring(response.text)
        nodes = document.xpath(
            "//*[contains(concat(' ', normalize-space(@class), ' '), ' vnt-page ')]"
        )
        self.assertEqual(len(nodes), 1, "La página debe tener un único contenedor .vnt-page")
        return lxml_html.tostring(nodes[0], encoding="unicode")

    def test_page_configuration(self):
        """La página es nativa, publicada, con url propia y sin cabecera/pie."""
        self.assertEqual(self.page.url, "/vanteras")
        self.assertTrue(self.page.is_published)
        self.assertFalse(self.page.header_visible)
        self.assertFalse(self.page.footer_visible)
        self.assertEqual(self.page.view_id.type, "qweb")
        self.assertIn("vnt-page", self.page.view_id.arch)
        self.assertTrue(self.page.website_indexed)

    def test_page_data_is_noupdate(self):
        """El archivo de vista/página lleva noupdate para conservar ediciones."""
        self.assertTrue(self.view_xmlid, "Falta el xmlid website_vanteras.vanteras_page")
        self.assertTrue(self.view_xmlid.noupdate)
        page_xmlid = self.env["ir.model.data"].search(
            [
                ("module", "=", "website_vanteras"),
                ("name", "=", "vanteras_page_record"),
            ],
            limit=1,
        )
        self.assertTrue(page_xmlid, "Falta el xmlid website_vanteras.vanteras_page_record")
        self.assertTrue(page_xmlid.noupdate)

    def test_page_renders_with_company_contact(self):
        """El contacto sale de la compañía y el logo del sitio, no del repo."""
        self._without_hero_image()
        self.company.write(
            {
                "phone": "+591 70000000",
                "email": "pruebas@example.com",
                "street": "Calle Prueba 123",
                "city": "Santa Cruz de la Sierra",
            }
        )
        content = self._render_page()
        self.assertIn("¿Eléctrico o híbrido para tu día a día?", content)
        self.assertIn("Tu vehículo se importa bajo pedido.", content)
        self.assertIn("wa.me/59170000000", content)
        self.assertIn("tel:+59170000000", content)
        self.assertIn("mailto:pruebas@example.com", content)
        self.assertIn("Calle Prueba 123", content)
        self.assertIn("/web/image/website/%s/logo" % self.website.id, content)
        # Sin foto configurada se sirve el marcador de posición de Odoo.
        self.assertIn("/web/static/img/placeholder.png", content)

    def test_header_navigation_links(self):
        """Cabecera de portada: logo a inicio con nombre accesible, destinos
        aprobados (guía, proceso, nosotros, contacto), WhatsApp destacado con
        mensaje contextual, sin JS y conservando anclas y acción principal."""
        self._without_hero_image()
        self.company.write({"phone": "+591 70000000"})
        content = self._render_page()
        document = lxml_html.fromstring(content)
        headers = document.xpath(
            "//header[contains(concat(' ', normalize-space(@class), ' '), ' vnt-head ')]"
        )
        self.assertEqual(len(headers), 1, "La portada debe tener una única cabecera .vnt-head")
        header = headers[0]
        brands = header.xpath(
            "./a[contains(concat(' ', normalize-space(@class), ' '), ' vnt-brand ')]"
        )
        self.assertEqual(len(brands), 1)
        self.assertEqual(brands[0].get("href"), "/")
        self.assertIn("Inicio", brands[0].get("aria-label", ""))
        navs = header.xpath(
            "./nav[contains(concat(' ', normalize-space(@class), ' '), ' vnt-nav ')]"
        )
        self.assertEqual(len(navs), 1, "Falta la navegación .vnt-nav en la cabecera")
        self.assertEqual(navs[0].get("aria-label"), "Navegación principal")
        links = [
            (" ".join(a.text_content().split()), a.get("href"))
            for a in navs[0].xpath("./a[not(contains(@class, 'vnt-nav__wa'))]")
        ]
        self.assertEqual(
            links,
            [
                ("Guía de compra", "/electrico-o-hibrido"),
                ("Cómo importamos", "/como-importamos"),
                ("Nosotros", "/nosotros"),
                ("Contacto", "/contacto"),
            ],
        )
        wa_links = navs[0].xpath("./a[contains(@class, 'vnt-nav__wa')]")
        self.assertEqual(len(wa_links), 1)
        self.assertTrue(wa_links[0].get("href", "").startswith(
            "https://wa.me/59170000000?text="
        ))
        # WhatsApp como acción principal y anclas reales del proceso y del pie.
        self.assertIn("wa.me/59170000000", content)
        self.assertEqual(document.xpath("//*[@id='vnt-importacion']/@id"), ["vnt-importacion"])
        self.assertEqual(document.xpath("//*[@id='vnt-contacto']/@id"), ["vnt-contacto"])
        self.assertEqual(document.xpath("//*[@id='vnt-titulo']/@id"), ["vnt-titulo"])
        self.assertEqual(
            document.xpath(
                "//a[contains(concat(' ', normalize-space(@class), ' '), "
                "' vnt-btn--primary ')]/@href"
            ),
            ["https://wa.me/59170000000"],
        )
        # Sin JavaScript dentro de la portada.
        self.assertEqual(document.xpath("//*[self::script]"), [])

    def test_address_ignores_trailing_period_and_comma(self):
        """Regresión: calle/clave con punto final no deben producir «.,» al unir
        los campos. Solo se recorta el punto/coma final de cada parte; el punto
        interno (p. ej. «Av.») se conserva y no se modifica res.company."""
        self._without_hero_image()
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
        document = lxml_html.fromstring(self._render_page())
        addresses = document.xpath(
            "//address[contains(concat(' ', normalize-space(@class), ' '), ' vnt-foot__addr ')]"
        )
        self.assertEqual(len(addresses), 1, "Falta la dirección del pie de portada")
        rendered = " ".join(addresses[0].text_content().split())
        self.assertNotIn(".,", rendered)
        self.assertEqual(rendered, expected)
        # Los valores originales de la compañía no se alteran.
        self.assertEqual(self.company.street, "Av. Ficticia 1, Barrio Prueba.")
        self.assertEqual(self.company.street2, "Calle 2 #999.")

    def test_page_renders_without_contact_data(self):
        """Sin teléfono, correo ni dirección la página renderiza sin enlaces vacíos."""
        self._without_hero_image()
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
        content = self._render_page()
        self.assertIn("¿Eléctrico o híbrido para tu día a día?", content)
        self.assertNotIn("wa.me/", content)
        self.assertNotIn("tel:", content)
        self.assertNotIn("mailto:", content)

    def test_hero_image_from_website_field(self):
        """La foto de portada es un campo binario del sitio, servido por /web/image."""
        self.website.vanteras_hero_image = BinaryBytes(b"fake-image-bytes")
        content = self._render_page()
        self.assertIn(
            "/web/image/website/%s/vanteras_hero_image" % self.website.id, content
        )
        self.assertNotIn("/web/static/img/placeholder.png", content)

    def test_page_can_be_homepage(self):
        """El sitio puede usar /vanteras como página de inicio."""
        self.website.write({"homepage_url": "/vanteras"})
        self.assertEqual(self.website.homepage_url, "/vanteras")
        self.website.write({"homepage_url": "/"})

    def test_open_editor(self):
        """Ciclo del editor web en /vanteras con un diseñador ficticio:
        abrir → Editar → modificar el texto del h1 de .vnt-page → Guardar →
        recargar en un documento nuevo → comprobar persistencia; sin errores JS
        ni promesas rechazadas.

        El titular actual se lee de la portada renderizada (no hay literal fijo),
        para que la prueba siga valiendo si el cliente cambia el texto. Todo
        ocurre en la transacción de prueba (se revierte al terminar), por lo que
        no se modifica la portada persistente.
        """
        before_doc = lxml_html.fromstring(self._render_page())
        current_title = self._title_of(before_doc)
        self.assertTrue(current_title, "La portada debe renderizar un h1#vnt-titulo con texto")
        flow_before = before_doc.xpath("string(//h2[@id='vnt-flow'])")
        hero_before = before_doc.xpath("//*[contains(@class, 'vnt-hero__media')]//img/@src")
        self.assertTrue(flow_before and hero_before, "Faltan textos o foto en la portada")
        generic_view = self.env.ref("website_vanteras.vanteras_page")
        generic_title = self._title_of(generic_view.arch)
        self.assertTrue(generic_title, "La plantilla genérica debe tener titular propio")

        login = "vanteras_designer"
        new_test_user(
            self.env,
            login=login,
            groups="base.group_user,website.group_website_designer",
        )
        self.website.homepage_url = "/vanteras"
        url = self.env["website"].get_client_action_url("/")

        # 1) Editar el titular, guardar y recargar /vanteras en un documento
        #    nuevo (iframe nuevo) dentro de la misma sesión del navegador.
        self.browser_js(url, _js(_JS_EDIT_SAVE, current_title), login=login, timeout=120)

        # 2) Persistencia en el servidor dentro de la transacción de prueba:
        #    Guardar crea una copia de la vista específica del sitio (COW) con el
        #    texto editado; la plantilla genérica del módulo no se altera.
        self.env.invalidate_all()
        specific_views = self.env["ir.ui.view"].search(
            [
                ("key", "=", generic_view.key),
                ("website_id", "=", self.website.id),
            ]
        )
        self.assertEqual(
            len(specific_views),
            1,
            "Guardar debió dejar una única vista específica del sitio",
        )
        self.assertIn(EDITED_TITLE, specific_views.arch)
        if current_title not in EDITED_TITLE:
            self.assertNotIn(current_title, specific_views.arch)
        self.assertNotIn(EDITED_TITLE, generic_view.arch)
        self.assertEqual(
            self._title_of(generic_view.arch),
            generic_title,
            "La plantilla genérica no debe cambiar al editar el sitio",
        )

        # 3) Comprobación HTTP: /vanteras sirve el texto nuevo y conserva el
        #    resto del texto real y la foto de la portada.
        rendered = self._render_page()
        after_doc = lxml_html.fromstring(rendered)
        self.assertEqual(self._title_of(after_doc), EDITED_TITLE)
        self.assertEqual(after_doc.xpath("string(//h2[@id='vnt-flow'])"), flow_before)
        self.assertEqual(
            after_doc.xpath("//*[contains(@class, 'vnt-hero__media')]//img/@src"),
            hero_before,
        )
        if current_title not in EDITED_TITLE:
            self.assertNotIn(current_title, rendered)
