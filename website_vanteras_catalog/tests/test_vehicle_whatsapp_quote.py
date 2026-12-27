# Part of website_vanteras_catalog. See LICENSE file for full copyright and licensing details.

from urllib.parse import parse_qs, urlsplit

from lxml import html as lxml_html

from odoo import Command
from odoo.exceptions import AccessError
from odoo.tests import HttpCase, tagged


@tagged("post_install", "-at_install")
class TestWebsiteVanterasWhatsappQuote(HttpCase):
    """HttpCase de la cotización contextual por WhatsApp en la ficha vehicular.

    Todos los datos son sintéticos y transaccionales: marca, modelo, versiones,
    colores y teléfonos ficticios. No se contacta WhatsApp ni se envían mensajes.
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.website = cls.env["website"].search([], order="id", limit=1)
        if not cls.website:
            raise AssertionError("Debe existir un sitio web en la base de pruebas.")
        cls.company = cls.website.company_id or cls.env.company
        cls.website.write({
            "ecommerce_access": "everyone",
            "shop_ppg": 10,
            "vanteras_catalog_group_by_model": False,
        })

        published = cls.env["product.template"].search([("is_published", "=", True)])
        if published:
            published.write({"is_published": False})

        # Teléfono ficticio de compañía: la URL debe tomarlo dinámicamente.
        cls.company.write({"phone": "+591 71112233"})

        cls.brand = cls.env["product.vehicle.brand"].create({
            "name": "Marca Sintética Ñandú",
        })
        cls.model = cls.env["product.vehicle.model"].create({
            "name": "Modelo Aceña",
            "brand_id": cls.brand.id,
        })
        cls.other_model = cls.env["product.vehicle.model"].create({
            "name": "Modelo Común Sin Datos",
            "brand_id": cls.brand.id,
        })

        cls.v1 = cls._create_template(
            "Marca Sintética Ñandú Modelo Aceña Comfort",
            cls.model,
            list_price=12345.67,
            vehicle_year=2026,
            vehicle_version="Versión Elasticidad",
            vehicle_range_source="Fuente secreta sintética WA",
        )
        cls.v2 = cls._create_template(
            "Marca Sintética Ñandú Modelo Aceña Premium",
            cls.model,
            list_price=23456.78,
            vehicle_year=2025,
            vehicle_version="Versión Premium Ñ",
        )
        cls.common = cls._create_template(
            "VNT WA Producto Común",
            False,
            list_price=777.77,
        )
        cls.common_zero = cls._create_template(
            "VNT WA Producto Común Cero",
            False,
            list_price=0.0,
        )
        cls.minimal = cls._create_template(
            "Marca Sintética Ñandú Modelo Común Sin Datos",
            cls.other_model,
            list_price=34567.89,
        )

        cls.color_attribute = cls.env["product.attribute"].create({
            "name": "Color WA sintético",
            "display_type": "color",
            "create_variant": "always",
            "value_ids": [
                Command.create({
                    "name": "Rojo Ñ", "html_color": "#CD5C5C", "sequence": 1,
                }),
                Command.create({
                    "name": "Azul Ü", "html_color": "#4169E1", "sequence": 2,
                }),
            ],
        })
        cls.color_product = cls.env["product.template"].create({
            "name": "Marca Sintética Ñandú Modelo Aceña Color",
            "vehicle_model_id": cls.model.id,
            "vehicle_year": 2024,
            "vehicle_version": "Versión Color Ü",
            "website_sequence": 30,
            "list_price": 45678.90,
            "sale_ok": True,
            "is_published": True,
            "company_id": cls.company.id,
            "taxes_id": [Command.clear()],
            "attribute_line_ids": [
                Command.create({
                    "attribute_id": cls.color_attribute.id,
                    "value_ids": [Command.set(cls.color_attribute.value_ids.ids)],
                }),
            ],
        })

    @classmethod
    def _create_template(cls, name, model, **overrides):
        vals = {
            "name": name,
            "vehicle_model_id": model.id if model else False,
            "website_sequence": 10,
            "list_price": 1000.0,
            "sale_ok": True,
            "is_published": True,
            "company_id": cls.company.id,
            "taxes_id": [Command.clear()],
        }
        vals.update(overrides)
        return cls.env["product.template"].create(vals)

    def setUp(self):
        super().setUp()
        self.website.write({
            "ecommerce_access": "everyone",
            "vanteras_catalog_group_by_model": False,
        })
        self.company.write({"phone": "+591 71112233"})
        self.authenticate(None, None)

    def _page(self, product):
        response = self.url_open(product.website_url, allow_redirects=False)
        self.assertEqual(response.status_code, 200, product.website_url)
        return response

    def _doc(self, response):
        return lxml_html.fromstring(response.text)

    def _cta_links(self, response):
        doc = self._doc(response)
        wrappers = doc.xpath("//div[@id='contact_us_wrapper']")
        self.assertEqual(len(wrappers), 1)
        return wrappers[0], wrappers[0].xpath(".//a")

    def _quote_link(self, response):
        wrap, links = self._cta_links(response)
        self.assertEqual(
            len(links), 1,
            f"Debe haber un único CTA en la ficha: {[a.get('href') for a in links]}",
        )
        return wrap, links[0]

    def _decoded_message(self, href):
        parsed = urlsplit(href)
        self.assertEqual(parsed.scheme, "https")
        self.assertEqual(parsed.netloc, "wa.me")
        query = parse_qs(parsed.query)
        self.assertEqual(list(query), ["text"], f"Query inesperada en {href}")
        self.assertEqual(len(query["text"]), 1)
        return parsed, query["text"][0]

    def _assert_native_contact_link(self, response, product):
        _wrap, link = self._quote_link(response)
        expected = self.website._get_contact_us_url(
            product.with_context(display_default_code=False).display_name
        )
        self.assertEqual(link.get("href"), expected)
        self.assertNotIn("Solicitar cotización", link.text_content())
        self.assertNotIn("wa.me/", response.text)

    def test_quote_cta_message_is_decoded_and_accents_are_encoded(self):
        self.website.vanteras_catalog_group_by_model = True
        response = self._page(self.v1)
        wrap, link = self._quote_link(response)
        href = link.get("href")
        self.assertEqual(link.text_content().strip(), "Solicitar cotización")
        self.assertEqual(link.get("target"), "_blank")
        self.assertIn("noopener", (link.get("rel") or ""))
        self.assertNotIn("Contact Us", wrap.text_content())
        # El acento se envía codificado en la URL y no como carácter crudo.
        self.assertNotIn("ó", href)
        self.assertIn("%C3", href)
        parsed, message = self._decoded_message(href)
        self.assertEqual(parsed.path, "/59171112233")
        for expected in (
            "Marca Sintética Ñandú",
            "Modelo Aceña",
            "Versión Elasticidad",
            "2026",
            "cotización",
        ):
            self.assertIn(expected, message)
        self.assertNotIn("12345", message)
        self.assertNotIn("23456", message)
        self.assertNotIn("Fuente secreta sintética WA", message)
        self.assertNotIn("Fuente secreta sintética WA", response.text)

    def test_company_phone_is_dynamic_and_missing_phone_falls_back(self):
        self.website.vanteras_catalog_group_by_model = True
        self.company.write({"phone": "+591 72223344"})
        response = self._page(self.v1)
        _wrap, link = self._quote_link(response)
        parsed, message = self._decoded_message(link.get("href"))
        self.assertEqual(parsed.path, "/59172223344")
        self.assertIn("Marca Sintética Ñandú", message)

        for phone in (False, "solo letras"):
            self.company.write({"phone": phone})
            fallback = self._page(self.v1)
            self._assert_native_contact_link(fallback, self.v1)
            self.assertNotIn("wa.me/", fallback.text)

    def test_opt_out_keeps_native_cta_and_price(self):
        response = self._page(self.v1)
        self.assertNotIn("wa.me/", response.text)
        doc = self._doc(response)
        add_wrap = doc.xpath("//div[@id='add_to_cart_wrap']")
        self.assertEqual(len(add_wrap), 1)
        self.assertNotIn("d-none", (add_wrap[0].get("class") or "").split())
        self.assertTrue(
            any(token in response.text for token in ("12345,67", "12.345,67")),
            "Sin opt-in debe conservarse el importe nativo.",
        )
        wrap, links = self._cta_links(response)
        self.assertNotIn("Solicitar cotización", wrap.text_content())
        self.assertFalse(links and "wa.me/" in (links[0].get("href") or ""))

    def test_non_vehicle_keeps_native_contact_and_native_price(self):
        self.website.vanteras_catalog_group_by_model = True
        response = self._page(self.common)
        self.assertNotIn("wa.me/", response.text)
        doc = self._doc(response)
        add_wrap = doc.xpath("//div[@id='add_to_cart_wrap']")
        self.assertEqual(len(add_wrap), 1)
        self.assertNotIn("d-none", (add_wrap[0].get("class") or "").split())
        self.assertTrue(
            any(token in response.text for token in ("777,77", "777.77")),
            "El producto común debe conservar su importe nativo.",
        )

        # Con la venta prevenida nativa (precio cero), el producto común
        # conserva el enlace nativo Contact Us, no el de WhatsApp.
        self.website.write({
            "prevent_sale": True,
            "prevent_sale_for": "zero_price",
        })
        zero_response = self._page(self.common_zero)
        self._assert_native_contact_link(zero_response, self.common_zero)

    def test_version_change_updates_message_and_hides_price(self):
        self.website.vanteras_catalog_group_by_model = True
        first = self._page(self.v1)
        _wrap, first_link = self._quote_link(first)
        _parsed, first_message = self._decoded_message(first_link.get("href"))
        self.assertIn("Versión Elasticidad", first_message)
        self.assertIn("2026", first_message)
        self.assertNotIn("2025", first_message)

        second = self._page(self.v2)
        _wrap, second_link = self._quote_link(second)
        parsed, second_message = self._decoded_message(second_link.get("href"))
        self.assertEqual(parsed.path, "/59171112233")
        self.assertIn("Marca Sintética Ñandú", second_message)
        self.assertIn("Modelo Aceña", second_message)
        self.assertIn("Versión Premium Ñ", second_message)
        self.assertIn("2025", second_message)
        self.assertNotIn("Elasticidad", second_message)
        self.assertNotIn("23456", second_message)

        doc = self._doc(second)
        for price_node in doc.xpath("//div[@name='product_price']"):
            self.assertIn("d-none", (price_node.get("class") or "").split())
        for token in ("23.456,78", "23456,78", "23,456.78", "23456.78"):
            self.assertNotIn(token, second.text)
        self.assertNotIn("23456", second_message)

    def test_color_variant_keeps_whatsapp_cta_and_hidden_price(self):
        self.website.vanteras_catalog_group_by_model = True
        blue = self.color_attribute.value_ids.filtered(
            lambda value: value.name == "Azul Ü"
        )
        url = self.color_product._get_product_url(
            grouped_attributes_values={self.color_attribute: blue}
        )
        response = self.url_open(url, allow_redirects=False)
        self.assertEqual(response.status_code, 200)
        _wrap, link = self._quote_link(response)
        _parsed, message = self._decoded_message(link.get("href"))
        for expected in (
            "Marca Sintética Ñandú",
            "Modelo Aceña",
            "Versión Color Ü",
            "2024",
        ):
            self.assertIn(expected, message)
        self.assertNotIn("45678", message)
        doc = self._doc(response)
        for price_node in doc.xpath("//div[@name='product_price']"):
            self.assertIn("d-none", (price_node.get("class") or "").split())
        # Las opciones de color nativas siguen presentes y utilizables.
        self.assertEqual(
            len(doc.xpath("//input[contains(@class, 'js_variant_change')]")), 2
        )

    def test_missing_vehicle_identity_data_never_builds_invalid_link(self):
        self.website.vanteras_catalog_group_by_model = True
        response = self._page(self.minimal)
        _wrap, link = self._quote_link(response)
        href = link.get("href") or ""
        self.assertTrue(
            href.startswith("https://wa.me/59171112233?text="),
            f"El enlace debe ser válido aun sin versión/año: {href}",
        )
        _parsed, message = self._decoded_message(href)
        self.assertIn("Marca Sintética Ñandú", message)
        self.assertIn("Modelo Común Sin Datos", message)
        self.assertNotIn("None", message)
        self.assertNotIn("False", message)

    def test_brand_and_model_records_stay_internal(self):
        self.website.vanteras_catalog_group_by_model = True
        response = self._page(self.v1)
        # Anónimo ve la ficha y su CTA; los registros de taxonomía siguen
        # siendo internos (sin lectura pública ni elevación de permisos).
        _wrap, link = self._quote_link(response)
        self.assertTrue((link.get("href") or "").startswith("https://wa.me/"))
        public_user = self.env.ref("base.public_user")
        with self.assertRaises(AccessError):
            self.brand.with_user(public_user).read(["name"])
        with self.assertRaises(AccessError):
            self.model.with_user(public_user).read(["name"])
