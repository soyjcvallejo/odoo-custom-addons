# Part of website_vanteras_catalog. See LICENSE file for full copyright and licensing details.

from lxml import html as lxml_html

from odoo import Command
from odoo.tests import HttpCase, tagged


@tagged("post_install", "-at_install")
class TestWebsiteVanterasShopFilters(HttpCase):
    """Pruebas HttpCase transaccionales del motor de filtros ``vf_*`` de /shop.

    Todos los datos son sintéticos y viven en la transacción de prueba. El
    motor solo se activa con ``website.vanteras_catalog_filters``; los sitios
    sin opt-in conservan exactamente el comportamiento nativo.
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
        })

        published = cls.env["product.template"].search([("is_published", "=", True)])
        if published:
            published.write({"is_published": False})

        cls.other_website = cls.env["website"].create({
            "name": "Sitio sintético VNT filtros (otro)",
            "company_id": cls.company.id,
        })

        cls.brand_a, cls.brand_b = cls.env["product.vehicle.brand"].create([
            {"name": "VNT Filtro Marca Alfa"},
            {"name": "VNT Filtro Marca Beta"},
        ])
        cls.brand_hidden = cls.env["product.vehicle.brand"].create({
            "name": "VNT Filtro Marca Oculta",
        })
        cls.brand_other = cls.env["product.vehicle.brand"].create({
            "name": "VNT Filtro Marca Otro Sitio",
        })
        cls.brand_notsale = cls.env["product.vehicle.brand"].create({
            "name": "VNT Filtro Marca No Venta",
        })

        (
            cls.model_a,
            cls.model_b,
            cls.model_c,
            cls.model_d,
            cls.model_hidden,
            cls.model_other,
            cls.model_notsale,
        ) = cls.env["product.vehicle.model"].create([
            {"name": "Modelo filtro Alfa", "brand_id": cls.brand_a.id},
            {"name": "Modelo filtro Beta", "brand_id": cls.brand_b.id},
            {"name": "Modelo filtro Gamma", "brand_id": cls.brand_a.id},
            {"name": "Modelo filtro Delta", "brand_id": cls.brand_b.id},
            {"name": "Modelo filtro Oculto", "brand_id": cls.brand_hidden.id},
            {"name": "Modelo filtro Otro", "brand_id": cls.brand_other.id},
            {"name": "Modelo filtro NoVenta", "brand_id": cls.brand_notsale.id},
        ])

        cls.a_bev = cls._create_template(
            "VNT Filtro Alfa BEV",
            cls.model_a,
            10,
            vehicle_technology="bev",
            vehicle_body_style="suv",
            vehicle_year=2025,
            vehicle_range_cycle="wltp",
            vehicle_range_km=480.0,
            vehicle_range_known=True,
            vehicle_passengers=5,
            vehicle_passengers_known=True,
        )
        cls.a_alt = cls._create_template(
            "VNT Filtro Alfa PHEV Alternativa",
            cls.model_a,
            20,
            vehicle_technology="phev",
            vehicle_body_style="suv",
            vehicle_year=2024,
            vehicle_range_cycle="cltc",
            vehicle_range_km=450.0,
            vehicle_range_known=True,
            vehicle_passengers=7,
            vehicle_passengers_known=True,
        )
        cls.b_suv = cls._create_template(
            "VNT Filtro Beta BEV",
            cls.model_b,
            5,
            vehicle_technology="bev",
            vehicle_body_style="suv",
            vehicle_year=2025,
            vehicle_range_cycle="wltp",
            vehicle_range_km=300.0,
            vehicle_range_known=True,
            vehicle_passengers=5,
            vehicle_passengers_known=True,
        )
        cls.c_unknown = cls._create_template(
            "VNT Filtro Gamma Desconocidos",
            cls.model_c,
            25,
            vehicle_technology="bev",
            vehicle_body_style="van",
            vehicle_year=2026,
            vehicle_range_cycle="wltp",
            vehicle_range_km=350.0,
            vehicle_range_known=False,
            vehicle_passengers=0,
            vehicle_passengers_known=False,
        )
        cls.d_gas = cls._create_template(
            "VNT Filtro Delta Gasolina",
            cls.model_d,
            30,
            vehicle_technology="gasoline",
            vehicle_body_style="sedan",
            vehicle_year=2023,
        )
        cls.hidden = cls._create_template(
            "VNT Filtro Oculta Sin Publicar",
            cls.model_hidden,
            8,
            is_published=False,
            vehicle_technology="bev",
            vehicle_body_style="coupe",
            vehicle_year=2099,
            vehicle_range_cycle="epa",
            vehicle_range_km=600.0,
            vehicle_range_known=True,
            vehicle_passengers=9,
            vehicle_passengers_known=True,
        )
        cls.other_site = cls._create_template(
            "VNT Filtro Producto Otro Sitio",
            cls.model_other,
            7,
            website_id=cls.other_website.id,
            vehicle_technology="bev",
            vehicle_body_style="coupe",
            vehicle_year=2098,
            vehicle_range_cycle="epa",
            vehicle_range_km=650.0,
            vehicle_range_known=True,
            vehicle_passengers=8,
            vehicle_passengers_known=True,
        )
        cls.not_saleable = cls._create_template(
            "VNT Filtro Producto No Venta",
            cls.model_notsale,
            6,
            sale_ok=False,
            vehicle_technology="bev",
            vehicle_body_style="coupe",
            vehicle_year=2097,
            vehicle_range_cycle="epa",
            vehicle_range_km=700.0,
            vehicle_range_known=True,
            vehicle_passengers=6,
            vehicle_passengers_known=True,
        )

        cls.baseline_cards = [
            cls.b_suv.name,
            cls.a_bev.name,
            cls.c_unknown.name,
            cls.d_gas.name,
        ]
        cls.hidden_names = [
            cls.hidden.name,
            cls.other_site.name,
            cls.not_saleable.name,
        ]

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
            "vanteras_catalog_filters": True,
            "vanteras_catalog_visible_technologies": "bev,hev,phev,erev",
        })
        self.other_website.write({
            "vanteras_catalog_filters": False,
            "vanteras_catalog_group_by_model": False,
        })
        self.env.flush_all()
        self.authenticate(None, None)

    def _shop(self, path="/shop"):
        response = self.url_open(path, allow_redirects=False)
        self.assertEqual(response.status_code, 200, path)
        return response

    def _cards(self, response):
        doc = lxml_html.fromstring(response.text)
        return [
            article.get("aria-label")
            for article in doc.xpath(
                "//section[@id='o_wsale_products_grid']//article["
                "contains(concat(' ', normalize-space(@class), ' '), ' oe_product_cart ')]"
            )
        ]

    def _shop_count(self, response):
        doc = lxml_html.fromstring(response.text)
        nodes = doc.xpath("//*[@id='o_wsale_offcanvas_product_count']")
        self.assertEqual(len(nodes), 1, "No se encontró el contador de productos.")
        return int(nodes[0].text_content().strip())

    def _assert_cards(self, path, expected_cards, expected_count):
        response = self._shop(path)
        self.assertEqual(self._cards(response), expected_cards, path)
        self.assertEqual(self._shop_count(response), expected_count, path)
        return response

    def test_opt_in_is_disabled_by_default_and_per_website(self):
        self.assertFalse(self.other_website.vanteras_catalog_filters)
        self.website.vanteras_catalog_filters = False
        self.other_website.vanteras_catalog_filters = True
        self.env.flush_all()

        # El sitio principal sin opt-in ignora los parámetros vf_* aunque el
        # segundo sitio tenga el motor activo.
        self._assert_cards(
            f"/shop?vf_brand={self.brand_a.id}&vf_tech=bev",
            self.baseline_cards,
            4,
        )

        self.website.vanteras_catalog_filters = True
        self.env.flush_all()
        self._assert_cards(
            f"/shop?vf_brand={self.brand_a.id}&vf_tech=bev",
            [self.a_bev.name, self.c_unknown.name],
            2,
        )

    def test_filters_work_without_grouping_opt_in(self):
        self.website.vanteras_catalog_group_by_model = False
        self.env.flush_all()

        self._assert_cards(
            "/shop?vf_tech=phev",
            [self.a_alt.name],
            1,
        )
        self._assert_cards(
            f"/shop?vf_brand={self.brand_a.id}",
            [self.a_bev.name, self.a_alt.name, self.c_unknown.name],
            3,
        )

    def test_brand_and_combinations_filter_before_grouping(self):
        self._assert_cards(
            f"/shop?vf_brand={self.brand_a.id}",
            [self.a_bev.name, self.c_unknown.name],
            2,
        )
        self._assert_cards(
            f"/shop?vf_brand={self.brand_b.id}",
            [self.b_suv.name, self.d_gas.name],
            2,
        )
        self._assert_cards(
            f"/shop?vf_brand={self.brand_a.id}&vf_tech=bev",
            [self.a_bev.name, self.c_unknown.name],
            2,
        )
        self._assert_cards(
            f"/shop?vf_brand={self.brand_b.id}&vf_tech=bev",
            [self.b_suv.name],
            1,
        )
        # Una versión no representativa del modelo cumple el filtro y pasa a
        # ser la tarjeta del modelo.
        self._assert_cards(
            f"/shop?vf_brand={self.brand_a.id}&vf_year=2024",
            [self.a_alt.name],
            1,
        )
        self._assert_cards(
            "/shop?vf_tech=phev",
            [self.a_alt.name],
            1,
        )
        self._assert_cards(
            "/shop?vf_body=suv",
            [self.b_suv.name, self.a_bev.name],
            2,
        )
        self._assert_cards(
            "/shop?vf_year=2026",
            [self.c_unknown.name],
            1,
        )
        self._assert_cards(
            "/shop?vf_passengers=7",
            [self.a_alt.name],
            1,
        )
        self._assert_cards(
            "/shop?vf_body=sedan&vf_year=2023",
            [self.d_gas.name],
            1,
        )

    def test_technology_respects_site_allowed_list(self):
        self._assert_cards(
            "/shop?vf_tech=bev",
            [self.b_suv.name, self.a_bev.name, self.c_unknown.name],
            3,
        )
        # Gasolina está fuera de la lista permitida del sitio: se ignora.
        self._assert_cards("/shop?vf_tech=gasoline", self.baseline_cards, 4)

        self.website.vanteras_catalog_visible_technologies = "bev,hev,phev,erev,mhev"
        self.env.flush_all()
        self._assert_cards(
            "/shop?vf_tech=phev",
            [self.a_alt.name],
            1,
        )
        self._assert_cards("/shop?vf_tech=gasoline", self.baseline_cards, 4)

        self.website.vanteras_catalog_visible_technologies = "bev"
        self.env.flush_all()
        self._assert_cards(
            "/shop?vf_tech=bev",
            [self.b_suv.name, self.a_bev.name, self.c_unknown.name],
            3,
        )
        # PHEV ya no está permitido en el sitio aunque exista la versión.
        self._assert_cards("/shop?vf_tech=phev", self.baseline_cards, 4)

    def test_electric_range_requires_same_cycle_and_omits_unknown(self):
        # Sin ciclo válido el tramo se ignora.
        self._assert_cards("/shop?vf_range=400-499", self.baseline_cards, 4)
        self._assert_cards("/shop?vf_cycle=wltp", [self.b_suv.name, self.a_bev.name], 2)
        self._assert_cards("/shop?vf_cycle=cltc", [self.a_alt.name], 1)
        # CLTC 400-499 solo puede devolver la versión CLTC de 450 km, nunca la
        # versión WLTP de 480 km del mismo modelo.
        self._assert_cards(
            "/shop?vf_cycle=cltc&vf_range=400-499",
            [self.a_alt.name],
            1,
        )
        self._assert_cards(
            "/shop?vf_cycle=wltp&vf_range=400-499",
            [self.a_bev.name],
            1,
        )
        # La autonomía desconocida de c_unknown (350 km con
        # range_known=False) nunca entra en el tramo 300-399.
        self._assert_cards(
            "/shop?vf_cycle=wltp&vf_range=300-399",
            [self.b_suv.name],
            1,
        )
        # Tramo inválido: se aplica el ciclo válido y se ignora el tramo.
        self._assert_cards(
            "/shop?vf_cycle=wltp&vf_range=bogus",
            [self.b_suv.name, self.a_bev.name],
            2,
        )
        # Ciclo EPA solo existe en productos no visibles: se ignora completo.
        self._assert_cards("/shop?vf_cycle=epa&vf_range=gte500", self.baseline_cards, 4)

    def test_invalid_and_hidden_values_are_ignored_without_error_or_leak(self):
        malformed = (
            "/shop?vf_brand=abc&vf_year=abc&vf_tech=%3Cbogus%3E"
            "&vf_body=nope&vf_cycle=nope&vf_range=nope&vf_passengers=-3"
        )
        response = self._assert_cards(malformed, self.baseline_cards, 4)
        for name in self.hidden_names:
            self.assertNotIn(name, response.text)

        hidden_filters = [
            f"vf_brand={self.brand_hidden.id}",
            f"vf_brand={self.brand_other.id}",
            f"vf_brand={self.brand_notsale.id}",
            "vf_year=2099",
            "vf_year=2098",
            "vf_year=2097",
            "vf_passengers=9",
            "vf_passengers=8",
            "vf_passengers=6",
            "vf_passengers=0",
            "vf_year=0",
            "vf_body=coupe",
        ]
        for query in hidden_filters:
            response = self._assert_cards(
                f"/shop?{query}", self.baseline_cards, 4
            )
            for name in self.hidden_names:
                self.assertNotIn(name, response.text, query)

    def test_native_search_is_respected_with_filters(self):
        self._assert_cards(
            "/shop?search=Alfa&vf_tech=phev",
            [self.a_alt.name],
            1,
        )
        self._assert_cards(
            "/shop?search=Alfa&vf_tech=bev",
            [self.a_bev.name],
            1,
        )
        self._assert_cards(
            "/shop?search=Alfa&vf_body=suv&vf_year=2024",
            [self.a_alt.name],
            1,
        )

    def test_pagination_preserves_valid_filters_and_reset_clears_them(self):
        self.website.shop_ppg = 1
        self.env.flush_all()

        page1 = self._assert_cards(
            f"/shop?vf_brand={self.brand_a.id}",
            [self.a_bev.name],
            2,
        )
        doc = lxml_html.fromstring(page1.text)
        pager_hrefs = doc.xpath("//div[@id='o_wsale_pager']//a/@href")
        page2_hrefs = sorted({
            href for href in pager_hrefs if "/shop/page/2" in href
        })
        self.assertTrue(page2_hrefs, pager_hrefs)
        for href in page2_hrefs:
            self.assertIn(f"vf_brand={self.brand_a.id}", href)

        page2 = self.url_open(page2_hrefs[0], allow_redirects=False)
        self.assertEqual(page2.status_code, 200)
        self.assertEqual(self._cards(page2), [self.c_unknown.name])
        self.assertEqual(self._shop_count(page2), 2)

        # Los enlaces keep() del orden conservan el filtro válido.
        all_hrefs = doc.xpath("//a/@href")
        self.assertTrue(
            any(
                f"vf_brand={self.brand_a.id}" in href
                and "order=" in href
                for href in all_hrefs
            ),
            "Los enlaces de orden deben conservar vf_brand.",
        )

        # El enlace de restablecimiento del offcanvas omite por completo los
        # vf_* activos (QueryURL descarta los valores 0 y conserva solo /shop).
        reset_hrefs = doc.xpath(
            "//div[contains(@class,'offcanvas-body')]"
            "//a[contains(@class,'btn-link') and contains(@class,'w-100')]"
            "[@aria-disabled]/@href"
        )
        self.assertTrue(reset_hrefs)
        for href in reset_hrefs:
            self.assertNotIn("vf_", href)
            self.assertEqual(href, "/shop")

    def test_filter_options_only_include_visible_products(self):
        public_user = self.env.ref("base.public_user")
        website_public = self.website.with_user(public_user)
        public_templates = self.env["product.template"].with_user(public_user).search(
            website_public.sale_product_domain()
        )
        options = website_public._vanteras_catalog_filter_options_from_templates(
            public_templates
        )

        self.assertEqual(
            set(options["brands"]),
            {self.brand_a.id, self.brand_b.id},
        )
        self.assertNotIn(self.brand_hidden.id, options["brands"])
        self.assertNotIn(self.brand_other.id, options["brands"])
        self.assertNotIn(self.brand_notsale.id, options["brands"])

        self.assertEqual(options["years"], [2026, 2025, 2024, 2023])
        self.assertNotIn(2099, options["years"])
        self.assertEqual(options["technologies"], ["bev", "phev"])
        self.assertEqual(options["bodies"], ["sedan", "suv", "van"])
        self.assertEqual(options["passengers"], [5, 7])
        self.assertNotIn(9, options["passengers"])
        self.assertEqual(set(options["cycles"]), {"wltp", "cltc"})
        self.assertEqual(
            options["cycles"]["wltp"],
            ["300-399", "400-499"],
        )
        self.assertEqual(options["cycles"]["cltc"], ["400-499"])
