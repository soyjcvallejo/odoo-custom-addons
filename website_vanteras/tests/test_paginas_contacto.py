# Part of website_vanteras. See LICENSE file for full copyright and licensing details.

"""Pruebas de las páginas editables /nosotros y /contacto.

Cubren configuración nativa y noupdate, render anónimo sin indexar, contenido
editorial basado en hechos documentados, contacto dinámico de la compañía,
WhatsApp contextual prellenado sin envío automático, ausencia de formularios,
trackers y muestra DEMO, edición real con el editor web y lectura móvil sin
desbordamiento. Datos de contacto ficticios solo en la transacción de prueba.
"""

import json
from urllib.parse import parse_qs, unquote_plus, urlsplit

from lxml import html as lxml_html

from odoo.tests import HttpCase, tagged
from odoo.tests.common import new_test_user

from .test_navegacion_cinco_paginas import _VanterasWebsiteFixtureMixin
from .test_website_vanteras import _JS_HARNESS

NOSOTROS_URL = "/nosotros"
CONTACTO_URL = "/contacto"
NOSOTROS_H1 = "Importamos vehículos de origen chino bajo pedido"
CONTACTO_H1 = "Contacto"
NOSOTROS_WA_TEXT = "Hola, quiero conocer más sobre Vanteras Motors."
CONTACTO_WA_TEXT = "Hola, quiero hacer una consulta a Vanteras Motors."
EDITED_TITLE = "Titular de prueba · Página editable"

_JS_EDIT_PAGE = """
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
        const initialTitle = await waitFor("titular de la página", () => {
            const d = getIframeDoc();
            return plainText(d && d.querySelector(".vnt-page--doc h1"));
        });
        const snapshot = (d) => ({
            lede: plainText(d.querySelector(".vnt-doc-lede")),
            sections: d.querySelectorAll(".vnt-page--doc .vnt-doc-section").length,
            foot: plainText(d.querySelector(".vnt-foot__tag")),
        });
        const before = snapshot(getIframeDoc());
        if (!before.lede || !before.sections || !before.foot) {
            throw new Error("Página incompleta antes de editar: " + JSON.stringify(before));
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
            throw new Error("execCommand('insertText') devolvió false en el h1");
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
        console.log(`vnt-12 · edición guardada: ${initialTitle} -> ${NEW_TITLE}` +
            ` (${target.root.tagName}#${target.root.id}` +
            ` en ir.ui.view:${target.viewEl.getAttribute("data-oe-id")})`);

        const reloadFrame = document.createElement("iframe");
        reloadFrame.id = "vnt-12-reload";
        reloadFrame.style.cssText =
            "position:absolute;left:-9999px;top:0;width:1024px;height:768px;";
        reloadFrame.src = PAGE + "?vnt12_reload=" + Date.now();
        document.body.appendChild(reloadFrame);
        const reloadDoc = await waitFor("titular nuevo en la página recargada", () => {
            const rd = reloadFrame.contentDocument;
            if (!rd || !rd.body) {
                return null;
            }
            attach(rd.defaultView);
            return rd.body.getAttribute("is-ready") === "true" &&
                plainText(rd.querySelector(".vnt-page--doc h1")) === NEW_TITLE ? rd : null;
        });
        const after = snapshot(reloadDoc);
        if (JSON.stringify(after) !== JSON.stringify(before)) {
            throw new Error("Contenido alterado tras recargar: " +
                JSON.stringify({before, after}));
        }
        console.log("test successful");
    })()
"""

