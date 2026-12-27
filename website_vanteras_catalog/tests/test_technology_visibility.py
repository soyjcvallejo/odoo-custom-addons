# Part of website_vanteras_catalog. See LICENSE file for full copyright and licensing details.

import re
from urllib.parse import urlencode, urlsplit

from lxml import etree
from lxml import html as lxml_html

from odoo import Command
from odoo.tests import HttpCase, TransactionCase, tagged
from odoo.tests.common import new_test_user

PREFIX = "VNT Tecnología"
TEMPLATE_MARKER_RE = re.compile(r"product\.template/(\d+)/image_128")


@tagged("post_install", "-at_install")
class TestWebsiteVanterasTechnologyVisibilitySettings(TransactionCase):
    """Ajustes por sitio del interruptor de visibilidad por tecnología."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.website_a = cls.env["website"].create({
            "name": "VNT Tecnología Ajustes A",
            "company_id": cls.company.id,
        })
        cls.website_b = cls.env["website"].create({
            "name": "VNT Tecnología Ajustes B",
            "company_id": cls.company.id,
        })

    def test_01_field_defaults_false_and_settings_are_site_scoped(self):
        self.assertFalse(self.website_a.vanteras_catalog_technology_visibility)
        before = {
            "ecommerce_access": self.website_a.ecommerce_access,
            "prevent_sale": self.website_a.prevent_sale,
        }

        views = self.env["res.config.settings"].get_views([(False, "form")])
        doc = etree.fromstring(
            views["views"]["form"]["arch"].encode()
        )
        block = doc.xpath("//*[@id='vanteras_catalog_settings_block']")
        self.assertEqual(len(block), 1)
        self.assertTrue(
            block[0].xpath(
                ".//field[@name='vanteras_catalog_technology_visibility']"
            )
        )

        self.env["res.config.settings"].create({
            "website_id": self.website_a.id,
            "vanteras_catalog_group_by_model": True,
            "vanteras_catalog_filters": False,
            "vanteras_catalog_technology_visibility": True,
        }).execute()
        self.assertTrue(self.website_a.vanteras_catalog_group_by_model)
        self.assertFalse(self.website_a.vanteras_catalog_filters)
        self.assertTrue(self.website_a.vanteras_catalog_technology_visibility)
        self.assertFalse(self.website_b.vanteras_catalog_technology_visibility)

        config_b = self.env["res.config.settings"].create({
            "website_id": self.website_b.id,
        })
        self.assertFalse(config_b.vanteras_catalog_technology_visibility)

        # El interruptor no toca publicación, acceso ni venta del sitio.
        self.assertEqual(self.website_a.ecommerce_access, before["ecommerce_access"])
        self.assertEqual(self.website_a.prevent_sale, before["prevent_sale"])


@tagged("post_install", "-at_install")
class TestWebsiteVanterasTechnologyVisibility(HttpCase):
    """Visibilidad comercial por tecnología alineada en superficies públicas.

    Todos los datos son sintéticos y viven en la transacción de prueba. El
    interruptor requiere ``vanteras_catalog_group_by_model`` y es independiente
    de ``vanteras_catalog_filters``. En modo restringido solo los vehículos
    publicados cuya tecnología pertenece a la lista permitida del sitio son
    visibles para público y portal; el personal interno conserva la vista
    previa nativa.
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
            "prevent_sale": False,
            "shop_default_sort": "website_sequence asc",
            "vanteras_catalog_group_by_model": False,
            "vanteras_catalog_filters": False,
            "vanteras_catalog_technology_visibility": False,
            "vanteras_catalog_visible_technologies": "bev,hev,phev,erev",
        })

        published = cls.env["product.template"].search([
            ("is_published", "=", True),
        ])
        if published:
            published.write({"is_published": False})

        cls.other_website = cls.env["website"].create({
            "name": "VNT Tecnología Otro Sitio",
            "company_id": cls.company.id,
            "domain": "vnt-tecnologia-otro.test",
            "ecommerce_access": "everyone",
            "shop_ppg": 10,
            "vanteras_catalog_group_by_model": False,
            "vanteras_catalog_filters": False,
            "vanteras_catalog_technology_visibility": False,
            "vanteras_catalog_visible_technologies": "bev,mhev",
        })

        cls.brand = cls.env["product.vehicle.brand"].create({
            "name": f"{PREFIX} Marca",
        })
        (
            cls.model_main,
            cls.model_mixed,
            cls.model_solo_gas,
            cls.model_empty,
            cls.model_mhev,
            cls.model_draft,
            cls.model_other,
        ) = cls.env["product.vehicle.model"].create([
            {"name": f"{PREFIX} Modelo Principal", "brand_id": cls.brand.id},
            {"name": f"{PREFIX} Modelo Mixto", "brand_id": cls.brand.id},
            {"name": f"{PREFIX} Modelo Gasolina Solo", "brand_id": cls.brand.id},
            {"name": f"{PREFIX} Modelo Sin Tecnología", "brand_id": cls.brand.id},
            {"name": f"{PREFIX} Modelo MHEV", "brand_id": cls.brand.id},
            {"name": f"{PREFIX} Modelo Borrador", "brand_id": cls.brand.id},
            {"name": f"{PREFIX} Modelo Otro Sitio", "brand_id": cls.brand.id},
        ])

        cls.v_bev = cls._create_template(
            f"{PREFIX} Alfa BEV", cls.model_main, 10,
            vehicle_technology="bev",
            vehicle_year=2025,
            vehicle_version="BEV",
        )
        cls.v_alt_gas = cls._create_template(
            f"{PREFIX} Alfa Gasolina Alternativa", cls.model_main, 20,
            vehicle_technology="gasoline",
            vehicle_year=2024,
            vehicle_version="Gasolina",
        )
        cls.v_alt_empty = cls._create_template(
            f"{PREFIX} Alfa Sin Tecnología Alternativa", cls.model_main, 30,
            vehicle_year=2023,
            vehicle_version="SinTec",
        )
        cls.v_hev = cls._create_template(
            f"{PREFIX} Alfa HEV", cls.model_main, 40,
            vehicle_technology="hev",
            vehicle_year=2025,
            vehicle_version="HEV",
        )
        cls.v_gas_first = cls._create_template(
            f"{PREFIX} Beta Gasolina Primera", cls.model_mixed, 20,
            vehicle_technology="gasoline",
            vehicle_year=2024,
            vehicle_version="Gas",
        )
        cls.v_bev_second = cls._create_template(
            f"{PREFIX} Beta BEV Segunda", cls.model_mixed, 25,
            vehicle_technology="bev",
            vehicle_year=2026,
            vehicle_version="BEV",
        )
        cls.v_gas = cls._create_template(
            f"{PREFIX} Gamma Gasolina Solo", cls.model_solo_gas, 30,
            vehicle_technology="gasoline",
            vehicle_year=2023,
            vehicle_version="Gas",
        )
        cls.v_empty = cls._create_template(
            f"{PREFIX} Delta Sin Tecnología", cls.model_empty, 35,
            vehicle_year=2023,
            vehicle_version="SinTec",
        )
        cls.v_mhev = cls._create_template(
            f"{PREFIX} Epsilon MHEV", cls.model_mhev, 40,
            vehicle_technology="mhev",
            vehicle_year=2025,
            vehicle_version="MHEV",
        )
        cls.v_draft = cls._create_template(
            f"{PREFIX} Zeta Borrador BEV", cls.model_draft, 50,
            is_published=False,
            vehicle_technology="bev",
            vehicle_year=2026,
            vehicle_version="Borrador",
        )
        cls.v_other_site = cls._create_template(
            f"{PREFIX} Eta Otro Sitio BEV", cls.model_other, 55,
            website_id=cls.other_website.id,
            vehicle_technology="bev",
            vehicle_year=2026,
            vehicle_version="Ajeno",
        )
        cls.control = cls._create_template(
            f"{PREFIX} Producto Común", False, 45,
            vehicle_technology="gasoline",
            list_price=1000.0,
        )

        cls.internal_login = "vnt_technology_visibility_internal_test"
        new_test_user(
            cls.env,
            login=cls.internal_login,
            groups="base.group_user",
        )
        cls.portal_login = "vnt_technology_visibility_portal_test"
        cls.portal_user = new_test_user(
            cls.env,
            login=cls.portal_login,
            groups="base.group_portal",
        )

    @classmethod
    def _create_template(cls, name, model, sequence, **overrides):
        vals = {
            "name": name,
            "vehicle_model_id": model.id if model else False,
            "website_sequence": sequence,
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
            "shop_ppg": 10,
            "prevent_sale": False,
            "shop_default_sort": "website_sequence asc",
            "vanteras_catalog_group_by_model": True,
            "vanteras_catalog_filters": False,
            "vanteras_catalog_technology_visibility": True,
            "vanteras_catalog_visible_technologies": "bev,hev,phev,erev",
        })
        self.other_website.write({
            "vanteras_catalog_group_by_model": False,
            "vanteras_catalog_filters": False,
            "vanteras_catalog_technology_visibility": False,
            "vanteras_catalog_visible_technologies": "bev,mhev",
        })
        self.env.flush_all()
        self.authenticate(None, None)

    def _shop(self, path="/shop", headers=None, expected_status=200):
        response = self.url_open(
            path, headers=headers, allow_redirects=False
        )
        self.assertEqual(response.status_code, expected_status, path)
        return response

    def _cards(self, response):
        doc = lxml_html.fromstring(response.text)
        return [
            article.get("aria-label")
            for article in doc.xpath(
                "//section[@id='o_wsale_products_grid']//article["
                "contains(concat(' ', normalize-space(@class), ' '), "
                "' oe_product_cart ')]"
            )
        ]

    def _shop_count(self, response):
        doc = lxml_html.fromstring(response.text)
        nodes = doc.xpath("//*[@id='o_wsale_offcanvas_product_count']")
        self.assertEqual(len(nodes), 1, "No se encontró el contador de productos.")
        return int(nodes[0].text_content().strip())

    def _assert_cards(self, path, expected_cards, headers=None):
        response = self._shop(path, headers=headers)
        self.assertEqual(self._cards(response), expected_cards, path)
        self.assertEqual(
            self._shop_count(response), len(expected_cards), path
        )
        return response

    def _page(self, product_or_path, headers=None):
        path = product_or_path
        if not isinstance(path, str):
            path = product_or_path.website_url
        return self._shop(path, headers=headers)

    def _selector(self, response):
        doc = lxml_html.fromstring(response.text)
        nodes = doc.xpath("//nav[@id='o_vanteras_version_selector']")
        if not nodes:
            return None, []
        self.assertEqual(len(nodes), 1)
        nav = nodes[0]
        links = [
            {
                "href": link.get("href"),
                "label": link.text_content().strip(),
                "aria_current": link.get("aria-current"),
            }
            for link in nav.xpath(".//a")
        ]
        return nav, links

    def _specs(self, response):
        doc = lxml_html.fromstring(response.text)
        nodes = doc.xpath("//*[@id='o_vanteras_vehicle_specs']")
        if not nodes:
            return None, {}
        self.assertEqual(len(nodes), 1)
        section = nodes[0]
        specs = {}
        for spec_node in section.xpath(".//*[@data-spec]"):
            key = spec_node.get("data-spec")
            values = spec_node.xpath(".//dd")
            self.assertEqual(len(values), 1)
            specs[key] = values[0].text_content().strip()
        return section, specs

    def _autocomplete(self, term=PREFIX, limit=100):
        return self.make_jsonrpc_request(
            "/website/snippet/autocomplete",
            {
                "search_type": "products",
                "term": term,
                "options": {},
                "limit": limit,
            },
        )

    def _search_template_ids(self, data):
        bucket = ((data or {}).get("results") or {}).get(
            "product_template"
        ) or {}
        ids = []
        for item in bucket.get("data") or []:
            match = TEMPLATE_MARKER_RE.search(item.get("image_url") or "")
            if match:
                ids.append(int(match.group(1)))
        return set(ids)

    def _compare_doc(self, variants, expected_status=200):
        ids = ",".join(str(variant.id) for variant in variants)
        response = self.url_open(
            f"/shop/compare?products={ids}", allow_redirects=False
        )
        self.assertEqual(response.status_code, expected_status)
        if expected_status != 200:
            return response, None
        doc = lxml_html.fromstring(response.text)
        return response, doc

    def _compare_column_names(self, doc):
        columns = doc.xpath(
            "//div[@id='o_comparelist_table']"
            "//div[@id='o_comparelist_product_name']"
        )
        names = []
        for column in columns:
            headings = column.xpath(".//h6")
            if headings:
                names.append(headings[0].text_content().strip())
        return names

    def _compare_rpc(self, variants):
        return self.make_jsonrpc_request(
            "/shop/compare/get_product_data",
            {"product_ids": [variant.id for variant in variants]},
        )

    def _visible_listing_names(self):
        return [self.v_bev.name, self.v_bev_second.name, self.control.name]

    def _hidden_vehicle_templates(self):
        return (
            self.v_alt_gas,
            self.v_alt_empty,
            self.v_gas_first,
            self.v_gas,
            self.v_empty,
            self.v_mhev,
            self.v_draft,
            self.v_other_site,
        )

    # 1. Activación explícita, requiere modo catálogo y es independiente de filtros
    def test_01_requires_explicit_opt_in_catalog_mode_and_is_independent_of_filters(self):
        self.assertFalse(self.other_website.vanteras_catalog_technology_visibility)

        # Sin interruptor: comportamiento nativo con agrupación (incluye gasolina).
        self.website.write({
            "vanteras_catalog_group_by_model": True,
            "vanteras_catalog_filters": False,
            "vanteras_catalog_technology_visibility": False,
        })
        self.env.flush_all()
        native_cards = [
            self.v_bev.name,
            self.v_gas_first.name,
            self.v_gas.name,
            self.v_empty.name,
            self.v_mhev.name,
            self.control.name,
        ]
        response = self._assert_cards("/shop", native_cards)
        for hidden in self._hidden_vehicle_templates():
            if hidden in (self.v_alt_gas, self.v_alt_empty, self.v_other_site, self.v_draft):
                continue
            self.assertIn(hidden.name, response.text)

        # Con doble opt-in y filtros desactivados: lista restringida estricta.
        self.website.write({
            "vanteras_catalog_filters": False,
            "vanteras_catalog_technology_visibility": True,
        })
        self.env.flush_all()
        response = self._assert_cards("/shop", self._visible_listing_names())
        for hidden in self._hidden_vehicle_templates():
            self.assertNotIn(hidden.name, response.text, hidden.name)

        # Con filtros activados el resultado restringido es el mismo.
        self.website.vanteras_catalog_filters = True
        self.env.flush_all()
        self._assert_cards("/shop", self._visible_listing_names())

        # Sin modo catálogo el interruptor no actúa (requisito de agrupación).
        self.website.write({
            "vanteras_catalog_group_by_model": False,
            "vanteras_catalog_filters": False,
            "vanteras_catalog_technology_visibility": True,
        })
        self.env.flush_all()
        response = self._shop("/shop")
        self.assertEqual(self._shop_count(response), 10)
        for visible_native in (self.v_gas, self.v_mhev, self.v_empty, self.control):
            self.assertIn(visible_native.name, response.text)

    # 2. Listado, ficha directa, publicación intacta, interno y portal
    def test_02_listing_direct_page_publication_internal_preview_and_portal(self):
        cards = self._visible_listing_names()
        response = self._assert_cards("/shop", cards)
        for hidden in self._hidden_vehicle_templates():
            self.assertNotIn(hidden.name, response.text, hidden.name)

        # Ficha directa pública.
        for visible in (self.v_bev, self.v_hev, self.v_bev_second, self.control):
            self._page(visible)
        for hidden in self._hidden_vehicle_templates():
            resp = self.url_open(hidden.website_url, allow_redirects=False)
            self.assertEqual(resp.status_code, 404, hidden.name)

        # Alias nativo por id del producto oculto: la ruta nativa puede
        # redirigir (301) a la URL canónica; el destino final también es 404
        # para anónimo, sin servir la ficha.
        alias = self.url_open(f"/shop/product/{self.v_gas.id}")
        self.assertEqual(alias.status_code, 404)
        visible_alias = self.url_open(f"/shop/product/{self.v_bev.id}")
        self.assertEqual(visible_alias.status_code, 200)

        # La publicación no se altera por responder como anónimo.
        for template in (self.v_gas, self.v_empty, self.v_mhev, self.v_bev):
            template.invalidate_recordset()
            self.assertTrue(template.is_published, template.name)

        # Portal: misma visibilidad que público, sin ampliar permisos.
        self.authenticate(self.portal_login, self.portal_login)
        portal_cards = self._assert_cards("/shop", cards)
        for hidden in self._hidden_vehicle_templates():
            self.assertNotIn(hidden.name, portal_cards.text, hidden.name)
        self._page(self.v_bev)
        self._page(self.control)
        for hidden in (self.v_gas, self.v_empty, self.v_mhev, self.v_alt_gas):
            resp = self.url_open(hidden.website_url, allow_redirects=False)
            self.assertEqual(resp.status_code, 404, hidden.name)

        # Personal interno/editor: vista previa nativa sin bloqueo.
        self.authenticate(self.internal_login, self.internal_login)
        internal_response = self._shop("/shop")
        for visible_native in (
            self.v_gas, self.v_mhev, self.v_empty, self.v_gas_first, self.control
        ):
            self.assertIn(visible_native.name, internal_response.text)
        for hidden in (self.v_gas, self.v_empty, self.v_mhev, self.v_draft):
            self._page(hidden)
        self.assertIn(self.v_gas.name, internal_response.text)

    # 3. Selector, búsqueda global/autocompletado, búsqueda /shop y sitemap
    def test_03_selector_search_and_sitemap_match_restricted_visibility(self):
        # Selector: solo versiones visibles del mismo modelo.
        response = self._page(self.v_bev)
        nav, links = self._selector(response)
        self.assertIsNotNone(nav)
        self.assertEqual(
            {link["href"] for link in links},
            {self.v_bev.website_url, self.v_hev.website_url},
        )
        for hidden in (self.v_alt_gas, self.v_alt_empty):
            self.assertNotIn(hidden.name, response.text)
            self.assertNotIn(hidden.website_url, {l["href"] for l in links})

        # Autocompletado: mismas plantillas visibles.
        visible_ids = {
            self.v_bev.id,
            self.v_hev.id,
            self.v_bev_second.id,
            self.control.id,
        }
        autocomplete_ids = self._search_template_ids(
            self._autocomplete(limit=100)
        )
        self.assertEqual(autocomplete_ids, visible_ids)

        # Búsqueda global HTML.
        search_response = self._shop(
            "/website/search?" + urlencode({
                "search": PREFIX,
                "search_type": "products",
            })
        )
        search_doc = lxml_html.fromstring(search_response.text)
        search_text = search_doc.text_content()
        for template_id in visible_ids:
            template = self.env["product.template"].browse(template_id)
            self.assertIn(template.name, search_text)
        for hidden in self._hidden_vehicle_templates():
            self.assertNotIn(hidden.name, search_text, hidden.name)

        # Búsqueda interna de /shop: agrupada, solo vehículos habilitados.
        shop_search = self._assert_cards(
            "/shop?" + urlencode({"search": PREFIX}),
            self._visible_listing_names(),
        )
        for hidden in self._hidden_vehicle_templates():
            self.assertNotIn(hidden.name, shop_search.text, hidden.name)

        # Sitemap generado (sin caché de 12 h): método nativo directo.
        from odoo.addons.website_sale.controllers.main import WebsiteSale

        expected_locs = {
            template.website_url
            for template in (
                self.v_bev, self.v_hev, self.v_bev_second, self.control
            )
        }
        for user in (
            self.env.ref("base.public_user"),
            self.portal_user,
        ):
            env = self.env(
                user=user,
                context=dict(self.env.context, website_id=self.website.id),
            )
            locs = {
                entry["loc"]
                for entry in WebsiteSale.sitemap_products(env, None, None)
            }
            self.assertEqual(locs, expected_locs, user.login)

    # 4. Comparador HTML y RPC con público, portal e interno
    def test_04_comparator_html_and_rpc_filter_hidden_technology(self):
        hidden_variants = [
            self.v_gas.product_variant_id,
            self.v_empty.product_variant_id,
            self.v_alt_gas.product_variant_id,
        ]
        visible_variants = [
            self.v_bev.product_variant_id,
            self.control.product_variant_id,
        ]

        def assert_compare(login_user=None):
            doc = None
            _resp, doc = self._compare_doc(
                [*hidden_variants, *visible_variants]
            )
            names = self._compare_column_names(doc)
            self.assertIn(self.v_bev.name, names)
            self.assertIn(self.control.name, names)
            for hidden in (self.v_gas, self.v_empty, self.v_alt_gas):
                self.assertNotIn(hidden.name, names)
            self.assertNotIn(self.v_gas.name, doc.text_content())

            data = self._compare_rpc([
                self.v_gas.product_variant_id,
                self.v_bev.product_variant_id,
                self.v_empty.product_variant_id,
            ])
            self.assertEqual(
                {item["id"] for item in data},
                {self.v_bev.product_variant_id.id},
                login_user,
            )

            only_hidden = self._compare_rpc([
                self.v_gas.product_variant_id,
                self.v_empty.product_variant_id,
            ])
            self.assertEqual(only_hidden, [])

            redirect, _redirect_doc = self._compare_doc(
                [self.v_gas.product_variant_id, self.v_empty.product_variant_id],
                expected_status=303,
            )
            self.assertEqual(
                urlsplit(redirect.headers["Location"]).path, "/shop"
            )

        # Público anónimo.
        assert_compare("public")

        # Portal: misma exclusión.
        self.authenticate(self.portal_login, self.portal_login)
        assert_compare("portal")

        # Interno: excepción de vista previa (ve la columna oculta).
        self.authenticate(self.internal_login, self.internal_login)
        _resp, internal_doc = self._compare_doc([
            self.v_gas.product_variant_id,
            self.v_bev.product_variant_id,
            self.control.product_variant_id,
        ])
        internal_names = self._compare_column_names(internal_doc)
        self.assertIn(self.v_gas.name, internal_names)
        self.assertIn(self.v_bev.name, internal_names)
        self.assertIn(self.control.name, internal_names)

    # 5. Aislamiento entre sitios y cambio de lista permitida
    def test_05_other_site_isolation_and_allowed_list_changes(self):
        headers = {"Host": "vnt-tecnologia-otro.test"}
        self.other_website.write({
            "vanteras_catalog_group_by_model": True,
            "vanteras_catalog_technology_visibility": True,
            "vanteras_catalog_visible_technologies": "bev,mhev",
        })
        self.env.flush_all()

        # Sitio principal: MHEV oculto; otro sitio: MHEV permitido.
        main_response = self._assert_cards("/shop", self._visible_listing_names())
        self.assertNotIn(self.v_mhev.name, main_response.text)

        other_response = self._shop("/shop", headers=headers)
        self.assertIn(self.v_mhev.name, other_response.text)
        self.assertIn(self.v_bev.name, other_response.text)
        self.assertIn(self.v_other_site.name, other_response.text)
        self.assertNotIn(self.v_gas.name, other_response.text)
        self.assertNotIn(self.v_empty.name, other_response.text)

        # Otro sitio sin interruptor: vuelve al comportamiento nativo.
        self.other_website.vanteras_catalog_technology_visibility = False
        self.env.flush_all()
        other_native = self._shop("/shop", headers=headers)
        self.assertIn(self.v_gas.name, other_native.text)
        self.assertIn(self.v_empty.name, other_native.text)
        self.assertIn(self.v_mhev.name, other_native.text)
        # El sitio principal sigue restringido sin cambios.
        main_after = self._assert_cards("/shop", self._visible_listing_names())
        self.assertNotIn(self.v_gas.name, main_after.text)

        # Cambiar la lista permitida del sitio principal oculta HEV.
        self.website.vanteras_catalog_visible_technologies = "bev"
        self.env.flush_all()
        response = self._assert_cards("/shop", self._visible_listing_names())
        for hidden in (self.v_hev, self.v_gas, self.v_mhev, self.v_empty):
            self.assertNotIn(hidden.name, response.text, hidden.name)
        bev_page = self._page(self.v_bev)
        nav, links = self._selector(bev_page)
        # Con una sola versión visible del modelo no hay selector navegable.
        self.assertIsNone(nav)
        self.assertEqual(links, [])
        self.assertNotIn(self.v_hev.name, bev_page.text)
        self.assertNotIn(self.v_hev.website_url, bev_page.text)

    # 6. Etiquetas españolas alineadas entre ficha y filtro
    def test_06_spanish_technology_labels_are_aligned_between_page_and_filter(self):
        from ..models.website import VANTERAS_CATALOG_TECHNOLOGY_LABELS

        self.website.write({
            "vanteras_catalog_group_by_model": True,
            "vanteras_catalog_filters": True,
            "vanteras_catalog_technology_visibility": False,
            "vanteras_catalog_visible_technologies": (
                "bev,hev,phev,erev,mhev,gasoline,diesel,hydrogen"
            ),
        })
        self.env.flush_all()

        expected = {
            "bev": "BEV",
            "hev": "HEV",
            "phev": "PHEV",
            "erev": "EREV",
            "mhev": "MHEV",
            "gasoline": "Gasolina",
            "diesel": "Diésel",
            "hydrogen": "Hidrógeno",
        }
        self.assertEqual(VANTERAS_CATALOG_TECHNOLOGY_LABELS, expected)

        public_user = self.env.ref("base.public_user")
        website_public = self.website.with_user(public_user)
        templates = self.env["product.template"].with_user(
            public_user
        ).search(website_public.sale_product_domain())
        options = website_public._vanteras_catalog_filter_options_from_templates(
            templates
        )
        sections = website_public._vanteras_catalog_filter_sections(options, {})
        tech_section = next(
            section for section in sections["sections"]
            if section["key"] == "technology"
        )
        labels = {
            option["value"]: option["label"]
            for option in tech_section["options"]
        }
        self.assertEqual(labels.get("gasoline"), "Gasolina")
        for key, label in labels.items():
            self.assertEqual(label, expected[key], key)

        # Ficha del mismo vehículo de gasolina: misma etiqueta española.
        gas_page = self._page(self.v_gas)
        _section, specs = self._specs(gas_page)
        self.assertEqual(specs.get("technology"), "Gasolina")

        mhev_page = self._page(self.v_mhev)
        _section, mhev_specs = self._specs(mhev_page)
        self.assertEqual(mhev_specs.get("technology"), "MHEV")

    # 7. Ventas internas, no vehículos y publicación siguen intactos
    def test_07_sales_and_non_vehicle_products_are_not_restricted(self):
        # Petición pública: el vehículo oculto responde 404 y sigue publicado.
        hidden_response = self.url_open(
            self.v_gas.website_url, allow_redirects=False
        )
        self.assertEqual(hidden_response.status_code, 404)
        self.v_gas.invalidate_recordset()
        self.assertTrue(self.v_gas.is_published)
        self.assertTrue(self.v_gas.website_published)

        # El producto no vehículo con valor residual de tecnología es visible.
        self._page(self.control)
        response = self._assert_cards("/shop", self._visible_listing_names())
        self.assertIn(self.control.name, response.text)

        # Ventas internas no aplican la regla web: se crea un pedido sintético.
        partner = self.env["res.partner"].create({
            "name": f"{PREFIX} Cliente Pedido",
        })
        order = self.env["sale.order"].create({
            "partner_id": partner.id,
            "order_line": [Command.create({
                "product_id": self.v_gas.product_variant_id.id,
                "product_uom_qty": 1.0,
            })],
        })
        self.assertTrue(order)
        self.assertEqual(
            order.order_line.product_id, self.v_gas.product_variant_id
        )

        # El dominio público coincide con la regla y no amplía permisos.
        public_user = self.env.ref("base.public_user")
        website_public = self.website.with_user(public_user)
        visible_ids = set(
            self.env["product.template"].with_user(public_user).search(
                website_public.sale_product_domain()
            ).ids
        )
        self.assertEqual(
            visible_ids,
            {
                self.v_bev.id,
                self.v_hev.id,
                self.v_bev_second.id,
                self.control.id,
            },
        )
