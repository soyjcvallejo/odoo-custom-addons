# Part of website_vanteras_catalog. See LICENSE file for full copyright and licensing details.
"""Pruebas HttpCase de superficies comerciales con precios sintéticos.

Bloque 8 · archivo integrado en ``website_vanteras_catalog/tests``. Las pruebas
son transaccionales (``@tagged("post_install", "-at_install")`` + rollback de
la transacción de prueba) y trabajan únicamente con datos sintéticos con
prefijo ``VNT Superficie``.

No se confirma ninguna transacción (``commit``), no se escribe configuración
global persistente (``res.config.settings``, ``ir.config_parameter``,
``res.groups``) y no se realizan peticiones fuera del servidor local de
pruebas. Los interruptores de grupos de funcionalidad (comparador, feed GMC y
tarifas por sitio) se simulan sobre el método de solo lectura
``res.groups._is_feature_enabled`` dentro del proceso de prueba. Las escrituras
de campos del sitio de pruebas y de la tarifa pública sintética viven en la
transacción de prueba y se revierten al terminar cada test.

Qué cubren (ids S1..S7 de ``control-web/8-precios-superficies.md``)
-------------------------------------------------------------------
S1  Búsqueda global: página ``/website/search`` y RPC
    ``/website/snippet/autocomplete``. El vehículo no publica importe en
    ``search_item_metadata``; el producto de control no vehicular sí lo publica.
    Se repite con ``ecommerce_access='logged_in'`` y anónimo: no debe existir
    bucket de productos.
S2  Búsqueda global: ``min_price``/``max_price`` y ``order='list_price desc'``
    no deben cambiar el conjunto ni el orden respecto a la llamada sin
    parámetros. El RPC se neutraliza en modo cotización desde
    ``website_vanteras_catalog`` y otro sitio sin opt-in conserva el criterio
    nativo por ``list_price``.
S3  Comparador: HTML ``/shop/compare`` y RPC ``/shop/compare/get_product_data``,
    con el grupo ``website_sale.group_product_price_comparison`` apagado y
    encendido. Sin importes, sin «0,00», sin botón de compra y CTA «Contact Us»;
    el RPC devuelve ``hide_price=True``, ``price=0`` y no devuelve
    ``strikethrough_price``.
S4  Feed GMC ``/gmc.xml``: 404 sin grupo ``website_sale.group_product_feed``;
    con grupo y ``product.feed`` sintético (creado en la transacción), el
    vehículo solo cotización queda fuera de ``<item>`` y el producto de control
    no vehicular sigue presente.
S5  Snippets dinámicos de productos vía ``/website/snippet/filters`` con el
    filtro ``website_sale.dynamic_filter_all_products`` y la plantilla
    ``website_sale.dynamic_filter_template_product_product_products_item``:
    tarjeta del vehículo sin ``name="product_price"``, sin «Bs»/«0,00», sin
    botón ``add_to_cart`` y con el CTA nativo «Contact Us» (``origen=web`` y
    ``subject``); el producto de control conserva precio y botón de compra. Con
    ``ecommerce_access='logged_in'`` y anónimo la lista de tarjetas queda vacía.
S6  Compra desde snippet: ``/shop/cart/add`` y ``/shop/cart/quick_add`` con el
    vehículo en modo opt-in y ``prevent_sale=False`` se rechazan sin crear
    ``sale.order.line``.
S7  Guardas conocidas con opt-in activo: variante de color con
    ``price_extra=250`` y portal con tarifa propia de sitio. Deben permanecer
    ocultas y bloqueadas en búsqueda, comparador y snippet. Los límites del
    modo nativo (sin opt-in) para esos dos casos ya están evidenciados en
    ``control-web/8-precios-probes/test_prices_native_rojas.py`` y en
    ``control-web/8-precios-resultado.md``; aquí NO se duplican como sondas
    rojas para no hacer fallar la suite nativa.

Cobertura opt-in y nativo
-------------------------
Cada superficie se prueba en dos variantes transaccionales del mismo sitio de
pruebas (el primer ``website`` de la base):

* **Nativo**: ``prevent_sale=True``, ``prevent_sale_for='zero_price'``,
  ``vanteras_catalog_group_by_model=False`` y tarifa pública fija 0 asignada al
  sitio (regla global 0 + regla por producto 4321,00 para el control).
* **Opt-in**: ``vanteras_catalog_group_by_model=True``, ``prevent_sale=False`` y
  la regla global de la tarifa pública pasa a 12345,67. Así el importe sería
  visible de forma nativa y solo la política «solo cotización» del módulo lo
  oculta; es la prueba exigente del opt-in.

Los tests nativos validan el mecanismo nativo de Odoo 20 y los tests
``*_optin_*`` / guardas ``*_optin`` son regresiones del modo activado; ambos
comparten helpers, pero las aserciones del modo activado no se rebajan.

Aislamiento y límites de lo no ejecutado
----------------------------------------
* No se despublica ni se modifica ningún producto existente de la base (a
  diferencia de ``test_prices_native.py``, que despublica todo el catálogo
  publicado dentro de la transacción). El aislamiento se hace por prefijo
  único ``VNT Superficie`` (búsqueda y snippet) y por IDs sintéticos explícitos
  (comparador, feed, carrito).
* La búsqueda y el snippet se restringen al prefijo; por ello el producto de
  control no vehicular aparece con su precio y se exige que lo siga mostrando
  (prueba de que el mecanismo no se rompió globalmente).
* El feed GMC y el snippet pueden incluir otros productos reales publicados en
  la base de pruebas; las aserciones solo miran los IDs/nombres sintéticos.
* Los tests asumen ``website_sale`` (comparador, feed, snippets y buscador
  global vienen en él), ``product_vehicle`` (marca/modelo de vehículo) y
  ``website_vanteras_catalog`` instalados, y un sitio web en la base.
* No se ha ejecutado Odoo, Docker, Git ni red. Riesgos a comprobar en la
  primera ejecución real (no verificables sin arrancar Odoo):
  - Los grupos de funcionalidad se activan/desactivan parcheando
    ``res.groups._is_feature_enabled`` en proceso; el HTTP de ``HttpCase``
    corre en el mismo proceso, pero conviene confirmar que la primera
    ejecución real no usa un servidor externo al proceso de pruebas.
  - ``env.invalidate_all()`` tras cambiar ajustes del sitio y la tarifa evita
    cachés de ``_has_group``/``_is_feature_enabled`` dentro del mismo test.
  - El HTML del comparador identifica la columna por el texto del ``<h6>`` con
    ``display_name``; el de búsqueda, por ``image_url``
    (``product.template/<id>/image_128``); el snippet, por ``aria-label``.
  - El importe se comprueba con la lista de formatos habituales
    (``12345.67``/``12,345.67``/``12.345,67``/``12345,67``) más «0,00»/«0.00»;
    no se fija el símbolo de moneda de la base.
  - El sitio de pruebas es el primer ``website`` de la base y se le escriben
    campos de configuración dentro de la transacción; si se ejecutara fuera
    del rollback de ``HttpCase`` habría que crear un sitio sintético con
    ``Host`` propio.

Integración futura (no realizada aquí)
--------------------------------------
1. Copiar este archivo a ``website_vanteras_catalog/tests/test_prices_surfaces.py``.
2. Añadir ``from . import test_prices_surfaces`` a
   ``website_vanteras_catalog/tests/__init__.py``.
3. Ejecutar con el comando de ``control-web/8-precios-resultado.md``
   (``--test-tags /website_vanteras_catalog`` sobre la base ``devel``).
"""