_JS_MOBILE = """
    (async function () {
        const errors = [];
        window.addEventListener("error", (ev) => errors.push(String(
            ev.message || (ev.error && (ev.error.stack || ev.error.message)) || "error"
        )), true);
        const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
        const waitFor = async (label, fn, timeout = 15000) => {
            const t0 = Date.now();
            while (Date.now() - t0 < timeout) {
                if (fn()) { return true; }
                await sleep(100);
            }
            throw new Error("Timeout esperando " + label);
        };
        await waitFor("página editable", () => document.querySelector(".vnt-page--doc"));
        const vw = window.innerWidth;
        if (document.documentElement.scrollWidth > vw + 1) {
            console.error("Desbordamiento horizontal: " +
                document.documentElement.scrollWidth + " > " + vw);
            return;
        }
        const root = document.querySelector(".vnt-page--doc");
        const rootRect = root.getBoundingClientRect();
        if (rootRect.width <= 0 || rootRect.right > vw + 1) {
            console.error("Contenedor fuera de pantalla: " + rootRect.right + " > " + vw);
            return;
        }
        const logo = document.querySelector(".vnt-doc-head .vnt-brand img");
        const nav = document.querySelector(".vnt-doc-head .vnt-doc-nav");
        if (!logo || !nav) {
            console.error("Falta logo o navegación en móvil");
            return;
        }
        const logoRect = logo.getBoundingClientRect();
        if (logoRect.width <= 0 || logoRect.left < 0 || logoRect.right > vw + 1) {
            console.error("Logo fuera de pantalla en móvil");
            return;
        }
        const navLinks = Array.from(nav.querySelectorAll("a"));
        if (!navLinks.length) {
            console.error("Navegación móvil vacía");
            return;
        }
        for (const link of navLinks) {
            const rect = link.getBoundingClientRect();
            if (rect.width <= 0 || rect.height < 36 ||
                    rect.left < -1 || rect.right > vw + 1) {
                console.error("Enlace de navegación fuera de pantalla o muy pequeño: " +
                    link.textContent.trim());
                return;
            }
        }
        const cta = document.querySelector(".vnt-doc-hero .vnt-btn");
        if (!cta) {
            console.error("Falta acción principal");
            return;
        }
        const ctaRect = cta.getBoundingClientRect();
        if (ctaRect.width <= 0 || ctaRect.height < 40 ||
                ctaRect.left < -1 || ctaRect.right > vw + 1) {
            console.error("Acción principal fuera de pantalla o muy pequeña");
            return;
        }
        const cards = document.querySelectorAll(".vnt-contact-card");
        for (const card of cards) {
            const rect = card.getBoundingClientRect();
            if (rect.width <= 0 || rect.left < -1 || rect.right > vw + 1) {
                console.error("Tarjeta de contacto fuera de pantalla en móvil");
                return;
            }
        }
        if (errors.length) {
            console.error("Errores JS: " + JSON.stringify(errors));
            return;
        }
        console.log("test successful");
    })()
"""


def _js_edit(url, expected_title):
    return _JS_EDIT_PAGE % {
        "harness": _JS_HARNESS,
        "url": json.dumps(url),
        "edited": json.dumps(expected_title),
    }


