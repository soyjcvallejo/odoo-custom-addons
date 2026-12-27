# Part of website_vanteras. See LICENSE file for full copyright and licensing details.
"""Pruebas del bloque 12 · navegación integrada de las cinco páginas editables.

Cubren: navegación común en portada, guía, proceso, nosotros y contacto;
logo como Inicio con nombre accesible; destinos aprobados y ausencia de
enlaces a Vehículos, /asesoria, tienda o páginas sin contenido; WhatsApp
destacado con mensaje contextual y datos dinámicos de la compañía; anclas
heredadas, rewrite de /contactus en transacción, noindex de páginas
interiores y tienda restringida solo si website_sale está instalado; migración
idempotente selectiva por idioma con preservación de ediciones; y lectura
responsiva (360, 390, 768 y 1440 px) con acceso por teclado. La configuración
nativa del sitio (homepage_url, dominio, logo, contacto, idioma, rewrite y
ecommerce_access) se simula y restaura dentro de la transacción de prueba.
"""

import base64
import importlib.util
import json
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import parse_qs, unquote_plus, urlsplit

from lxml import html as lxml_html

from odoo.tests import HttpCase, TransactionCase, tagged
from odoo.tools.binary import BinaryBytes

MODULE_DIR = Path(__file__).resolve().parents[1]
MIGRATION_PATH = MODULE_DIR / "migrations" / "20.0.1.5.0" / "post-nav-pages.py"
VIEWS_PATH = MODULE_DIR / "views" / "website_vanteras_templates.xml"

PAGES = (
    (
        "/vanteras",
        "portada",
        ".vnt-head",
        ".vnt-nav",
        "vnt-nav__wa",
        "Hola, quiero asesoría para elegir entre eléctrico o híbrido. "
        "Vengo de la portada de Vanteras Motors.",
    ),
    (
        "/electrico-o-hibrido",
        "guia",
        ".vnt-doc-head",
        ".vnt-doc-nav",
        "vnt-doc-nav__cta",
        "Hola, leí la guía de compra y quiero asesoría según mi uso y mis recorridos.",
    ),
    (
        "/como-importamos",
        "como",
        ".vnt-doc-head",
        ".vnt-doc-nav",
        "vnt-doc-nav__cta",
        "Hola, quiero consultar sobre la importación bajo pedido de un vehículo.",
    ),
    (
        "/nosotros",
        "nosotros",
        ".vnt-doc-head",
        ".vnt-doc-nav",
        "vnt-doc-nav__cta",
        "Hola, quiero conocer más sobre Vanteras Motors.",
    ),
    (
        "/contacto",
        "contacto",
        ".vnt-doc-head",
        ".vnt-doc-nav",
        "vnt-doc-nav__cta",
        "Hola, quiero hacer una consulta a Vanteras Motors.",
    ),
)

NAV_LINKS = (
    ("Guía de compra", "/electrico-o-hibrido", "guia"),
    ("Cómo importamos", "/como-importamos", "como"),
    ("Nosotros", "/nosotros", "nosotros"),
    ("Contacto", "/contacto", "contacto"),
)

CURRENT_FOR = {
    "guia": "/electrico-o-hibrido",
    "como": "/como-importamos",
    "nosotros": "/nosotros",
    "contacto": "/contacto",
}

FORBIDDEN_HREFS = (
    "/asesoria",
    "/vehiculos",
    "/vehiculos-usados",
    "/shop",
    "/shop/cart",
    "/contactus",
    "/privacy",
    "/cookies",
    "/terminos",
    "/blog",
)

PHONE = "+591 70000000"
WA_NUMBER = "59170000000"
SYNTHETIC_LOGO_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk"
    "+A8AAQUBAScY42YAAAAASUVORK5CYII="
)


