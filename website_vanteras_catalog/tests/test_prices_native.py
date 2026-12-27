# Part of website_vanteras_catalog. See LICENSE file for full copyright and licensing details.

import json
from copy import deepcopy
from urllib.parse import parse_qs, parse_qsl, urlsplit

from lxml import html as lxml_html

from odoo import Command
from odoo.tests import HttpCase, JsonRpcException, tagged
from odoo.tests.common import new_test_user


PRICE_KEYS = {"offers", "price", "priceCurrency", "availability", "aggregateRating"}


@tagged("post_install", "-at_install")
class TestWebsiteVanterasPricesNative(HttpCase):
    """Pruebas HttpCase transaccionales de la tarifa pública 0 y prevent_sale.

    Todos los datos son sintéticos y viven únicamente en la transacción de
    prueba. Se configura el mecanismo nativo de OCB 20: una tarifa fija 0
    asignada al sitio y ``website.prevent_sale=True`` con
    ``prevent_sale_for='zero_price'``. Las regresiones de catálogo solo
    cotización activan explícitamente ``vanteras_catalog_group_by_model`` en
    el sitio de prueba.
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.website = cls.env["website"].search([], order="id", limit=1)
        if not cls.website:
            raise AssertionError("Debe existir un sitio web en la base de pruebas.")
        cls.company = cls.website.company_id or cls.env.company
        cls.company.write({"phone": "+591 71112233"})

        # Aislar el catálogo de prueba de productos ya publicados en la base.
        # Solo se despublican dentro de la transacción de prueba.
        published = cls.env["product.template"].search([("is_published", "=", True)])
        if published:
            published.write({"is_published": False})

        # El mecanismo de tarifas por sitio de website_sale es nativo, pero en
        # la base de desarrollo el grupo de tarifas puede estar desactivado.
        cls.pricelist_group = cls.env.ref("product.group_product_pricelist")
        cls.env.ref("base.group_user").sudo()._apply_group(cls.pricelist_group)

        cls.website.write({
            "ecommerce_access": "everyone",
            "shop_ppg": 10,
            "prevent_sale": True,
            "prevent_sale_for": "zero_price",
            "contact_us_link_url": "https://example.test/cotizar?origen=web",
            "vanteras_catalog_group_by_model": False,
        })

        cls.public_zero_pricelist = cls.env["product.pricelist"].create({
            "name": "VNT Web pública 0 sintética",
            "website_id": cls.website.id,
            "company_id": cls.company.id,
            "currency_id": cls.company.currency_id.id,
            "selectable": False,
            "sequence": 16,
            "item_ids": [
                Command.create({
                    "applied_on": "3_global",
                    "compute_price": "fixed",
                    "fixed_price": 0.0,
                })
            ],
        })
        # Tarifa interna de Ventas: sin website_id, no seleccionable y sin
        # código, por lo que no debe estar disponible en la web. Tiene
        # secuencia anterior para ser la tarifa interna por defecto en Ventas.
        cls.sales_pricelist = cls.env["product.pricelist"].create({
            "name": "VNT Tarifa interna Ventas sintética",
            "website_id": False,
            "company_id": cls.company.id,
            "currency_id": cls.company.currency_id.id,
            "selectable": False,
            "sequence": 1,
        })

        brand = cls.env["product.vehicle.brand"].create({
            "name": "Marca sintética VNT precios",
        })
        model = cls.env["product.vehicle.model"].create({
            "name": "Modelo sintético VNT precios",
            "brand_id": brand.id,
        })

        cls.simple_product = cls._create_template(
            "VNT Precio Coche Simple", model, list_price=12345.67
        )

        cls.color_attribute = cls.env["product.attribute"].create({
            "name": "Color VNT precios",
            "display_type": "color",
            "create_variant": "always",
            "value_ids": [
                Command.create({
                    "name": "Rojo VNT", "html_color": "#CD5C5C", "sequence": 1
                }),
                Command.create({
                    "name": "Azul VNT", "html_color": "#4169E1", "sequence": 2
                }),
            ],
        })
        cls.color_zero_product = cls._create_color_template(
            "VNT Precio Color Sin Extra", model, list_price=22345.67,
            blue_extra=0.0,
        )
        cls.color_extra_product = cls._create_color_template(
            "VNT Precio Color Con Extra", model, list_price=32345.67,
            blue_extra=250.0,
        )

    @classmethod
    def _create_template(cls, name, model, list_price, **overrides):
        vals = {
            "name": name,
            "vehicle_model_id": model.id if model else False,
            "list_price": list_price,
            "sale_ok": True,
            "is_published": True,
            "company_id": cls.company.id,
            "taxes_id": [Command.clear()],
        }
        vals.update(overrides)
        return cls.env["product.template"].create(vals)

    @classmethod
    def _create_color_template(cls, name, model, list_price, blue_extra):
        template = cls._create_template(name, model, list_price)
        template.write({
            "attribute_line_ids": [
                Command.create({
                    "attribute_id": cls.color_attribute.id,
                    "value_ids": [Command.set(cls.color_attribute.value_ids.ids)],
                })
            ]
        })
        line = template.attribute_line_ids
        for ptav in line.product_template_value_ids:
            if ptav.name == "Azul VNT":
                ptav.price_extra = blue_extra
            else:
                ptav.price_extra = 0.0
        return template

    def setUp(self):
        super().setUp()
        self.website.write({
            "ecommerce_access": "everyone",
            "shop_ppg": 10,
            "prevent_sale": True,
            "prevent_sale_for": "zero_price",
            "contact_us_link_url": "https://example.test/cotizar?origen=web",
            "vanteras_catalog_group_by_model": False,
        })
        self.company.write({"phone": "+591 71112233"})
        self.authenticate(None, None)

    # === Helpers ===

    def _doc(self, response):
        return lxml_html.fromstring(response.text)

    def _has_class(self, node, class_name):
        return class_name in (node.get("class") or "").split()

    def _visible_text(self, node):
        clone = deepcopy(node)
        for hidden in clone.xpath(
            "//*[contains(concat(' ', normalize-space(@class), ' '), ' d-none ')]"
        ):
            hidden.drop_tree()
        return " ".join(clone.text_content().split())

    def _jsonld_payloads(self, response):
        doc = self._doc(response)
        scripts = doc.xpath("//script[@type='application/ld+json']")
        self.assertTrue(scripts, "La página debe incluir JSON-LD nativo.")
        payloads = []
        for script in scripts:
            text = script.text_content().strip()
            if text:
                payloads.append(json.loads(text))
        return payloads

    def _walk_json(self, value, path=""):
        if isinstance(value, dict):
            for key, item in value.items():
                yield f"{path}/{key}", key, item
                yield from self._walk_json(item, f"{path}/{key}")
        elif isinstance(value, list):
            for index, item in enumerate(value):
                yield from self._walk_json(item, f"{path}/{index}")

    def _jsonld_product_names(self, payload):
        names = []
        for path, key, value in self._walk_json(payload):
            if key == "@type" and value in ("Product", "ProductGroup"):
                names.append(path)
        return names

    def _assert_no_offer_jsonld(self, response, product_name=None):
        payloads = self._jsonld_payloads(response)
        if product_name:
            self.assertTrue(
                any(
                    product_name in json.dumps(payload, ensure_ascii=False)
                    for payload in payloads
                ),
                f"El JSON-LD debe describir {product_name} sin oferta.",
            )
        for payload in payloads:
            for path, key, _value in self._walk_json(payload):
                self.assertNotIn(
                    key,
                    PRICE_KEYS,
                    f"Clave de precio/oferta inesperada en JSON-LD: {path}",
                )

    def _forbidden_amounts(self, amount):
        fixed = f"{amount:.2f}"
        thousands_comma = f"{amount:,.2f}"
        thousands_dot = thousands_comma.replace(",", "_").replace(".", ",").replace("_", ".")
        return {
            fixed,
            thousands_comma,
            thousands_dot,
            str(int(amount)),
        }

    def _assert_no_amount(self, html_or_text, amount):
        for token in self._forbidden_amounts(amount):
            self.assertNotIn(
                token,
                html_or_text,
                f"No debe mostrarse el importe interno {amount} ({token}).",
            )

    def _assert_no_fictitious_free_offer(self, response):
        visible_text = self._visible_text(self._doc(response))
        for token in ("0,00", "0.00", "Gratis", "Free"):
            self.assertNotIn(
                token,
                visible_text,
                "No debe presentarse una oferta gratuita visible.",
            )
        self._assert_no_offer_jsonld(response)

    def _article_for(self, response, product):
        doc = self._doc(response)
        articles = doc.xpath(
            "//section[@id='o_wsale_products_grid']//article"
            "[contains(concat(' ', normalize-space(@class), ' '), ' oe_product_cart ')]"
        )
        matches = [a for a in articles if a.get("aria-label") == product.name]
        self.assertEqual(
            len(matches), 1, f"Debe haber una tarjeta para {product.name}."
        )
        return matches[0]

    def _assert_contact_link(self, node, product_or_display_name):
        display_name = (
            product_or_display_name.with_context(display_default_code=False).display_name
            if hasattr(product_or_display_name, "_name")
            else product_or_display_name
        )
        expected = self.website._get_contact_us_url(display_name)
        links = node.xpath(f".//a[@href='{expected}']")
        self.assertEqual(
            len(links),
            1,
            f"Debe existir el CTA nativo Contact Us hacia {expected}. "
            f"Enlaces: {[a.get('href') for a in node.xpath('.//a[@href]')]}",
        )
        parsed = urlsplit(links[0].get("href"))
        self.assertEqual(parsed.scheme, "https")
        self.assertEqual(parsed.netloc, "example.test")
        self.assertEqual(parsed.path, "/cotizar")
        query = dict(parse_qsl(parsed.query))
        self.assertEqual(query.get("origen"), "web")
        self.assertEqual(query.get("subject"), display_name)
        return links[0]

    def _assert_whatsapp_quote_cta(self, node, product):
        """Assert the single WhatsApp CTA and its decoded message."""
        links = node.xpath(".//a[@href]")
        self.assertEqual(
            len(links),
            1,
            "Debe existir un único CTA WhatsApp en la ficha. "
            f"Enlaces: {[a.get('href') for a in links]}",
        )
        link = links[0]
        href = link.get("href") or ""
        self.assertEqual(link.text_content().strip(), "Solicitar cotización")
        self.assertEqual(link.get("target"), "_blank")
        self.assertIn("noopener", link.get("rel") or "")
        self.assertNotIn("Contact Us", node.text_content())
        parsed = urlsplit(href)
        self.assertEqual(parsed.scheme, "https")
        self.assertEqual(parsed.netloc, "wa.me")
        self.assertEqual(parsed.path, "/59171112233")
        query = parse_qs(parsed.query)
        self.assertEqual(list(query), ["text"], f"Query inesperada en {href}")
        self.assertEqual(len(query["text"]), 1)
        message = query["text"][0]
        name = (product.name or "").strip()
        self.assertIn(name, message)
        self.assertIn("cotización", message)
        version = (product.vehicle_version or "").strip()
        if version:
            self.assertIn(f"versión {version}", message)
        if product.vehicle_year:
            self.assertIn(f"año {product.vehicle_year}", message)
        self._assert_no_amount(message, product.list_price)
        return message

    def _assert_product_page_hidden_and_contact(self, response, product):
        doc = self._doc(response)
        price_nodes = doc.xpath("//div[@name='product_price']")
        self.assertTrue(price_nodes, "La ficha debe tener el bloque de precio nativo.")
        for price_node in price_nodes:
            self.assertTrue(
                self._has_class(price_node, "d-none"),
                "El bloque de precio de la ficha debe estar oculto (d-none). "
                f"Clase={price_node.get('class')!r} texto={price_node.text_content().strip()!r}",
            )
        add_wrap = doc.xpath("//div[@id='add_to_cart_wrap']")
        self.assertEqual(len(add_wrap), 1)
        self.assertTrue(
            self._has_class(add_wrap[0], "d-none"),
            "Añadir al carrito debe estar oculto en la ficha.",
        )
        contact_wrap = doc.xpath("//div[@id='contact_us_wrapper']")
        self.assertEqual(len(contact_wrap), 1)
        self.assertFalse(
            self._has_class(contact_wrap[0], "d-none"),
            "El CTA Contact Us debe estar visible en la ficha.",
        )
        detail_nodes = doc.xpath("//*[@id='product_detail']")
        display_name = (
            detail_nodes[0].get("data-name") if detail_nodes else False
        ) or product.with_context(display_default_code=False).display_name
        if self.website._vanteras_catalog_is_quote_only_product(product):
            self.assertEqual(
                response.text.count("wa.me/"),
                1,
                "La ficha con opt-in debe tener un único CTA WhatsApp.",
            )
            self._assert_whatsapp_quote_cta(contact_wrap[0], product)
        else:
            self._assert_contact_link(contact_wrap[0], display_name)
        self._assert_no_amount(self._visible_text(doc), product.list_price)
        self._assert_no_fictitious_free_offer(response)

    def _assert_native_card_price(self, response, product, amount):
        article = self._article_for(response, product)
        visible_text = self._visible_text(article)
        expected_tokens = {f"{amount:.2f}", f"{amount:,.2f}"}
        expected_tokens |= {
            token.replace(",", "_").replace(".", ",").replace("_", ".")
            for token in list(expected_tokens)
        }
        self.assertTrue(
            any(token in visible_text for token in expected_tokens),
            f"La tarjeta nativa debe mostrar el importe {amount}. "
            f"Texto visible: {visible_text!r}",
        )
        self.assertTrue(
            article.xpath(".//button[@name='add_to_cart']"),
            "La tarjeta nativa debe ofrecer Add to Cart.",
        )

    def _assert_card_hidden_and_contact(self, response, product):
        article = self._article_for(response, product)
        price_divs = article.xpath(
            ".//div[contains(concat(' ', normalize-space(@class), ' '), ' product_price ')]"
        )
        self.assertEqual(len(price_divs), 1)
        self.assertEqual(
            " ".join(price_divs[0].text_content().split()),
            "",
            "La tarjeta no debe renderizar importe cuando el precio está oculto.",
        )
        self.assertFalse(
            article.xpath(".//button[@name='add_to_cart']"),
            "La tarjeta no debe ofrecer Add to Cart.",
        )
        self._assert_contact_link(article, product)
        self._assert_no_amount(article.text_content(), product.list_price)
        self._assert_no_offer_jsonld(response)

    def _assert_no_cart_line(self, variant):
        lines = self.env["sale.order.line"].search([("product_id", "=", variant.id)])
        self.assertFalse(
            lines,
            "No debe crearse ninguna línea de carrito/pedido para el producto bloqueado.",
        )

    def _cart_add(self, template, variant, route="/shop/cart/add"):
        params = {
            "product_template_id": template.id,
            "product_id": variant.id,
            "quantity": 1,
        }
        return self.make_jsonrpc_request(route, params)

    def _partner_pricelist_user(self, login, pricelist):
        user = new_test_user(
            self.env,
            login=login,
            password=login,
            groups="base.group_portal",
        )
        user.partner_id.property_product_pricelist = pricelist
        self.env.flush_all()
        self.authenticate(user.login, login)
        return user

    def _enable_quote_only_mode(self):
        self.website.vanteras_catalog_group_by_model = True
        self.env.flush_all()
        self.assertTrue(self.website.vanteras_catalog_group_by_model)

    def _blue_ptav(self):
        blue_pav = self.color_attribute.value_ids.filtered(
            lambda value: value.name == "Azul VNT"
        )
        return (
            self.color_extra_product.attribute_line_ids.product_template_value_ids
            .filtered(
                lambda ptav: ptav.product_attribute_value_id == blue_pav
            )
        )

    def _blue_variant(self):
        variant = self.color_extra_product._get_variant_for_combination(
            self._blue_ptav()
        )
        self.assertTrue(variant)
        return variant

    def _blue_variant_url(self):
        return self.color_extra_product._get_product_url(
            grouped_attributes_values={
                self.color_attribute: self.color_attribute.value_ids.filtered(
                    lambda value: value.name == "Azul VNT"
                )
            }
        )

    def _jsonld_price_keys(self, response):
        keys = set()
        for payload in self._jsonld_payloads(response):
            for _path, key, _value in self._walk_json(payload):
                if key in PRICE_KEYS:
                    keys.add(key)
        return keys

    def _assert_native_visible_price(self, response, amount, product_name=None):
        doc = self._doc(response)
        price_nodes = doc.xpath("//div[@name='product_price']")
        self.assertTrue(price_nodes, "La ficha nativa debe tener bloque de precio.")
        self.assertTrue(
            any(not self._has_class(node, "d-none") for node in price_nodes),
            "El modo nativo debe mostrar el bloque de precio.",
        )
        visible_text = self._visible_text(doc)
        expected_tokens = {f"{amount:.2f}", f"{amount:,.2f}"}
        expected_tokens |= {
            token.replace(",", "_").replace(".", ",").replace("_", ".")
            for token in list(expected_tokens)
        }
        self.assertTrue(
            any(token in visible_text for token in expected_tokens),
            f"El modo nativo debe mostrar el importe {amount}.",
        )
        add_wrap = doc.xpath("//div[@id='add_to_cart_wrap']")
        self.assertEqual(len(add_wrap), 1)
        self.assertFalse(
            self._has_class(add_wrap[0], "d-none"),
            "El modo nativo debe permitir añadir al carrito.",
        )
        self.assertTrue(
            self._jsonld_price_keys(response).intersection(
                {"offers", "price", "priceCurrency"}
            ),
            "El modo nativo debe conservar la oferta JSON-LD.",
        )
        if product_name:
            self.assertIn(product_name, response.text)

    def _assert_cart_add_creates_line(self, template, variant):
        self._cart_add(template, variant)
        lines = self.env["sale.order.line"].search([("product_id", "=", variant.id)])
        self.assertTrue(
            lines,
            "El modo nativo debe permitir crear una línea de carrito/pedido.",
        )
        return lines

    # === Pruebas verdes: anónimo, tarjeta, ficha, JSON-LD y carrito ===

    def test_anonymous_card_hides_internal_price_and_shows_contact(self):
        response = self.url_open("/shop", allow_redirects=False)
        self.assertEqual(response.status_code, 200)
        self._assert_card_hidden_and_contact(response, self.simple_product)

    def test_anonymous_product_page_hides_internal_price_and_shows_contact(self):
        response = self.url_open(self.simple_product.website_url, allow_redirects=False)
        self.assertEqual(response.status_code, 200)
        self._assert_product_page_hidden_and_contact(response, self.simple_product)

    def test_anonymous_cart_add_is_rejected(self):
        variant = self.simple_product.product_variant_id
        with self.assertRaises(JsonRpcException):
            self._cart_add(self.simple_product, variant)
        self._assert_no_cart_line(variant)

        response = self.url_open("/shop/cart", allow_redirects=False)
        self.assertEqual(response.status_code, 200)
        self._assert_no_amount(response.text, self.simple_product.list_price)
        self._assert_no_cart_line(variant)

    def test_sales_price_is_preserved_in_backend_sale(self):
        self.assertEqual(self.simple_product.list_price, 12345.67)
        partner = self.env["res.partner"].create({"name": "Cliente sintético VNT precios"})
        partner.property_product_pricelist = self.sales_pricelist
        order = self.env["sale.order"].create({
            "partner_id": partner.id,
            "order_line": [
                Command.create({
                    "product_id": self.simple_product.product_variant_id.id,
                    "product_uom_qty": 1.0,
                })
            ],
        })
        self.assertEqual(order.order_line.price_unit, 12345.67)
        self.assertEqual(self.website.prevent_sale, True)
        self.assertEqual(self.public_zero_pricelist.website_id, self.website)
        self.assertEqual(self.sales_pricelist.website_id.id, False)

    def test_zero_extra_color_variant_is_hidden_blocked_and_no_offer_jsonld(self):
        response = self.url_open(self.color_zero_product.website_url, allow_redirects=False)
        self.assertEqual(response.status_code, 200)
        self._assert_product_page_hidden_and_contact(response, self.color_zero_product)
        variant = self.color_zero_product.product_variant_ids[:1]
        self.assertTrue(variant)
        with self.assertRaises(JsonRpcException):
            self._cart_add(self.color_zero_product, variant)
        self._assert_no_cart_line(variant)

    def test_portal_with_own_non_website_pricelist_keeps_price_hidden_and_blocked(self):
        self._partner_pricelist_user("vnt_price_portal_sales", self.sales_pricelist)
        response = self.url_open(self.simple_product.website_url, allow_redirects=False)
        self.assertEqual(response.status_code, 200)
        self._assert_product_page_hidden_and_contact(response, self.simple_product)

        shop = self.url_open("/shop", allow_redirects=False)
        self.assertEqual(shop.status_code, 200)
        self._assert_card_hidden_and_contact(shop, self.simple_product)

        variant = self.simple_product.product_variant_id
        with self.assertRaises(JsonRpcException):
            self._cart_add(self.simple_product, variant)
        with self.assertRaises(JsonRpcException):
            self._cart_add(
                self.simple_product, variant, route="/shop/cart/quick_add"
            )
        self._assert_no_cart_line(variant)

    def test_internal_pricelist_cannot_be_selected_from_cart_url(self):
        response = self.url_open(
            f"/shop/change_pricelist/{self.sales_pricelist.id}",
            allow_redirects=False,
        )
        self.assertIn(response.status_code, (302, 303))
        page = self.url_open(self.simple_product.website_url, allow_redirects=False)
        self.assertEqual(page.status_code, 200)
        self._assert_product_page_hidden_and_contact(page, self.simple_product)

    # === Regresiones de catálogo solo cotización (opt-in activo) ===
    # Reincorporan las 5 sondas rojas de 8-precios-probes con los mismos
    # escenarios no triviales (extra de color 250 y tarifa propia de sitio del
    # portal a 12345.67), ahora exigiendo el comportamiento seguro del modo.

    def test_color_extra_variant_hidden_when_quote_only_active(self):
        self._enable_quote_only_mode()
        blue_ptav = self._blue_ptav()
        self.assertEqual(blue_ptav.price_extra, 250.0)
        response = self.url_open(self._blue_variant_url(), allow_redirects=False)
        self.assertEqual(response.status_code, 200)
        self._assert_product_page_hidden_and_contact(
            response, self.color_extra_product
        )
        visible_text = self._visible_text(self._doc(response))
        for token in ("250,00", "250.00"):
            self.assertNotIn(
                token,
                visible_text,
                "El extra de color no debe reactivar un importe visible.",
            )

    def test_color_extra_variant_cart_add_rejected_when_quote_only_active(self):
        self._enable_quote_only_mode()
        blue_ptav = self._blue_ptav()
        self.assertEqual(blue_ptav.price_extra, 250.0)
        blue_variant = self._blue_variant()
        with self.assertRaises(JsonRpcException):
            self._cart_add(self.color_extra_product, blue_variant)
        self._assert_no_cart_line(blue_variant)

    def test_color_extra_variant_jsonld_has_no_offer_when_quote_only_active(self):
        self._enable_quote_only_mode()
        blue_ptav = self._blue_ptav()
        self.assertEqual(blue_ptav.price_extra, 250.0)
        response = self.url_open(
            self.color_extra_product.website_url, allow_redirects=False
        )
        self.assertEqual(response.status_code, 200)
        self._assert_no_offer_jsonld(
            response, product_name=self.color_extra_product.name
        )
        variant_groups = [
            value
            for payload in self._jsonld_payloads(response)
            for _path, key, value in self._walk_json(payload)
            if key == "hasVariant"
        ]
        self.assertTrue(
            variant_groups and len(variant_groups[0]) >= 2,
            "El JSON-LD nativo debe seguir describiendo las variantes sin oferta.",
        )

    def test_portal_own_website_pricelist_hidden_when_quote_only_active(self):
        self._enable_quote_only_mode()
        own_website_pricelist = self._website_specific_pricelist(
            "VNT Tarifa propia de sitio portal regresión visible sintética",
            12345.67,
        )
        self.assertEqual(own_website_pricelist.website_id, self.website)
        user = self._partner_pricelist_user(
            "vnt_price_portal_site_reg", own_website_pricelist
        )
        self.assertEqual(
            user.partner_id.property_product_pricelist, own_website_pricelist
        )
        self.assertEqual(
            own_website_pricelist._get_product_price(self.simple_product, 1),
            12345.67,
            "La tarifa persistente no debe alterarse fuera del cálculo web.",
        )
        response = self.url_open(
            self.simple_product.website_url, allow_redirects=False
        )
        self.assertEqual(response.status_code, 200)
        self._assert_product_page_hidden_and_contact(
            response, self.simple_product
        )
        self.assertEqual(own_website_pricelist.item_ids.fixed_price, 12345.67)

    def test_portal_own_website_pricelist_cart_add_rejected_when_quote_only_active(self):
        self._enable_quote_only_mode()
        own_website_pricelist = self._website_specific_pricelist(
            "VNT Tarifa propia de sitio portal regresión compra sintética",
            12345.67,
        )
        self.assertEqual(own_website_pricelist.website_id, self.website)
        self._partner_pricelist_user(
            "vnt_price_portal_buy_reg", own_website_pricelist
        )
        variant = self.simple_product.product_variant_id
        with self.assertRaises(JsonRpcException):
            self._cart_add(self.simple_product, variant)
        with self.assertRaises(JsonRpcException):
            self._cart_add(
                self.simple_product, variant, route="/shop/cart/quick_add"
            )
        self._assert_no_cart_line(variant)

    # === Escenarios nativos preservados ===

    def test_quote_only_disabled_color_extra_stays_native(self):
        self.website.vanteras_catalog_group_by_model = False
        blue_ptav = self._blue_ptav()
        self.assertEqual(blue_ptav.price_extra, 250.0)
        blue_variant = self._blue_variant()
        response = self.url_open(self._blue_variant_url(), allow_redirects=False)
        self.assertEqual(response.status_code, 200)
        self._assert_native_visible_price(
            response, 250.0, product_name=self.color_extra_product.name
        )
        self._assert_cart_add_creates_line(self.color_extra_product, blue_variant)

    def test_quote_only_disabled_portal_own_website_pricelist_stays_native(self):
        self.website.vanteras_catalog_group_by_model = False
        own_website_pricelist = self._website_specific_pricelist(
            "VNT Tarifa propia de sitio nativo sintética", 12345.67
        )
        self._partner_pricelist_user(
            "vnt_price_portal_site_native", own_website_pricelist
        )
        variant = self.simple_product.product_variant_id
        response = self.url_open(
            self.simple_product.website_url, allow_redirects=False
        )
        self.assertEqual(response.status_code, 200)
        self._assert_native_visible_price(
            response, 12345.67, product_name=self.simple_product.name
        )
        self._assert_cart_add_creates_line(self.simple_product, variant)

    def test_non_vehicle_product_stays_native_when_quote_only_active(self):
        self._enable_quote_only_mode()
        non_vehicle = self._create_template(
            "VNT Precio Complemento No Vehiculo", False, list_price=777.77
        )
        self.public_zero_pricelist.write({
            "item_ids": [
                Command.create({
                    "applied_on": "1_product",
                    "product_tmpl_id": non_vehicle.id,
                    "compute_price": "fixed",
                    "fixed_price": 777.77,
                })
            ]
        })
        variant = non_vehicle.product_variant_id
        response = self.url_open(non_vehicle.website_url, allow_redirects=False)
        self.assertEqual(response.status_code, 200)
        self._assert_native_visible_price(
            response, 777.77, product_name=non_vehicle.name
        )
        self._assert_cart_add_creates_line(non_vehicle, variant)

    def test_internal_sale_stays_native_when_quote_only_active(self):
        self._enable_quote_only_mode()
        self.assertEqual(self.simple_product.list_price, 12345.67)
        self.assertEqual(
            self.sales_pricelist._get_product_price(self.simple_product, 1),
            12345.67,
        )
        partner = self.env["res.partner"].create({
            "name": "Cliente sintético VNT precios modo activo"
        })
        partner.property_product_pricelist = self.sales_pricelist
        order = self.env["sale.order"].create({
            "partner_id": partner.id,
            "order_line": [
                Command.create({
                    "product_id": self.simple_product.product_variant_id.id,
                    "product_uom_qty": 1.0,
                })
            ],
        })
        self.assertEqual(order.order_line.price_unit, 12345.67)
        self.assertEqual(self.simple_product.list_price, 12345.67)

    def test_quote_only_blocks_cart_and_quick_add_without_prevent_sale_and_nonzero_price(self):
        self._enable_quote_only_mode()
        self.website.prevent_sale = False
        self.public_zero_pricelist.item_ids.write({"fixed_price": 12345.67})
        self.env.flush_all()
        variant = self.simple_product.product_variant_id

        response = self.url_open(
            self.simple_product.website_url, allow_redirects=False
        )
        self.assertEqual(response.status_code, 200)
        self._assert_product_page_hidden_and_contact(
            response, self.simple_product
        )
        with self.assertRaises(JsonRpcException):
            self._cart_add(self.simple_product, variant)
        self._assert_no_cart_line(variant)

        own_website_pricelist = self._website_specific_pricelist(
            "VNT Tarifa propia sin prevent_sale sintética", 23456.78
        )
        self._partner_pricelist_user(
            "vnt_price_portal_no_prevent", own_website_pricelist
        )
        with self.assertRaises(JsonRpcException):
            self._cart_add(self.simple_product, variant)
        with self.assertRaises(JsonRpcException):
            self._cart_add(
                self.simple_product, variant, route="/shop/cart/quick_add"
            )
        self._assert_no_cart_line(variant)

    def test_card_hides_vehicle_price_without_prevent_sale_when_quote_only_active(self):
        self._enable_quote_only_mode()
        self.website.prevent_sale = False
        self.public_zero_pricelist.item_ids.write({"fixed_price": 12345.67})
        self.env.flush_all()

        response = self.url_open("/shop", allow_redirects=False)
        self.assertEqual(response.status_code, 200)
        self._assert_card_hidden_and_contact(response, self.simple_product)
        self._assert_no_fictitious_free_offer(response)

    def test_card_non_vehicle_stays_native_when_quote_only_active(self):
        self._enable_quote_only_mode()
        self.website.prevent_sale = False
        non_vehicle = self._create_template(
            "VNT Precio Complemento Tarjeta No Vehiculo", False, list_price=777.77
        )
        self.public_zero_pricelist.write({
            "item_ids": [
                Command.create({
                    "applied_on": "1_product",
                    "product_tmpl_id": non_vehicle.id,
                    "compute_price": "fixed",
                    "fixed_price": 777.77,
                })
            ]
        })
        self.env.flush_all()

        response = self.url_open("/shop", allow_redirects=False)
        self.assertEqual(response.status_code, 200)
        self._assert_native_card_price(response, non_vehicle, 777.77)

    def test_card_vehicle_stays_native_when_quote_only_disabled(self):
        self.website.write({
            "vanteras_catalog_group_by_model": False,
            "prevent_sale": False,
        })
        self.public_zero_pricelist.item_ids.write({"fixed_price": 12345.67})
        self.env.flush_all()

        response = self.url_open("/shop", allow_redirects=False)
        self.assertEqual(response.status_code, 200)
        self._assert_native_card_price(response, self.simple_product, 12345.67)

    def test_native_sale_price_with_website_pricelist_outside_catalog(self):
        self._enable_quote_only_mode()
        own_website_pricelist = self._website_specific_pricelist(
            "VNT Tarifa sitio venta nativa sintética", 12345.67
        )
        self.assertEqual(own_website_pricelist.website_id, self.website)

        # Direct pricelist calculation, portal/Sales and a sale order keep
        # the native price: only catalogue methods zero the web display.
        self.assertEqual(
            own_website_pricelist._get_product_price(self.simple_product, 1),
            12345.67,
        )
        partner = self.env["res.partner"].create({
            "name": "Cliente sintético VNT venta con website_id",
        })
        partner.property_product_pricelist = own_website_pricelist
        order = self.env["sale.order"].create({
            "partner_id": partner.id,
            "website_id": self.website.id,
            "order_line": [
                Command.create({
                    "product_id": self.simple_product.product_variant_id.id,
                    "product_uom_qty": 1.0,
                })
            ],
        })
        self.assertEqual(order.order_line.price_unit, 12345.67)
        self.assertEqual(
            own_website_pricelist._get_product_price(self.simple_product, 1),
            12345.67,
        )
        self.assertEqual(self.simple_product.list_price, 12345.67)

        fiscal = self.env["account.fiscal.position"]
        catalog_prices = self.simple_product._get_sales_prices(
            own_website_pricelist, fiscal, self.website
        )
        self.assertEqual(catalog_prices[self.simple_product.id]["price_reduce"], 0.0)
        catalog_info = self.simple_product._get_additional_combination_info(
            product_or_template=self.simple_product,
            quantity=1.0,
            uom=self.simple_product.uom_id,
            website=self.website,
            pricelist=own_website_pricelist,
            fiscal_position=fiscal,
        )
        self.assertEqual(catalog_info["price"], 0.0)
        self.assertTrue(catalog_info["hide_price"])

    def test_other_website_keeps_native_price_when_quote_only_active(self):
        self._enable_quote_only_mode()
        other_website = self.env["website"].create({
            "name": "Sitio sintético VNT precios otro",
            "domain": "vnt-precios-otro.test",
            "company_id": self.company.id,
            "ecommerce_access": "everyone",
            "shop_ppg": 10,
            "vanteras_catalog_group_by_model": False,
        })
        own_website_pricelist = self._website_specific_pricelist(
            "VNT Tarifa sitio otra web sintética", 12345.67
        )
        fiscal = self.env["account.fiscal.position"]

        other_prices = self.simple_product._get_sales_prices(
            own_website_pricelist, fiscal, other_website
        )
        self.assertEqual(
            other_prices[self.simple_product.id]["price_reduce"], 12345.67
        )
        other_info = self.simple_product._get_additional_combination_info(
            product_or_template=self.simple_product,
            quantity=1.0,
            uom=self.simple_product.uom_id,
            website=other_website,
            pricelist=own_website_pricelist,
            fiscal_position=fiscal,
        )
        self.assertEqual(other_info["price"], 12345.67)
        self.assertFalse(other_info["prevent_sale"])

        response = self.url_open(
            self.simple_product.website_url,
            headers={"Host": "vnt-precios-otro.test"},
            allow_redirects=False,
        )
        self.assertEqual(response.status_code, 200)
        self._assert_native_visible_price(
            response, 12345.67, product_name=self.simple_product.name
        )
        self.assertNotIn("wa.me/", response.text)

    # === Sondas rojas recincorporadas: helpers de tarifa propia de sitio ===

    def _website_specific_pricelist(self, name, price):
        return self.env["product.pricelist"].create({
            "name": name,
            "website_id": self.website.id,
            "company_id": self.company.id,
            "currency_id": self.company.currency_id.id,
            "selectable": False,
            "item_ids": [
                Command.create({
                    "applied_on": "3_global",
                    "compute_price": "fixed",
                    "fixed_price": price,
                })
            ],
        })