@tagged("post_install", "-at_install")
class TestWebsiteVanterasPaginasContacto(
    _VanterasWebsiteFixtureMixin, HttpCase
):
    """Páginas /nosotros y /contacto (bloque 12)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.website = cls.env["website"].search([], limit=1)
        cls.company = cls.website.company_id or cls.env.company
        cls.nosotros = cls.env.ref(
            "website_vanteras.nosotros_page_record", raise_if_not_found=False
        )
        cls.contacto = cls.env.ref(
            "website_vanteras.contacto_page_record", raise_if_not_found=False
        )
        cls.nosotros_view = cls.env.ref(
            "website_vanteras.nosotros_page", raise_if_not_found=False
        )
        cls.contacto_view = cls.env.ref(
            "website_vanteras.contacto_page", raise_if_not_found=False
        )

    def _pages(self):
        self.assertTrue(self.nosotros, "Falta website_vanteras.nosotros_page_record")
        self.assertTrue(self.contacto, "Falta website_vanteras.contacto_page_record")
        self.assertTrue(self.nosotros_view, "Falta website_vanteras.nosotros_page")
        self.assertTrue(self.contacto_view, "Falta website_vanteras.contacto_page")
        return self.nosotros, self.contacto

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
        nosotros, contacto = self._pages()
        for page, url, view in (
            (nosotros, NOSOTROS_URL, self.nosotros_view),
            (contacto, CONTACTO_URL, self.contacto_view),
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
            "nosotros_page",
            "nosotros_page_record",
            "contacto_page",
            "contacto_page_record",
        ):
            data = self.env["ir.model.data"].search(
                [("module", "=", "website_vanteras"), ("name", "=", xmlid)], limit=1
            )
            self.assertTrue(data, "Falta el xmlid website_vanteras.%s" % xmlid)
            self.assertTrue(data.noupdate, "El xmlid %s debe ser noupdate" % xmlid)

    def test_rendered_noindex_and_brand_chrome(self):
        """Anónimo: 200, meta robots noindex, logo del sitio, marca y sin JS propio."""
        self._pages()
        for url in (NOSOTROS_URL, CONTACTO_URL):
            with self.subTest(url=url):
                document = self._doc(url)
                robots = document.xpath("//meta[@name='robots']/@content")
                self.assertTrue(any("noindex" in r for r in robots), "Falta meta noindex")
                logo = "/web/image/website/%s/logo" % self.website.id
                header_logos = document.xpath(
                    "//header[contains(concat(' ', normalize-space(@class), ' '), "
                    "' vnt-doc-head ')]//img/@src"
                )
                self.assertIn(logo, header_logos, "Falta el logo del sitio en la cabecera")
                self.assertIn("VANTERAS", self._main_text(document))
                scripts = document.xpath(
                    "//*[contains(concat(' ', normalize-space(@class), ' '), "
                    "' vnt-page--doc ')]//script"
                )
                self.assertFalse(scripts, "La página no debe incluir scripts propios")
                for src in document.xpath("//script/@src"):
                    self.assertFalse(
                        src.startswith(("http://", "https://")),
                        "Script externo no permitido: %s" % src,
                    )
        menus = self.env["website.menu"].search(
            [("page_id", "in", [self.nosotros.id, self.contacto.id])]
        )
        self.assertFalse(menus, "Las páginas nuevas no deben estar vinculadas desde menús")

    def test_nosotros_content(self):
        """Nosotros: hechos documentados, sin promesas ni testimonios inventados."""
        self._pages()
        document = self._doc(NOSOTROS_URL)
        main = self._main(document)
        self.assertIsNotNone(main, "Debe existir un único contenedor .vnt-page--doc")
        self.assertEqual(self._text(main.xpath(".//h1")[0]), NOSOTROS_H1)
        text = self._main_text(document)
        for expected in (
            "bajo pedido",
            "origen chino",
            "Santa Cruz de la Sierra",
            "city cars, sedanes y SUV",
            "recorridos",
            "opciones de carga",
            "compra, la logística, la importación y la entrega",
            "cotización",
            "vigencia",
            "Qué hacemos",
            "Cómo trabajamos",
            "Contacto",
        ):
            self.assertIn(expected, text, "Falta «%s» en /nosotros" % expected)
        for forbidden in (
            "Logicargo",
            "testimonio",
            "DEMO",
            "financiamiento",
            "garantía",
            "taller",
            "showroom",
            "stock",
            "entrega inmediata",
            "ahorro",
            "años de experiencia",
            "fecha garantizada",
        ):
            self.assertNotIn(forbidden, text, "No debe aparecer «%s» en /nosotros" % forbidden)

    def test_contacto_content_no_form_trackers_or_demo(self):
        """Contacto: canales dinámicos, WhatsApp prellenado no automático, sin
        formulario, trackers, iframes ni muestra DEMO; Maps no inventado."""
        self._pages()
        document = self._doc(CONTACTO_URL)
        main = self._main(document)
        self.assertIsNotNone(main, "Debe existir un único contenedor .vnt-page--doc")
        self.assertEqual(self._text(main.xpath(".//h1")[0]), CONTACTO_H1)
        text = self._main_text(document)
        for expected in (
            "Canales de atención",
            "WhatsApp",
            "Teléfono",
            "Correo",
            "Dirección",
            "no envía",
            "revisarlo",
        ):
            self.assertIn(expected, text, "Falta «%s» en /contacto" % expected)
        html = self._main_html(document)
        self.assertFalse(
            main.xpath(".//form | .//input | .//select | .//textarea | "
                       ".//script | .//button | .//iframe"),
            "Contacto no debe tener formulario, botones, scripts ni iframes",
        )
        self.assertFalse(main.xpath(".//*[@onclick or @onchange or @onsubmit]"))
        for tracker in (
            "googletagmanager",
            "google-analytics",
            "gtag(",
            "facebook.net",
            "fbq(",
            "doubleclick",
            "hotjar",
            "DEMO",
            "Logicargo",
        ):
            self.assertNotIn(tracker, html)
        # No hay enlace Maps verificado: no se inventa ni se muestra.
        self.assertNotIn("maps.", html.lower())
        self.assertNotIn("google.com/maps", html.lower())
        self.assertNotIn("maps.app", html.lower())

    def test_whatsapp_contextual_prefill_without_auto_send(self):
        """Cada página abre WhatsApp con un texto propio, codificado y editable."""
        nosotros = self._main(self._doc(NOSOTROS_URL))
        contacto = self._main(self._doc(CONTACTO_URL))
        for main, expected_text in (
            (nosotros, NOSOTROS_WA_TEXT),
            (contacto, CONTACTO_WA_TEXT),
        ):
            links = main.xpath(
                ".//a[starts-with(@href, 'https://wa.me/') and contains(@href, '?text=')]"
            )
            self.assertTrue(links, "Debe haber al menos un enlace WhatsApp prellenado")
            for link in links:
                href = link.get("href")
                parts = urlsplit(href)
                self.assertEqual(parts.netloc, "wa.me")
                self.assertEqual(parts.path, "/59170000000")
                query = parse_qs(parts.query)
                self.assertIn("text", query, "El enlace debe llevar mensaje prellenado")
                self.assertEqual(unquote_plus(query["text"][0]), expected_text)
                self.assertEqual(link.get("target"), "_blank",
                                 "WhatsApp debe abrir en otra pestaña")
                self.assertIn("noopener", (link.get("rel") or ""))
        self.assertNotEqual(
            nosotros.xpath("string(.//a[starts-with(@href, 'https://wa.me/')]/@href)"),
            contacto.xpath("string(.//a[starts-with(@href, 'https://wa.me/')]/@href)"),
            "El mensaje debe ser contextual por página",
        )

    def test_contact_comes_from_company(self):
        """WhatsApp, teléfono, correo y dirección salen de la compañía del sitio."""
        self._pages()
        for url in (NOSOTROS_URL, CONTACTO_URL):
            with self.subTest(url=url):
                content = self._main_html(self._doc(url))
                self.assertIn("wa.me/59170000000", content)
                self.assertIn("tel:+591", content)
                self.assertIn("mailto:pruebas@example.com", content)
                self.assertIn("Calle Prueba 123", content)

    def test_address_ignores_trailing_period_and_comma(self):
        """Regresión: dirección limpia, sin «.,», sin alterar res.company."""
        self._pages()
        self.company.write({
            "street": "Av. Ficticia 1, Barrio Prueba.",
            "street2": "Calle 2 #999.",
            "city": "Ciudad Ficticia",
        })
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
        for url in (NOSOTROS_URL, CONTACTO_URL):
            with self.subTest(url=url):
                document = self._doc(url)
                addresses = document.xpath(
                    "//address[contains(concat(' ', normalize-space(@class), ' '), "
                    "' vnt-contact-address ') or contains(concat(' ', "
                    "normalize-space(@class), ' '), ' vnt-about__addr ')]"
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
        self.company.write({
            "phone": False,
            "email": False,
            "street": False,
            "street2": False,
            "city": False,
            "zip": False,
            "state_id": False,
        })
        for url in (NOSOTROS_URL, CONTACTO_URL):
            with self.subTest(url=url):
                document = self._doc(url)
                content = self._main_html(document)
                self.assertNotIn("wa.me/", content)
                self.assertNotIn("tel:", content)
                self.assertNotIn("mailto:", content)
                self.assertFalse(
                    document.xpath(
                        "//address[contains(concat(' ', normalize-space(@class), ' '), "
                        "' vnt-contact-address ') or contains(concat(' ', "
                        "normalize-space(@class), ' '), ' vnt-about__addr ')]"
                    ),
                    "No debe renderizarse una dirección vacía",
                )

    def test_legacy_contactus_and_home_anchor_unchanged(self):
        """/contactus con rewrite transaccional y #vnt-contacto en /vanteras y
        en / cuando homepage_url se configura a /vanteras; se restaura."""
        with self._contactus_rewrite():
            response = self.url_open("/contactus", allow_redirects=False)
            self.assertEqual(response.status_code, 302)
            self.assertIn("/#vnt-contacto", response.headers.get("Location", ""))
        home = self._get("/vanteras")
        self.assertIn('id="vnt-contacto"', home)
        homepage_before = self.website.homepage_url
        with self._website_config(homepage_url="/vanteras"):
            root = self._get("/")
            self.assertIn('id="vnt-contacto"', root)
        self.assertEqual(self.website.homepage_url, homepage_before)

    def _assert_editable(self, page_url, login, expected_title=EDITED_TITLE):
        before = self._doc(page_url)
        h1_before = self._text(before.xpath("//h1")[0])
        self.assertTrue(h1_before)
        lang_code = self.website.default_lang_id.code
        generic_view = self.env.ref(
            "website_vanteras.nosotros_page"
            if page_url == NOSOTROS_URL
            else "website_vanteras.contacto_page"
        ).with_context(lang=lang_code)
        generic_title_before = self._text(
            lxml_html.fromstring(generic_view.arch).xpath("//h1")[0]
        )
        new_test_user(
            self.env,
            login=login,
            groups="base.group_user,website.group_website_designer",
        )
        url = self.env["website"].get_client_action_url(page_url)
        self.browser_js(url, _js_edit(page_url, expected_title), login=login, timeout=120)

        self.env.invalidate_all()
        specific_views = self.env["ir.ui.view"].with_context(lang=lang_code).search(
            [("key", "=", generic_view.key), ("website_id", "=", self.website.id)]
        )
        self.assertEqual(len(specific_views), 1, "Debe quedar una única vista específica")
        self.assertIn(expected_title, specific_views.arch)
        self.assertNotIn(expected_title, generic_view.arch)
        self.assertEqual(
            self._text(lxml_html.fromstring(generic_view.arch).xpath("//h1")[0]),
            generic_title_before,
            "La plantilla genérica no debe cambiar al editar el sitio",
        )
        after = self._doc(page_url)
        self.assertEqual(self._text(after.xpath("//h1")[0]), expected_title)

    def test_nosotros_is_editable_with_website_editor(self):
        """Ciclo real del editor en /nosotros: editar, guardar y recargar."""
        self._pages()
        self._assert_editable(NOSOTROS_URL, "vanteras_nosotros_designer")

    def test_contacto_is_editable_with_website_editor(self):
        """Ciclo real del editor en /contacto: editar, guardar y recargar."""
        self._pages()
        self._assert_editable(CONTACTO_URL, "vanteras_contacto_designer")

    def test_mobile_layout_no_overflow(self):
        """Lectura móvil (390×844, táctil): sin desbordamiento, logo, nav y
        acciones visibles en ambas páginas; sin errores JS ni servicios externos."""
        self._pages()
        original_size = self.browser_size
        original_touch = self.touch_enabled
        try:
            self.browser_size = "390x844"
            self.touch_enabled = True
            for url in (NOSOTROS_URL, CONTACTO_URL):
                with self.subTest(url=url):
                    ready = (
                        "document.readyState === 'complete' && "
                        "!!document.querySelector('.vnt-page--doc')"
                    )
                    self.browser_js(
                        url, _JS_MOBILE, ready=ready, login=None, timeout=120
                    )
        finally:
            self.browser_size = original_size
            self.touch_enabled = original_touch