def _load_migration():
    assert MIGRATION_PATH.exists(), (
        "Falta la migración %s del bloque de navegación" % MIGRATION_PATH
    )
    spec = importlib.util.spec_from_file_location(
        "website_vanteras_post_nav_pages", MIGRATION_PATH
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _classes(node):
    return " " + " ".join(node.get("class", "").split()) + " "


class _VanterasWebsiteFixtureMixin:
    """Fixtures sintéticas transaccionales para no depender de la configuración
    persistente de ``devel`` (homepage_url, dominio/portada noindex, logo,
    teléfono, dirección, idioma, rewrite de /contactus y ecommerce_access).
    Todo se revierte al salir del contexto o al terminar la prueba.
    """

    _WEBSITE_FIELDS = (
        "homepage_url",
        "domain",
        "logo",
        "company_id",
        "default_lang_id",
        "language_ids",
    )
    _COMPANY_FIELDS = (
        "phone",
        "email",
        "street",
        "street2",
        "city",
        "zip",
        "state_id",
        "country_id",
    )

    _NATIVE_LANG_CODE = "en_US"

    def setUp(self):
        super().setUp()
        self._native_lang = self.env["res.lang"].with_context(
            active_test=False
        ).search([("code", "=", self._NATIVE_LANG_CODE)], limit=1)
        self._native_lang_was_active = bool(self._native_lang and self._native_lang.active)
        self.addCleanup(self._restore_native_lang)
        self._website_original = self._snapshot_website()
        self.addCleanup(self._restore_website, self._website_original)
        self._company_original = self._snapshot_company()
        self.addCleanup(self._restore_company, self._company_original)
        self._apply_synthetic_company()
        self._apply_native_website()

    def _restore_native_lang(self):
        if not self._native_lang:
            return
        if self._native_lang.active != self._native_lang_was_active:
            self._native_lang.write({"active": self._native_lang_was_active})
        self.env.flush_all()

    def _snapshot_website(self):
        website = self.website
        snapshot = {}
        for name in self._WEBSITE_FIELDS:
            value = website[name]
            if name == "logo":
                value = bytes(value) if value else False
            elif name in ("company_id", "default_lang_id"):
                value = value.id or False
            snapshot[name] = value
        if "ecommerce_access" in website._fields:
            snapshot["ecommerce_access"] = website.ecommerce_access
        return snapshot

    @staticmethod
    def _restore_value(name, value):
        if name == "language_ids":
            return [(6, 0, value.ids)]
        if name == "logo":
            return BinaryBytes(bytes(value)) if value else False
        return value

    def _restore_website(self, snapshot):
        self.website.write({
            name: self._restore_value(name, value)
            for name, value in snapshot.items()
        })
        self.env.flush_all()
        self.env.invalidate_all()

    def _snapshot_company(self):
        snapshot = {}
        for name in self._COMPANY_FIELDS:
            value = self.company[name]
            snapshot[name] = value.id if name in ("state_id", "country_id") else value
        return snapshot

    def _restore_company(self, snapshot):
        self.company.write(dict(snapshot))
        self.env.flush_all()

    def _apply_synthetic_company(self):
        self.company.write({
            "phone": PHONE,
            "email": "pruebas@example.com",
            "street": "Calle Prueba 123",
            "street2": False,
            "city": "Santa Cruz de la Sierra",
            "zip": False,
            "state_id": False,
            "country_id": False,
        })
        self.env.flush_all()

    def _apply_native_website(self):
        """Simula la configuración inicial nativa: sin homepage personalizada,
        sin dominio, logo y contacto sintéticos, idioma nativo en_US activo en
        la transacción y tienda abierta si website_sale está instalado."""
        website = self.website
        lang = self._native_lang
        if not lang:
            lang = website.default_lang_id or self.env["res.lang"].search([], limit=1)
        if lang and not lang.active:
            lang.write({"active": True})
        self.assertTrue(lang and lang.active, "Debe haber un idioma activo para la prueba")
        values = {
            "homepage_url": False,
            "domain": False,
            "logo": BinaryBytes(SYNTHETIC_LOGO_PNG),
            "company_id": self.company.id,
            "default_lang_id": lang.id,
            "language_ids": [(6, 0, [lang.id])],
        }
        if "ecommerce_access" in website._fields:
            values["ecommerce_access"] = "everyone"
        website.write(values)
        self.env.flush_all()
        self.env.invalidate_all()

    @contextmanager
    def _website_config(self, **values):
        original = {}
        for name in values:
            value = self.website[name]
            if name == "logo":
                value = bytes(value) if value else False
            elif name in ("company_id", "default_lang_id"):
                value = value.id or False
            original[name] = value
        self.website.write(values)
        self.env.flush_all()
        try:
            yield
        finally:
            self.website.write({
                name: self._restore_value(name, value)
                for name, value in original.items()
            })
            self.env.flush_all()

    @contextmanager
    def _contactus_rewrite(self):
        """Crea (si hace falta) el 302 /contactus -> /#vnt-contacto en la
        transacción y aísla la página de muestra /contactus despublicándola
        temporalmente; restaura ambos al salir."""
        website = self.website
        Page = self.env["website.page"].sudo()
        pages = Page.search([("website_id", "in", [False, website.id])])
        contactus_pages = pages.filtered(
            lambda page: (page.url or "").rstrip("/") == "/contactus"
        )
        page_state = [(page, page.is_published) for page in contactus_pages]
        if contactus_pages:
            contactus_pages.write({"is_published": False})

        Rewrite = self.env["website.rewrite"].sudo()
        rules = Rewrite.search([
            ("website_id", "in", [False, website.id]),
            ("url_from", "in", ["/contactus", "/contactus/"]),
        ])
        exact = rules.filtered(
            lambda rule: rule.active
            and rule.redirect_type == "302"
            and rule.url_from == "/contactus"
            and rule.url_to == "/#vnt-contacto"
        )
        rule_state = [(rule, rule.active) for rule in rules]
        if rules:
            (rules - exact[:1]).write({"active": False})
        created = Rewrite
        if exact:
            rule = exact[:1]
        else:
            created = Rewrite.create({
                "name": "Prueba /contactus -> /#vnt-contacto",
                "website_id": website.id,
                "active": True,
                "url_from": "/contactus",
                "url_to": "/#vnt-contacto",
                "redirect_type": "302",
            })
            rule = created
        self.env.flush_all()
        self.env.invalidate_all()
        try:
            yield rule
        finally:
            if created:
                created.unlink()
            for previous, active in rule_state:
                if previous.exists():
                    previous.write({"active": active})
            for page, published in page_state:
                if page.exists():
                    page.write({"is_published": published})
            self.env.flush_all()
            self.env.invalidate_all()


@tagged("post_install", "-at_install")
class TestNavegacionCincoPaginas(_VanterasWebsiteFixtureMixin, HttpCase):
    """Navegación renderizada, transaccional, en las cinco páginas."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.website = cls.env["website"].search([], limit=1)
        cls.company = cls.website.company_id or cls.env.company
        cls.pages = {
            "portada": cls.env.ref(
                "website_vanteras.vanteras_page_record", raise_if_not_found=False
            ),
            "guia": cls.env.ref(
                "website_vanteras.electrico_o_hibrido_page_record",
                raise_if_not_found=False,
            ),
            "como": cls.env.ref(
                "website_vanteras.como_importamos_page_record",
                raise_if_not_found=False,
            ),
            "nosotros": cls.env.ref(
                "website_vanteras.nosotros_page_record", raise_if_not_found=False
            ),
            "contacto": cls.env.ref(
                "website_vanteras.contacto_page_record", raise_if_not_found=False
            ),
        }

    def _get(self, url):
        response = self.url_open(url)
        self.assertEqual(response.status_code, 200, "GET %s no devolvió 200" % url)
        return response.text

    def _doc(self, url):
        return lxml_html.fromstring(self._get(url))

    @staticmethod
    def _text(node):
        return " ".join(node.text_content().split())

    @staticmethod
    def _pagina(document):
        nodes = document.xpath(
            "//*[contains(concat(' ', normalize-space(@class), ' '), "
            "' vnt-page oe_structure ') or contains(concat(' ', "
            "normalize-space(@class), ' '), ' vnt-page--doc ')]"
        )
        return nodes[0] if len(nodes) == 1 else None

    def _header(self, document, css_class):
        nodes = document.xpath(
            "//header[contains(concat(' ', normalize-space(@class), ' '), "
            "' %s ')]" % css_class.lstrip(".")
        )
        self.assertEqual(
            len(nodes), 1, "Debe existir una única cabecera %s" % css_class
        )
        return nodes[0]

    def test_five_pages_share_accessible_navigation(self):
        """Las cinco páginas comparten logo-Inicio, destinos aprobados y
        WhatsApp destacado con mensaje contextual; QWeb editable y sin JS."""
        for url, name, head_cls, nav_cls, wa_cls, message in PAGES:
            with self.subTest(page=name, url=url):
                document = self._doc(url)
                robots = document.xpath("//meta[@name='robots']/@content")
                has_noindex = any("noindex" in r for r in robots)
                if name == "portada":
                    self.assertTrue(
                        self.pages["portada"].website_indexed,
                        "La portada del módulo es indexable en configuración nativa",
                    )
                    self.assertFalse(
                        has_noindex,
                        "La portada indexable no debe asumir noindex de devel",
                    )
                else:
                    self.assertTrue(
                        has_noindex,
                        "%s debe conservar meta robots noindex" % name,
                    )
                page = self._pagina(document)
                self.assertIsNotNone(page, "Falta contenedor editable en %s" % name)
                self.assertIn("oe_structure", _classes(page))
                self.assertFalse(
                    page.xpath(".//script"),
                    "La navegación y el contenido no deben depender de JS propio",
                )

                header = self._header(document, head_cls)
                self.assertTrue(
                    page.xpath(".//header") and header in page.xpath(".//header"),
                    "La cabecera debe vivir dentro del contenedor editable",
                )

                # Logo: vuelve a Inicio y tiene nombre accesible con «Inicio».
                brands = header.xpath(
                    ".//a[contains(concat(' ', normalize-space(@class), ' '), "
                    "' vnt-brand ')]"
                )
                self.assertEqual(len(brands), 1, "Falta el logo de cabecera")
                brand = brands[0]
                self.assertEqual(brand.get("href"), "/")
                self.assertIn("Inicio", brand.get("aria-label", ""))
                self.assertIn(
                    "VANTERAS",
                    " ".join(
                        [
                            brand.get("aria-label", ""),
                            brand.xpath("string(./img/@alt)"),
                        ]
                    ).upper(),
                )
                imgs = brand.xpath("./img")
                self.assertEqual(len(imgs), 1)
                self.assertIn(
                    "/web/image/website/%s/logo" % self.website.id,
                    imgs[0].get("src", ""),
                )

                navs = header.xpath(
                    ".//nav[contains(concat(' ', normalize-space(@class), ' '), "
                    "' %s ')]" % nav_cls[1:]
                )
                self.assertEqual(len(navs), 1, "Falta la navegación %s" % nav_cls)
                nav = navs[0]
                self.assertEqual(nav.get("aria-label"), "Navegación principal")

                text_links = [
                    a for a in nav.xpath("./a") if wa_cls not in _classes(a)
                ]
                self.assertEqual(
                    [
                        (self._text(a), a.get("href"))
                        for a in text_links
                    ],
                    [(label, href) for label, href, _ in NAV_LINKS],
                )
                current = nav.xpath("./a[@aria-current='page']")
                if name in CURRENT_FOR:
                    self.assertEqual(len(current), 1)
                    self.assertEqual(current[0].get("href"), CURRENT_FOR[name])
                else:
                    self.assertEqual(
                        current, [], "La portada no marca una sección como actual"
                    )

                # Enlaces aprobados: nada de Vehículos, /asesoria ni tienda.
                for a in nav.xpath(".//a"):
                    href = a.get("href", "")
                    self.assertTrue(href, "Enlace de navegación sin destino")
                    self.assertFalse(
                        href.startswith("#"),
                        "La navegación de secciones no usa anclas locales: %s" % href,
                    )
                    for forbidden in FORBIDDEN_HREFS:
                        self.assertFalse(
                            href == forbidden or href.startswith(forbidden + "/"),
                            "Destino no aprobado en navegación: %s" % href,
                        )
                    self.assertNotEqual(self._text(a).lower(), "vehículos")

                # WhatsApp destacado, dinámico y con mensaje contextual.
                wa_links = nav.xpath(
                    "./a[contains(concat(' ', normalize-space(@class), ' '), "
                    "' %s ')]" % wa_cls
                )
                self.assertEqual(len(wa_links), 1, "Falta WhatsApp destacado")
                wa = wa_links[0]
                self.assertEqual(self._text(wa), "WhatsApp")
                self.assertEqual(wa.get("target"), "_blank")
                rel = (wa.get("rel") or "").split()
                self.assertIn("noopener", rel)
                self.assertIn("noreferrer", rel)
                parts = urlsplit(wa.get("href", ""))
                self.assertEqual(parts.scheme, "https")
                self.assertEqual(parts.netloc, "wa.me")
                self.assertEqual(parts.path, "/" + WA_NUMBER)
                query = parse_qs(parts.query)
                self.assertEqual(
                    unquote_plus(query.get("text", [""])[0]),
                    message,
                    "Mensaje contextual incorrecto en %s" % name,
                )
                self.assertNotIn(
                    PHONE, query.get("text", [""])[0],
                    "El mensaje no debe incluir datos personales",
                )

    def test_real_vanteras_and_root_with_configured_homepage(self):
        """/vanteras real funciona con homepage_url nativa vacía; al configurar
        /vanteras en la transacción, / sirve la misma portada y se restaura."""
        homepage_before = self.website.homepage_url
        self.assertFalse(
            homepage_before,
            "La fixture nativa debe partir sin homepage_url personalizada",
        )
        real = self._doc("/vanteras")
        real_page = self._pagina(real)
        self.assertIsNotNone(real_page, "Falta la portada real en /vanteras")
        self.assertEqual(real.xpath("//*[@id='vnt-titulo']/@id"), ["vnt-titulo"])
        real_nav = self._header(real, ".vnt-head").xpath(
            ".//nav[contains(concat(' ', normalize-space(@class), ' '), ' vnt-nav ')]/a"
        )
        real_links = [(self._text(a), a.get("href")) for a in real_nav]

        with self._website_config(homepage_url="/vanteras"):
            self.assertEqual(self.website.homepage_url, "/vanteras")
            root = self._doc("/")
            self.assertIsNotNone(
                self._pagina(root), "/ debe servir la portada configurada"
            )
            self.assertEqual(root.xpath("//*[@id='vnt-titulo']/@id"), ["vnt-titulo"])
            root_nav = self._header(root, ".vnt-head").xpath(
                ".//nav[contains(concat(' ', normalize-space(@class), ' '), ' vnt-nav ')]/a"
            )
            self.assertEqual(
                [(self._text(a), a.get("href")) for a in root_nav],
                real_links,
                "La portada en / debe conservar la navegación de /vanteras",
            )
            self.assertIn("vnt-contacto", root.xpath("//*[@id='vnt-contacto']/@id"))
        self.assertEqual(
            self.website.homepage_url,
            homepage_before,
            "homepage_url debe restaurarse tras la prueba transaccional",
        )

    def test_anchors_contactus_noindex_and_restricted_shop_preserved(self):
        """Anclas heredadas, rewrite de /contactus con fixture transaccional,
        menús nativos intactos y tienda restringida solo si website_sale existe."""
        home = self._doc("/vanteras")
        for anchor_id in ("vnt-titulo", "vnt-importacion", "vnt-contacto"):
            self.assertEqual(
                home.xpath("//*[@id='%s']/@id" % anchor_id),
                [anchor_id],
                "Se perdió el ancla #%s de la portada" % anchor_id,
            )
        self.assertIn("/#vnt-contacto", home.xpath("//a/@href"))
        guide = self._doc("/electrico-o-hibrido")
        for anchor_id in ("vnt-guia-compara", "vnt-costo-uso"):
            self.assertEqual(
                guide.xpath("//*[@id='%s']/@id" % anchor_id), [anchor_id]
            )
        self.assertIn("/como-importamos#vnt-costos", guide.xpath("//a/@href"))
        process = self._doc("/como-importamos")
        for anchor_id in ("vnt-proceso", "vnt-costos", "vnt-preguntas"):
            self.assertEqual(
                process.xpath("//*[@id='%s']/@id" % anchor_id), [anchor_id]
            )

        with self._contactus_rewrite() as rule:
            self.assertEqual(rule.redirect_type, "302")
            response = self.url_open("/contactus", allow_redirects=False)
            self.assertEqual(response.status_code, 302)
            self.assertEqual(
                urlsplit(response.headers.get("Location", "")).path, "/"
            )
            self.assertEqual(
                urlsplit(response.headers.get("Location", "")).fragment,
                "vnt-contacto",
            )
        self.assertEqual(self.url_open("/asesoria").status_code, 404)

        # Tienda restringida: solo si website_sale está instalado y con la
        # configuración aplicada en la transacción, sin saltar el resto.
        website_sale = self.env["ir.module.module"].sudo().search(
            [("name", "=", "website_sale"), ("state", "=", "installed")],
            limit=1,
        )
        if website_sale and "ecommerce_access" in self.website._fields:
            with self._website_config(ecommerce_access="logged_in"):
                self.assertEqual(self.website.ecommerce_access, "logged_in")
                for shop_url in ("/shop", "/shop/cart"):
                    shop = self.url_open(shop_url, allow_redirects=False)
                    self.assertIn(shop.status_code, (301, 302, 303))
                    self.assertIn(
                        "/web/login",
                        urlsplit(shop.headers.get("Location", "")).path,
                        "La tienda debe seguir restringida en %s" % shop_url,
                    )
            self.assertEqual(self.website.ecommerce_access, "everyone")

        # Los menús nativos no incorporan estas páginas.
        page_ids = [p.id for p in self.pages.values() if p]
        self.assertEqual(len(page_ids), 5, "Faltan páginas del bloque")
        menus = self.env["website.menu"].search([("page_id", "in", page_ids)])
        self.assertFalse(menus, "La navegación no debe añadirse a menús nativos")

    def test_whatsapp_uses_dynamic_company_data(self):
        """El número y el mensaje salen de la compañía; sin teléfono no hay
        enlace vacío ni botón destacado."""
        self.company.write({"phone": "+591 71112222"})
        for url, name, head_cls, nav_cls, wa_cls, message in PAGES:
            with self.subTest(page=name):
                document = self._doc(url)
                nav = self._header(document, head_cls).xpath(
                    ".//nav[contains(concat(' ', normalize-space(@class), ' '), "
                    "' %s ')]" % nav_cls[1:]
                )[0]
                wa = nav.xpath(
                    "./a[contains(concat(' ', normalize-space(@class), ' '), "
                    "' %s ')]" % wa_cls
                )
                self.assertEqual(len(wa), 1)
                parts = urlsplit(wa[0].get("href"))
                self.assertEqual(parts.path, "/59171112222")
                self.assertEqual(
                    unquote_plus(parse_qs(parts.query)["text"][0]), message
                )

        self.company.write({"phone": False})
        for url, name, head_cls, nav_cls, wa_cls, _message in PAGES:
            with self.subTest(no_phone=name):
                document = self._doc(url)
                header = self._header(document, head_cls)
                self.assertEqual(
                    header.xpath(
                        ".//a[contains(@href, 'wa.me') or "
                        "contains(@class, '%s')]" % wa_cls
                    ),
                    [],
                    "Sin teléfono no debe renderizarse WhatsApp",
                )
                self.assertNotIn("wa.me/", self._get(url))

    def test_only_approved_destinations_have_content(self):
        """Todo destino enlazado existe (200 y con contenido); ningún enlace
        apunta a Vehículos, /asesoria, tienda o rutas sin contenido."""
        for url, name, *_rest in PAGES:
            with self.subTest(page=name):
                document = self._doc(url)
                page = self._pagina(document)
                self.assertIsNotNone(page, "Falta contenedor editable en %s" % name)
                for anchor in page.xpath(".//a"):
                    href = anchor.get("href", "")
                    for forbidden in FORBIDDEN_HREFS:
                        self.assertFalse(
                            href == forbidden or href.startswith(forbidden + "/")
                            or href.startswith(forbidden + "#"),
                            "Enlace a destino no aprobado en %s: %s" % (name, href),
                        )
                    self.assertNotEqual(
                        self._text(anchor).lower(),
                        "vehículos",
                        "No debe enlazarse «Vehículos» en %s" % name,
                    )

        for label, href, _name in NAV_LINKS:
            with self.subTest(destination=href):
                response = self.url_open(href)
                self.assertEqual(response.status_code, 200)
                doc = lxml_html.fromstring(response.text)
                self.assertTrue(doc.xpath("//h1"), "El destino %s no tiene h1" % href)
                self.assertGreater(len(self._text(doc.xpath("//h1")[0])), 3)


# ---------------------------------------------------------------------------
# Migración 20.0.1.5.0
# ---------------------------------------------------------------------------

class _FakeCursor:
    def __init__(self, rows):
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
class TestNavPagesMigration(TransactionCase):
    """Idempotencia, procesamiento por idioma y preservación de ediciones."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.migration = _load_migration()

    def setUp(self):
        super().setUp()
        self.keys = {
            "portada": "website_vanteras.vanteras_page",
            "guia": "website_vanteras.electrico_o_hibrido_page",
            "como": "website_vanteras.como_importamos_page",
            "nosotros": "website_vanteras.nosotros_page",
            "contacto": "website_vanteras.contacto_page",
        }
        for short, key in self.keys.items():
            self.assertIn(key, self.migration.HEADERS, "Falta %s en la migración" % key)
            old, new = self.migration.HEADERS[key]
            self.assertNotEqual(old, new)

    def _valid_arch(self, short, marker):
        old, _new = self.migration.HEADERS[self.keys[short]]
        return (
            "<div class=\"vnt-page\">\n<p class=\"marca\">"
            + marker
            + "</p>\n"
            + old
            + "\n<p class=\"fin\">edición propia</p>\n</div>"
        )

    def test_migration_new_fragments_match_xml_templates(self):
        """El XML distribuido contiene exactamente el fragmento nuevo y ya no
        el antiguo, para que instalación nueva y migración coincidan."""
        xml = VIEWS_PATH.read_text(encoding="utf-8")
        for short, key in self.keys.items():
            old, new = self.migration.HEADERS[key]
            with self.subTest(page=short):
                self.assertEqual(new in xml, True, "NEW ausente del XML: %s" % key)
                self.assertEqual(xml.count(new), 1, "NEW duplicado en XML: %s" % key)
                self.assertNotIn(old, xml, "OLD aún presente en XML: %s" % key)
                for expected in (
                    'href="/electrico-o-hibrido"',
                    'href="/como-importamos"',
                    'href="/nosotros"',
                    'href="/contacto"',
                    'quote_plus(',
                    "Inicio · ",
                ):
                    self.assertIn(expected, new)

    def test_each_language_processed_independently(self):
        """Un idioma original se migra; ya migrado, personalizado, ambiguo y
        no textual se conservan intactos y se registran."""
        old, new = self.migration.HEADERS[self.keys["portada"]]
        plain = self._valid_arch("portada", "edición es")
        already = new + "<p>ya migrada</p>"
        custom = "<header class=\"vnt-head\">cabecera editada por el cliente</header>"
        ambiguous = old + old
        arch_db = {
            "es_BO": plain,
            "en_US": already,
            "fr_FR": custom,
            "de_DE": ambiguous,
            "pt_BR": 42,
        }
        cr = _FakeCursor([[10, self.keys["portada"], dict(arch_db)]])
        with self.assertLogs(self.migration._logger, level="INFO") as logs:
            self.migration.migrate(cr, "20.0.1.4.0")

        result = cr.rows[0][2]
        self.assertIn(new, result["es_BO"])
        self.assertIn('<p class="marca">edición es</p>', result["es_BO"])
        self.assertEqual(result["es_BO"].replace(new, old), plain)
        self.assertEqual(result["en_US"], already)
        self.assertEqual(result["fr_FR"], custom)
        self.assertEqual(result["de_DE"], ambiguous)
        self.assertEqual(result["pt_BR"], 42)
        self.assertEqual(len(cr.updates), 1)
        output = logs.output
        text = "\n".join(output)
        self.assertTrue(
            any(
                "INFO" in line and "en_US" in line and "ya migrada" in line
                for line in output
            ),
            "already_migrated debe registrarse en nivel INFO: %r" % output,
        )
        self.assertIn("fr_FR", text)
        self.assertIn("0 apariciones", text)
        self.assertIn("de_DE", text)
        self.assertIn("2 apariciones", text)
        self.assertIn("pt_BR", text)
        self.assertIn("no textual", text)

    def test_preserves_client_edits_outside_old_header(self):
        """Ediciones ajenas a la cabecera (titular, secciones, pie) quedan
        byte a byte intactas y el reemplazo es reversible."""
        for short, key in self.keys.items():
            with self.subTest(page=short):
                old, new = self.migration.HEADERS[key]
                original = self._valid_arch(short, "titular del cliente " + short)
                cr = _FakeCursor([[20, key, {"es_BO": original}]])
                self.migration.migrate(cr, "20.0.1.4.0")
                migrated = cr.rows[0][2]["es_BO"]
                self.assertIn(new, migrated)
                self.assertIn("titular del cliente " + short, migrated)
                self.assertEqual(migrated.replace(new, old), original)

    def test_multiple_views_same_key_and_idempotence(self):
        """Vista genérica y copia de sitio del mismo key se migran; la segunda
        ejecución no escribe nada."""
        key = self.keys["portada"]
        old, new = self.migration.HEADERS[key]
        rows = [
            [30, key, {"en_US": self._valid_arch("portada", "genérica")}],
            [31, key, {"en_US": self._valid_arch("portada", "sitio"),
                       "es_BO": self._valid_arch("portada", "sitio es")}],
            [32, self.keys["guia"], {"en_US": self._valid_arch("guia", "guía")}],
        ]
        cr = _FakeCursor(rows)
        self.migration.migrate(cr, "20.0.1.4.0")
        self.assertEqual(len(cr.updates), 3)
        first = json.loads(json.dumps([r[2] for r in rows]))
        self.assertIn(new, first[0]["en_US"])
        self.assertIn(new, first[1]["en_US"])
        self.assertIn(new, first[1]["es_BO"])
        self.assertIn(self.migration.HEADERS[self.keys["guia"]][1],
                      first[2]["en_US"])

        with self.assertLogs(self.migration._logger, level="INFO") as logs:
            self.migration.migrate(cr, "20.0.1.4.0")
        self.assertEqual(len(cr.updates), 3, "La segunda ejecución no debe actualizar")
        self.assertEqual([r[2] for r in rows], first)
        self.assertTrue(
            all("INFO" in line for line in logs.output),
            "Una segunda pasada solo debe registrar INFO: %r" % logs.output,
        )
        self.assertTrue(
            all(
                "ya migrada" in line
                for line in logs.output
                if "website_vanteras.vanteras_page" in line
                or "website_vanteras.electrico_o_hibrido_page" in line
            ),
            "La segunda pasada debe informar already_migrated: %r" % logs.output,
        )

    def test_non_dict_and_new_install(self):
        key = self.keys["portada"]
        cr = _FakeCursor([[40, key, "<div>no diccionario</div>"]])
        with self.assertLogs(self.migration._logger, level="WARNING") as logs:
            self.migration.migrate(cr, "20.0.1.4.0")
        self.assertFalse(cr.updates)
        self.assertIn("no es un diccionario", "\n".join(logs.output))

        cr2 = _FakeCursor([[41, key, {"en_US": self._valid_arch("portada", "nueva")}]])
        before = json.loads(json.dumps(cr2.rows))
        self.migration.migrate(cr2, None)
        self.assertFalse(cr2.executed)
        self.assertEqual(cr2.rows, before)


# ---------------------------------------------------------------------------
# Navegador: 360, 390, 768 y 1440 px, sin desbordes y con teclado
# ---------------------------------------------------------------------------

_JS_NAV_VIEWPORT = """
    (async function () {
        const URLS = %(urls)s;
        const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
        const waitFor = async (label, fn, timeout = 30000) => {
            const t0 = Date.now();
            while (Date.now() - t0 < timeout) {
                const value = fn();
                if (value) { return value; }
                await sleep(100);
            }
            throw new Error("Timeout esperando " + label);
        };
        const hasFocusRule = (doc) => {
            for (const sheet of Array.from(doc.styleSheets)) {
                let rules;
                try { rules = sheet.cssRules; } catch (e) { continue; }
                for (const rule of Array.from(rules || [])) {
                    const sel = rule.selectorText || "";
                    if (sel.includes("focus-visible") &&
                            (sel.includes(".vnt-nav") ||
                             sel.includes(".vnt-doc-nav") ||
                             sel.includes(".vnt-brand"))) {
                        return true;
                    }
                }
            }
            return false;
        };
        const frame = document.createElement("iframe");
        frame.id = "vnt-nav-probe";
        frame.style.cssText =
            "position:fixed;left:0;top:0;width:100vw;height:100vh;border:0;z-index:99999;background:#fff";
        document.body.appendChild(frame);
        try {
            for (const url of URLS) {
                frame.src = url + (url.includes("?") ? "&" : "?") + "vnt_nav_probe=" + Date.now();
                const win = await waitFor("iframe " + url, () => {
                    const w = frame.contentWindow;
                    const d = w && w.document;
                    if (!d || d.readyState !== "complete") { return null; }
                    return d.querySelector(".vnt-page--doc, .vnt-page") ? w : null;
                });
                await waitFor("estilos de " + url, () => hasFocusRule(win.document));
                await sleep(150);
                const doc = win.document;
                const page = doc.querySelector(".vnt-page--doc, .vnt-page");
                const vw = win.innerWidth;
                const scrollWidth = doc.documentElement.scrollWidth;
                if (scrollWidth > vw + 1) {
                    throw new Error(`[${url}] Desborde horizontal: ${scrollWidth} > ${vw}`);
                }
                const header = page.querySelector("header");
                if (!header) {
                    throw new Error(`[${url}] Falta cabecera dentro de la página`);
                }
                const headerRect = header.getBoundingClientRect();
                if (headerRect.width <= 0 || headerRect.left < -1 || headerRect.right > vw + 1) {
                    throw new Error(`[${url}] Cabecera fuera de pantalla: ${JSON.stringify(headerRect)}`);
                }
                const brand = header.querySelector("a.vnt-brand");
                if (!brand || !(brand.getAttribute("aria-label") || "").includes("Inicio")) {
                    throw new Error(`[${url}] Logo de Inicio ausente o sin nombre accesible`);
                }
                const brandRect = brand.getBoundingClientRect();
                if (brandRect.width <= 0 || brandRect.height < 36 ||
                        brandRect.left < -1 || brandRect.right > vw + 1) {
                    throw new Error(`[${url}] Logo fuera de pantalla: ${JSON.stringify(brandRect)}`);
                }
                if (!header.querySelector("nav")) {
                    throw new Error(`[${url}] Falta navegación`);
                }
                const links = Array.from(header.querySelectorAll("a"));
                if (links.length !== 6) {
                    throw new Error(`[${url}] Se esperaban 6 enlaces en cabecera, hay ${links.length}`);
                }
                const rects = [];
                for (const link of links) {
                    const rect = link.getBoundingClientRect();
                    const style = win.getComputedStyle(link);
                    if (rect.width <= 0 || rect.height < 36) {
                        throw new Error(`[${url}] Enlace con área insuficiente: ${link.textContent.trim()} ${JSON.stringify(rect)}`);
                    }
                    if (rect.left < -1 || rect.right > vw + 1 || rect.top < -1) {
                        throw new Error(`[${url}] Enlace fuera de pantalla: ${link.textContent.trim()} ${JSON.stringify(rect)}`);
                    }
                    if (style.visibility === "hidden" || style.display === "none") {
                        throw new Error(`[${url}] Enlace oculto: ${link.textContent.trim()}`);
                    }
                    if (link.tabIndex < 0 || link.hasAttribute("tabindex")) {
                        throw new Error(`[${url}] Enlace no alcanzable por teclado: ${link.textContent.trim()}`);
                    }
                    win.focus();
                    link.focus();
                    if (doc.activeElement !== link) {
                        throw new Error(`[${url}] No se pudo enfocar: ${link.textContent.trim()}`);
                    }
                    rects.push({label: link.textContent.trim(), rect});
                }
                for (let i = 0; i < rects.length; i++) {
                    for (let j = i + 1; j < rects.length; j++) {
                        const a = rects[i].rect, b = rects[j].rect;
                        const overlapX = Math.min(a.right, b.right) - Math.max(a.left, b.left);
                        const overlapY = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
                        if (overlapX > 1 && overlapY > 1) {
                            throw new Error(`[${url}] Enlaces superpuestos: ${rects[i].label} / ${rects[j].label}`);
                        }
                    }
                }
            }
        } finally {
            frame.remove();
        }
        console.log("test successful");
    })()
"""


def _js_viewport(urls):
    return _JS_NAV_VIEWPORT % {"urls": json.dumps(urls)}


@tagged("post_install", "-at_install")
class TestNavPagesBrowser(_VanterasWebsiteFixtureMixin, HttpCase):
    """Verificación real en navegador a 360, 390, 768 y 1440 px."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.website = cls.env["website"].search([], limit=1)
        cls.company = cls.website.company_id or cls.env.company

    def test_navigation_responsive_and_keyboard_at_four_widths(self):
        original_size = self.browser_size
        original_touch = self.touch_enabled
        urls = [url for url, *_rest in PAGES]
        try:
            for size in ("360x800", "390x844", "768x1024", "1440x900"):
                width = int(size.split("x")[0])
                with self.subTest(width=width):
                    self.browser_size = size
                    self.touch_enabled = width <= 390
                    ready = (
                        "document.readyState === 'complete' && "
                        "!!document.querySelector('.vnt-page--doc, .vnt-page')"
                    )
                    self.browser_js(
                        "/vanteras", _js_viewport(urls), ready=ready,
                        login=None, timeout=180,
                    )
        finally:
            self.browser_size = original_size
            self.touch_enabled = original_touch

    def test_root_serves_portada_with_configured_homepage(self):
        """Con homepage_url=/vanteras en la transacción, / sirve la portada
        real y se restaura la configuración al salir."""
        homepage_before = self.website.homepage_url
        self.assertFalse(homepage_before)
        with self._website_config(homepage_url="/vanteras"):
            ready = (
                "document.readyState === 'complete' && "
                "!!document.querySelector('.vnt-page')"
            )
            self.browser_js(
                "/", _js_viewport(["/"]), ready=ready, login=None, timeout=180
            )
        self.assertEqual(self.website.homepage_url, homepage_before)