import re
from contextlib import contextmanager
from copy import deepcopy
from unittest.mock import patch
from urllib.parse import parse_qsl, urlencode, urlsplit

from lxml import etree, html as lxml_html

from odoo import Command
from odoo.tests import HttpCase, JsonRpcException, tagged
from odoo.tests.common import new_test_user


PREFIX = "VNT Superficie"
CONTACT_URL = "https://example.test/cotizar?origen=web"
SNIPPET_TEMPLATE_KEY = (
    "website_sale.dynamic_filter_template_product_product_products_item"
)
GMC_NS = {"g": "http://base.google.com/ns/1.0"}
GLOBAL_PRICE_NATIVE = 0.0
GLOBAL_PRICE_OPTIN = 12345.67
CONTROL_PRICE = 4321.00
TEMPLATE_MARKER_RE = re.compile(r"product\.template/(\d+)/image_128")
GROUP_PRICELIST = "product.group_product_pricelist"
GROUP_COMPARISON = "website_sale.group_product_price_comparison"
GROUP_FEED = "website_sale.group_product_feed"


@tagged("post_install", "-at_install")
class TestWebsiteVanterasPricesSurfaces(HttpCase):
    """Superficies comerciales (búsqueda, comparador, feed, snippets) con precios sintéticos.

    Todo vive en la transacción de prueba; no se tocan datos reales ni se
    despublica el catálogo existente. Ver el docstring del módulo para alcance,
    sondas rojas esperadas (S2) y límites de las pruebas no ejecutadas.
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.website = cls.env["website"].search([], order="id", limit=1)
        if not cls.website:
            raise AssertionError("Debe existir un sitio web en la base de pruebas.")
        cls.company = cls.website.company_id or cls.env.company

        # El grupo de tarifas por sitio puede estar apagado en la base de
        # desarrollo. Se simula encendido sin modificar res.groups (evita
        # escribir configuración persistente incluso dentro de la transacción).
        groups_model = type(cls.env["res.groups"])
        original_is_feature_enabled = groups_model._is_feature_enabled

        def _force_pricelist_enabled(groups, group_reference):
            if group_reference == GROUP_PRICELIST:
                return True
            return original_is_feature_enabled(groups, group_reference)

        cls.enterClassContext(
            patch.object(
                groups_model,
                "_is_feature_enabled",
                _force_pricelist_enabled,
            )
        )

        # Tarifa pública del sitio: regla global (0 nativo / 12345,67 opt-in) y
        # regla por producto para el control no vehicular (4321,00).
        cls.public_pricelist = cls.env["product.pricelist"].create({
            "name": "VNT Superficie Web pública sintética",
            "website_id": cls.website.id,
            "company_id": cls.company.id,
            "currency_id": cls.company.currency_id.id,
            "selectable": False,
            "sequence": 16,
            "item_ids": [
                Command.create({
                    "applied_on": "3_global",
                    "compute_price": "fixed",
                    "fixed_price": GLOBAL_PRICE_NATIVE,
                }),
            ],
        })
        cls.global_price_item = cls.public_pricelist.item_ids.filtered(
            lambda item: item.applied_on == "3_global"
        )

        brand = cls.env["product.vehicle.brand"].create({
            "name": "Marca sintética VNT superficies",
        })
        model = cls.env["product.vehicle.model"].create({
            "name": "Modelo sintético VNT superficies",
            "brand_id": brand.id,
        })

        cls.vehicle_simple = cls._create_template(
            f"{PREFIX} Coche Simple", model, list_price=12345.67
        )
        cls.color_attribute = cls.env["product.attribute"].create({
            "name": "Color VNT superficies",
            "display_type": "color",
            "create_variant": "always",
            "value_ids": [
                Command.create({
                    "name": "Rojo VNT superficies",
                    "html_color": "#CD5C5C",
                    "sequence": 1,
                }),
                Command.create({
                    "name": "Azul VNT superficies",
                    "html_color": "#4169E1",
                    "sequence": 2,
                }),
            ],
        })
        cls.color_zero_product = cls._create_color_template(
            f"{PREFIX} Color Sin Extra", model, list_price=22345.67,
            blue_extra=0.0,
        )
        cls.color_extra_product = cls._create_color_template(
            f"{PREFIX} Color Con Extra", model, list_price=32345.67,
            blue_extra=250.0,
        )
        cls.control_product = cls._create_template(
            f"{PREFIX} Complemento No Vehiculo", False, list_price=CONTROL_PRICE
        )

        cls.public_pricelist.write({
            "item_ids": [
                Command.create({
                    "applied_on": "1_product",
                    "product_tmpl_id": cls.control_product.id,
                    "compute_price": "fixed",
                    "fixed_price": CONTROL_PRICE,
                }),
            ],
        })
        cls.env.flush_all()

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
        for ptav in template.attribute_line_ids.product_template_value_ids:
            ptav.price_extra = blue_extra if ptav.name == "Azul VNT superficies" else 0.0
        return template

    def setUp(self):
        super().setUp()
        self.authenticate(None, None)

    # === Variantes de configuración ===

    def _write_public_price(self, amount):
        self.global_price_item.write({"fixed_price": amount})
        self.env.flush_all()
        self.env.invalidate_all()

    def _configure_site(self, global_price, prevent_sale, group_by_model):
        self._write_public_price(global_price)
        self.website.write({
            "ecommerce_access": "everyone",
            "prevent_sale": prevent_sale,
            "prevent_sale_for": "zero_price",
            "contact_us_link_url": CONTACT_URL,
            "vanteras_catalog_group_by_model": group_by_model,
        })
        self.env.flush_all()
        self.env.invalidate_all()

    def _use_native(self):
        """Variante nativa: tarifa pública 0 + prevent_sale zero_price, sin opt-in."""
        self._configure_site(GLOBAL_PRICE_NATIVE, True, False)

    def _use_optin(self):
        """Variante opt-in: precio público no nulo y prevent_sale apagado; solo el módulo oculta."""
        self._configure_site(GLOBAL_PRICE_OPTIN, False, True)

    def _set_ecommerce_access(self, value):
        self.website.write({"ecommerce_access": value})
        self.env.flush_all()
        self.env.invalidate_all()

    @contextmanager
    def _feature_enabled(self, group_xmlid, enabled):
        """Simula un grupo de funcionalidad sin escribir res.groups ni ajustes."""
        groups_model = type(self.env["res.groups"])
        original_is_feature_enabled = groups_model._is_feature_enabled

        def _is_feature_enabled(groups, group_reference):
            if group_reference == group_xmlid:
                return bool(enabled)
            return original_is_feature_enabled(groups, group_reference)

        with patch.object(
            groups_model, "_is_feature_enabled", _is_feature_enabled
        ):
            yield

    # === Helpers generales ===

    def _doc(self, response):
        return lxml_html.fromstring(response.text)

    def _visible_text(self, node):
        clone = deepcopy(node)
        for hidden in clone.xpath(
            "//*[contains(concat(' ', normalize-space(@class), ' '), ' d-none ')]"
        ):
            hidden.drop_tree()
        return " ".join(clone.text_content().split())

    def _html_text(self, value):
        if not value:
            return ""
        return " ".join(
            lxml_html.fromstring(f"<div>{value}</div>").text_content().split()
        )

    def _forbidden_amounts(self, amount):
        fixed = f"{amount:.2f}"
        thousands_comma = f"{amount:,.2f}"
        thousands_dot = (
            thousands_comma.replace(",", "_").replace(".", ",").replace("_", ".")
        )
        no_thousands_comma = fixed.replace(".", ",")
        return {
            fixed,
            thousands_comma,
            thousands_dot,
            no_thousands_comma,
            str(int(amount)),
        }

    def _assert_no_amount(self, html_or_text, amount):
        for token in self._forbidden_amounts(amount):
            self.assertNotIn(
                token,
                html_or_text,
                f"No debe mostrarse el importe interno {amount} ({token}).",
            )

    def _assert_no_amounts(self, html_or_text, amounts):
        for amount in sorted(set(amounts)):
            self._assert_no_amount(html_or_text, amount)

    def _assert_no_free_token(self, text):
        for token in ("0,00", "0.00", "Gratis", "Free"):
            self.assertNotIn(token, text, "No debe presentarse una oferta gratuita.")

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
        parsed = urlsplit(expected)
        self.assertEqual(parsed.scheme, "https")
        self.assertEqual(parsed.netloc, "example.test")
        self.assertEqual(parsed.path, "/cotizar")
        query = dict(parse_qsl(parsed.query))
        self.assertEqual(query.get("origen"), "web")
        self.assertEqual(query.get("subject"), display_name)
        return links[0]

    # === Búsqueda global ===

    def _autocomplete(self, term=None, options=None, order=None):
        params = {
            "search_type": "products",
            "term": PREFIX if term is None else term,
            "options": options or {},
            "limit": 16,
        }
        if order:
            params["order"] = order
        return self.make_jsonrpc_request("/website/snippet/autocomplete", params)

    def _search_items(self, data):
        bucket = ((data or {}).get("results") or {}).get("product_template") or {}
        return bucket.get("data") or []

    def _item_for_template(self, items, template):
        marker = f"product.template/{template.id}/image_128"
        matches = [
            item for item in items if marker in (item.get("image_url") or "")
        ]
        self.assertEqual(
            len(matches), 1,
            f"Debe haber un resultado de búsqueda para {template.name}: {items}",
        )
        return matches[0]

    def _template_ids_from_items(self, items):
        ids = []
        for item in items:
            match = TEMPLATE_MARKER_RE.search(item.get("image_url") or "")
            if match:
                ids.append(int(match.group(1)))
        return ids

    def _search_response(self):
        response = self.url_open(
            "/website/search?" + urlencode({
                "search": PREFIX,
                "search_type": "products",
            }),
            allow_redirects=False,
        )
        self.assertEqual(response.status_code, 200)
        return response

    def _search_result_for_template(self, doc, template):
        results = doc.xpath(
            "//li[contains(concat(' ', normalize-space(@class), ' '), "
            "' o_search_result_item ')]"
            f"[.//img[contains(@src, 'product.template/{template.id}/image_128')]]"
        )
        self.assertEqual(
            len(results), 1,
            f"Debe haber un único resultado de página para {template.name}.",
        )
        return results[0]

    def _search_baseline_ids(self):
        baseline = self._template_ids_from_items(
            self._search_items(self._autocomplete())
        )
        self.assertLessEqual(
            {self.vehicle_simple.id, self.control_product.id},
            set(baseline),
            f"La búsqueda base debe devolver los productos sintéticos: {baseline}",
        )
        return baseline

    def _assert_hidden_in_search(self, template, amount, data=None):
        if data is None:
            data = self._autocomplete()
        item = self._item_for_template(self._search_items(data), template)
        metadata = item.get("search_item_metadata") or ""
        self.assertEqual(
            metadata, "",
            f"El resultado de búsqueda no debe publicar importe para "
            f"{template.name}: {item}",
        )
        self.assertNotIn("Bs", metadata)
        self.assertEqual(self._html_text(item.get("name") or ""), template.name)
        self.assertTrue(item.get("website_url"))

        response = self._search_response()
        result = self._search_result_for_template(self._doc(response), template)
        text = self._visible_text(result)
        self.assertIn(template.name, text)
        self._assert_no_amounts(text, {amount, template.list_price})
        self._assert_no_free_token(text)
        self.assertFalse(
            result.xpath(".//span[contains(@class, 'smaller')]"),
            "La página de resultados no debe añadir metadatos de precio al vehículo.",
        )

    def _assert_control_visible_in_search(self, amount, data=None):
        if data is None:
            data = self._autocomplete()
        control = self._item_for_template(
            self._search_items(data), self.control_product
        )
        metadata_text = self._html_text(control.get("search_item_metadata") or "")
        self.assertTrue(
            metadata_text,
            "El producto de control debe seguir publicando su precio en la búsqueda.",
        )
        self.assertTrue(
            any(token in metadata_text for token in self._forbidden_amounts(amount)),
            f"El producto de control debe mostrar {amount}: {metadata_text!r}",
        )

    def _assert_search_hides_and_control_visible(self, amount):
        data = self._autocomplete()
        self._assert_hidden_in_search(self.vehicle_simple, amount, data=data)
        self._assert_control_visible_in_search(CONTROL_PRICE, data=data)

    def test_search_global_native_hides_vehicle_price(self):
        self._use_native()
        self._assert_search_hides_and_control_visible(12345.67)

    def test_search_global_optin_hides_vehicle_price_without_prevent_sale(self):
        self._use_optin()
        self.assertFalse(self.website.prevent_sale)
        self.assertEqual(self.global_price_item.fixed_price, GLOBAL_PRICE_OPTIN)
        self._assert_search_hides_and_control_visible(12345.67)

    def test_search_global_restricted_access_omits_product_bucket(self):
        self._use_optin()
        self._set_ecommerce_access("logged_in")
        data = self._autocomplete()
        self.assertNotIn(
            "product_template",
            data.get("results") or {},
            "Sin acceso ecommerce no debe existir bucket de productos.",
        )
        response = self._search_response()
        self.assertNotIn(
            f"product.template/{self.vehicle_simple.id}/image_128",
            response.text,
            "La página de búsqueda no debe renderizar el vehículo a anónimos.",
        )

    def test_search_global_price_range_does_not_filter_by_internal_price(self):
        """S2 · El rango por list_price no altera el conjunto en modo cotización."""
        self._use_optin()
        baseline = self._search_baseline_ids()
        for options in (
            {"min_price": 12340, "max_price": 12350},
            {"min_price": 1, "max_price": 100},
        ):
            with self.subTest(options=options):
                items = self._search_items(self._autocomplete(options=options))
                self.assertEqual(
                    self._template_ids_from_items(items),
                    baseline,
                    "El rango por precio interno no debe alterar el conjunto de "
                    f"resultados de la búsqueda global (options={options}).",
                )

    def test_search_global_price_sort_does_not_reorder_by_internal_price(self):
        """S2 · El orden por list_price no altera el orden en modo cotización."""
        self._use_optin()
        baseline = self._search_baseline_ids()
        ordered = self._template_ids_from_items(
            self._search_items(self._autocomplete(order="list_price desc"))
        )
        self.assertEqual(
            ordered,
            baseline,
            "El orden por list_price no debe alterar el orden relativo de la "
            "búsqueda global.",
        )

    def test_search_global_site_without_quote_mode_keeps_native_price_criteria(self):
        """Otro sitio (sin opt-in) conserva el filtro y orden nativos por list_price."""
        self._use_native()
        self.assertFalse(self.website.vanteras_catalog_group_by_model)
        filtered = self._template_ids_from_items(
            self._search_items(
                self._autocomplete(options={"min_price": 12340, "max_price": 12350})
            )
        )
        self.assertEqual(
            filtered,
            [self.vehicle_simple.id],
            "Sin opt-in el rango por list_price debe seguir filtrando nativamente.",
        )
        ordered = self._template_ids_from_items(
            self._search_items(self._autocomplete(order="list_price asc"))
        )
        self.assertEqual(
            ordered,
            [
                self.control_product.id,
                self.vehicle_simple.id,
                self.color_zero_product.id,
                self.color_extra_product.id,
            ],
            "Sin opt-in el orden por list_price debe seguir aplicándose nativamente.",
        )

    # === Comparador ===

    def _compare_doc(self, variants):
        ids = ",".join(str(variant.id) for variant in variants)
        response = self.url_open(
            f"/shop/compare?products={ids}", allow_redirects=False
        )
        self.assertEqual(
            response.status_code, 200,
            "La ruta pública del comparador debe responder.",
        )
        return self._doc(response)

    def _compare_column(self, doc, name_fragment):
        columns = doc.xpath(
            "//div[@id='o_comparelist_table']"
            "//li[contains(concat(' ', normalize-space(@class), ' '), "
            "' o_wsale_compare_table_column ')]"
            f"[.//h6[contains(normalize-space(.), '{name_fragment}')]]"
        )
        self.assertEqual(
            len(columns), 1,
            f"Debe haber una columna de comparador para {name_fragment}.",
        )
        return columns[0]

    def _compare_rpc(self, variants):
        data = self.make_jsonrpc_request(
            "/shop/compare/get_product_data",
            {"product_ids": [variant.id for variant in variants]},
        )
        return {item["id"]: item for item in data}

    def _assert_hidden_in_compare(self, template, variant, amount):
        doc = self._compare_doc([variant, self.control_product.product_variant_id])
        column = self._compare_column(doc, template.name)
        text = self._visible_text(column)
        self._assert_no_amounts(text, {amount, template.list_price, variant.lst_price})
        self._assert_no_free_token(text)
        self.assertFalse(
            column.xpath(".//button[@name='add_to_cart']"),
            "El comparador no debe ofrecer Add to Cart para el vehículo.",
        )
        self.assertTrue(
            column.xpath(".//a[contains(@href, 'example.test/cotizar')]"),
            "El comparador debe ofrecer el CTA Contact Us del vehículo.",
        )

        data = self._compare_rpc([variant])
        item = data[variant.id]
        self.assertTrue(item["hide_price"])
        self.assertEqual(item["price"], 0.0)
        self.assertNotIn(
            "strikethrough_price", item,
            "El RPC del comparador no debe exponer precio tachado.",
        )

        # El control no vehicular conserva el comportamiento nativo. No se fija
        # su importe porque con un portal autenticado su tarifa propia puede
        # cambiar el precio mostrado.
        control_column = self._compare_column(doc, self.control_product.name)
        control_text = self._visible_text(control_column)
        self.assertRegex(
            control_text,
            r"\d",
            f"El control no vehicular debe conservar su precio en el comparador: "
            f"{control_text!r}",
        )
        self.assertTrue(
            control_column.xpath(".//button[@name='add_to_cart']"),
            "El control no vehicular debe conservar Add to Cart en el comparador.",
        )

    def _assert_compare_hides_for_both_group_states(self):
        variant = self.vehicle_simple.product_variant_id
        for enabled in (False, True):
            with self.subTest(group_product_price_comparison=enabled):
                with self._feature_enabled(GROUP_COMPARISON, enabled):
                    self._assert_hidden_in_compare(
                        self.vehicle_simple, variant, 12345.67
                    )

    def test_compare_native_hides_vehicle_price(self):
        self._use_native()
        self._assert_compare_hides_for_both_group_states()

    def test_compare_optin_hides_vehicle_price_without_prevent_sale(self):
        self._use_optin()
        self._assert_compare_hides_for_both_group_states()

    # === Feed GMC ===

    def _create_feed(self):
        feed = self.env["product.feed"].create({
            "name": "VNT Superficie Feed sintético",
            "website_id": self.website.id,
        })
        feed.action_invalidate_cache()
        self.env.flush_all()
        return feed

    def _feed_item_ids(self, feed):
        response = self.url_open(
            f"/gmc.xml?feed_id={feed.id}&access_token={feed.access_token}"
        )
        self.assertEqual(
            response.status_code, 200,
            "Con el grupo de feed activo la ruta debe servir el XML.",
        )
        root = etree.fromstring(response.content)
        return {node.text for node in root.xpath("//item/g:id", namespaces=GMC_NS)}

    def _assert_feed_excludes_vehicle(self, feed):
        with self._feature_enabled(GROUP_FEED, True):
            item_ids = self._feed_item_ids(feed)
        vehicle_ids = {
            str(variant.id)
            for variant in self.vehicle_simple.product_variant_ids
        }
        self.assertFalse(
            vehicle_ids & item_ids,
            f"El vehículo solo cotización no debe aparecer en <item>: {item_ids}",
        )
        control_ids = {
            str(variant.id)
            for variant in self.control_product.product_variant_ids
        }
        self.assertLessEqual(
            control_ids, item_ids,
            "El producto de control no vehicular debe seguir en el feed.",
        )

    def test_feed_returns_404_when_group_disabled(self):
        self._use_native()
        feed = self._create_feed()
        with self._feature_enabled(GROUP_FEED, False):
            response = self.url_open(
                f"/gmc.xml?feed_id={feed.id}&access_token={feed.access_token}"
            )
        self.assertEqual(
            response.status_code, 404,
            "Sin el grupo website_sale.group_product_feed el feed debe ser 404.",
        )

    def test_feed_native_excludes_vehicle_and_keeps_control(self):
        self._use_native()
        self._assert_feed_excludes_vehicle(self._create_feed())

    def test_feed_optin_excludes_vehicle_without_prevent_sale(self):
        self._use_optin()
        self._assert_feed_excludes_vehicle(self._create_feed())

    # === Snippets dinámicos de productos ===

    def _snippet_cards(self, search_domain=None):
        params = {
            "filter_id": self.env.ref(
                "website_sale.dynamic_filter_all_products"
            ).id,
            "template_key": SNIPPET_TEMPLATE_KEY,
            "limit": 16,
        }
        if search_domain is not None:
            params["search_domain"] = search_domain
        fragments = self.make_jsonrpc_request("/website/snippet/filters", params)
        return [lxml_html.fromstring(fragment) for fragment in fragments]

    def _snippet_domain(self):
        return [["name", "ilike", PREFIX]]

    def _snippet_card(self, cards, name_fragment):
        matches = [
            card for card in cards
            if name_fragment in (card.get("aria-label") or "")
        ]
        self.assertEqual(
            len(matches), 1,
            f"Debe haber una tarjeta de snippet para {name_fragment}: "
            f"{[card.get('aria-label') for card in cards]}",
        )
        return matches[0]

    def _assert_hidden_in_snippet(self, template, amount, name_fragment=None, cards=None):
        if cards is None:
            cards = self._snippet_cards(self._snippet_domain())
        card = self._snippet_card(cards, name_fragment or template.name)
        text = self._visible_text(card)
        self._assert_no_amounts(text, {amount, template.list_price})
        self._assert_no_free_token(text)
        self.assertFalse(
            card.xpath(".//*[@name='product_price']"),
            "La tarjeta del vehículo no debe renderizar product_price.",
        )
        self.assertFalse(
            card.xpath(".//button[@name='add_to_cart']"),
            "La tarjeta del vehículo no debe ofrecer Add to Cart.",
        )
        self._assert_contact_link(card, template.product_variant_id)
        return card

    def _assert_control_visible_in_snippet(self, cards=None):
        if cards is None:
            cards = self._snippet_cards(self._snippet_domain())
        card = self._snippet_card(cards, self.control_product.name)
        price_nodes = card.xpath(".//*[@name='product_price']")
        self.assertTrue(
            price_nodes,
            "El control no vehicular debe conservar product_price en el snippet.",
        )
        text = self._visible_text(card)
        self.assertTrue(
            any(token in text for token in self._forbidden_amounts(CONTROL_PRICE)),
            f"El control no vehicular debe mostrar {CONTROL_PRICE}: {text!r}",
        )
        self.assertTrue(
            card.xpath(".//button[@name='add_to_cart']"),
            "El control no vehicular debe conservar Add to Cart en el snippet.",
        )

    def _assert_snippet_hides_and_control_visible(self, amount):
        cards = self._snippet_cards(self._snippet_domain())
        self._assert_hidden_in_snippet(self.vehicle_simple, amount, cards=cards)
        self._assert_control_visible_in_snippet(cards=cards)

    def test_snippet_native_hides_vehicle_price_and_buy_cta(self):
        self._use_native()
        self._assert_snippet_hides_and_control_visible(12345.67)

    def test_snippet_optin_hides_vehicle_price_and_buy_cta(self):
        self._use_optin()
        self._assert_snippet_hides_and_control_visible(12345.67)

    def test_snippet_hides_products_for_anonymous_when_access_restricted(self):
        self._use_optin()
        self._set_ecommerce_access("logged_in")
        self.assertEqual(
            self._snippet_cards(self._snippet_domain()),
            [],
            "Con acceso restringido el snippet no debe devolver productos a anónimos.",
        )

    # === S6 · Compra desde snippet / carrito ===

    def test_snippet_cart_add_rejected_when_optin_without_prevent_sale(self):
        self._use_optin()
        template = self.vehicle_simple
        variant = template.product_variant_id
        params = {
            "product_template_id": template.id,
            "product_id": variant.id,
            "quantity": 1,
        }
        # Anónimo: /shop/cart/add rechaza y no crea línea.
        with self.assertRaises(JsonRpcException):
            self.make_jsonrpc_request("/shop/cart/add", params)
        # quick_add exige auth="user": se repite con un portal sintético sin
        # tarifa propia, que recibe la tarifa pública del sitio (no nula).
        portal = new_test_user(
            self.env,
            login="vnt_superficie_buyer",
            password="vnt_superficie_buyer",
            groups="base.group_portal",
        )
        self.env.flush_all()
        self.authenticate(portal.login, "vnt_superficie_buyer")
        with self.assertRaises(JsonRpcException):
            self.make_jsonrpc_request("/shop/cart/add", params)
        with self.assertRaises(JsonRpcException):
            self.make_jsonrpc_request("/shop/cart/quick_add", params)
        lines = self.env["sale.order.line"].search([
            ("product_id", "=", variant.id),
        ])
        self.assertFalse(
            lines,
            "No debe crearse ninguna línea de carrito/pedido para el vehículo.",
        )

    # === S7 · Guardas conocidas con opt-in activo ===

    def _blue_ptav(self):
        blue_pav = self.color_attribute.value_ids.filtered(
            lambda value: value.name == "Azul VNT superficies"
        )
        return (
            self.color_extra_product.attribute_line_ids.product_template_value_ids
            .filtered(lambda ptav: ptav.product_attribute_value_id == blue_pav)
        )

    def _blue_variant(self):
        variant = self.color_extra_product._get_variant_for_combination(
            self._blue_ptav()
        )
        self.assertTrue(variant)
        return variant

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
                }),
            ],
        })

    def test_guard_color_extra_vehicle_stays_hidden_in_surfaces_optin(self):
        self._use_optin()
        template = self.color_extra_product
        blue_ptav = self._blue_ptav()
        self.assertEqual(blue_ptav.price_extra, 250.0)
        blue_variant = self._blue_variant()

        # Búsqueda: sin metadatos de precio y sin importe en la página.
        self._assert_hidden_in_search(template, GLOBAL_PRICE_OPTIN)

        # Comparador: sin importes ni compra (con el grupo apagado).
        with self._feature_enabled(GROUP_COMPARISON, False):
            self._assert_hidden_in_compare(template, blue_variant, GLOBAL_PRICE_OPTIN)

        # Snippet: todas las tarjetas del producto quedan sin precio ni compra.
        cards = self._snippet_cards(self._snippet_domain())
        matches = [
            card for card in cards
            if template.name in (card.get("aria-label") or "")
        ]
        self.assertTrue(
            matches,
            "Debe haber tarjetas de snippet para la variante con extra.",
        )
        for card in matches:
            text = self._visible_text(card)
            self._assert_no_amounts(text, {
                GLOBAL_PRICE_OPTIN,
                template.list_price,
                250.0,
                GLOBAL_PRICE_OPTIN + 250.0,
            })
            self.assertFalse(card.xpath(".//*[@name='product_price']"))
            self.assertFalse(card.xpath(".//button[@name='add_to_cart']"))

    def test_guard_portal_own_website_pricelist_stays_hidden_in_surfaces_optin(self):
        self._use_optin()
        own_pricelist = self._website_specific_pricelist(
            "VNT Superficie Tarifa propia portal sintética", 12345.67
        )
        self.assertEqual(own_pricelist.website_id, self.website)
        user = new_test_user(
            self.env,
            login="vnt_superficie_portal",
            password="vnt_superficie_portal",
            groups="base.group_portal",
        )
        user.partner_id.property_product_pricelist = own_pricelist
        self.env.flush_all()
        self.authenticate(user.login, "vnt_superficie_portal")
        self.assertEqual(
            own_pricelist._get_product_price(self.vehicle_simple, 1), 12345.67,
            "La tarifa persistente no debe alterarse fuera del cálculo web.",
        )

        self._assert_hidden_in_search(self.vehicle_simple, 12345.67)
        with self._feature_enabled(GROUP_COMPARISON, False):
            self._assert_hidden_in_compare(
                self.vehicle_simple, self.vehicle_simple.product_variant_id, 12345.67
            )
        self._assert_hidden_in_snippet(self.vehicle_simple, 12345.67)
