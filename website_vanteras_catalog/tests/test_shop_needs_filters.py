# Part of website_vanteras_catalog. See LICENSE file for full copyright and licensing details.

from urllib.parse import parse_qs, urlparse

from lxml import html as lxml_html

from odoo import Command
from odoo.tests import HttpCase, tagged


@tagged("post_install", "-at_install")
class TestWebsiteVanterasShopNeedsFilters(HttpCase):
    """Pruebas HttpCase transaccionales del filtro de necesidades ``vf_need``.

    Las necesidades son ``product.public.category`` nativas, hijas directas de
    una raíz configurada por sitio. Todos los datos son sintéticos y viven en
    la transacción de prueba: no se crean datos de ejemplo persistentes, no se
    clasifican vehículos automáticamente y el sitio sin opt-in conserva el
    comportamiento nativo.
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
            "vanteras_catalog_need_root_id": False,
        })

        published = cls.env["product.template"].search([("is_published", "=", True)])
        if published:
            published.write({"is_published": False})

        cls.other_website = cls.env["website"].create({
            "name": "Sitio sintético VNT necesidades (otro)",
            "company_id": cls.company.id,
        })

        Category = cls.env["product.public.category"]
        cls.root = Category.create({
            "name": "VNT Nec Raíz de Necesidades",
            "not_in_shop": False,
        })
        cls.need_family = Category.create({
            "name": "VNT Nec Familiar",
            "parent_id": cls.root.id,
            "sequence": 10,
            "not_in_shop": False,
        })
        cls.need_work = Category.create({
            "name": "VNT Nec Trabajo",
            "parent_id": cls.root.id,
            "sequence": 20,
            "not_in_shop": False,
        })
        cls.need_empty = Category.create({
            "name": "VNT Nec Necesidad Vacía",
            "parent_id": cls.root.id,
            "sequence": 30,
            "not_in_shop": False,
        })
        cls.need_hidden = Category.create({
            "name": "VNT Nec Necesidad Oculta",
            "parent_id": cls.root.id,
            "sequence": 40,
            "not_in_shop": False,
        })
        cls.need_other_site = Category.create({
            "name": "VNT Nec Necesidad Otro Sitio",
            "parent_id": cls.root.id,
            "sequence": 50,
            "not_in_shop": False,
        })
        cls.need_notsale = Category.create({
            "name": "VNT Nec Necesidad No Venta",
            "parent_id": cls.root.id,
            "sequence": 60,
            "not_in_shop": False,
        })
        cls.need_hidden_shop = Category.create({
            "name": "VNT Nec Necesidad Fuera de Tienda",
            "parent_id": cls.root.id,
            "sequence": 70,
            "not_in_shop": True,
        })

        cls.outside_root = Category.create({
            "name": "VNT Nec Otra Raíz",
            "not_in_shop": False,
        })
        cls.need_outside = Category.create({
            "name": "VNT Nec Fuera de Raíz",
            "parent_id": cls.outside_root.id,
            "sequence": 10,
            "not_in_shop": False,
        })

        cls.root_hidden_shop = Category.create({
            "name": "VNT Nec Raíz Oculta",
            "not_in_shop": True,
        })
        cls.need_hidden_root = Category.create({
            "name": "VNT Nec Hija de Raíz Oculta",
            "parent_id": cls.root_hidden_shop.id,
            "sequence": 10,
        })

        cls.brand_a, cls.brand_b = cls.env["product.vehicle.brand"].create([
            {"name": "VNT Nec Marca Alfa"},
            {"name": "VNT Nec Marca Beta"},
        ])
        (
            cls.model_work,
            cls.model_family,
            cls.model_multi,
            cls.model_outside,
            cls.model_hidden,
            cls.model_other,
            cls.model_notsale,
            cls.model_shop_hidden,
        ) = cls.env["product.vehicle.model"].create([
            {"name": "VNT Nec Modelo Trabajo", "brand_id": cls.brand_b.id},
            {"name": "VNT Nec Modelo Familiar", "brand_id": cls.brand_a.id},
            {"name": "VNT Nec Modelo Multipropósito", "brand_id": cls.brand_a.id},
            {"name": "VNT Nec Modelo Externo", "brand_id": cls.brand_b.id},
            {"name": "VNT Nec Modelo Oculto", "brand_id": cls.brand_a.id},
            {"name": "VNT Nec Modelo Otro Sitio", "brand_id": cls.brand_a.id},
            {"name": "VNT Nec Modelo No Venta", "brand_id": cls.brand_a.id},
            {"name": "VNT Nec Modelo Fuera Tienda", "brand_id": cls.brand_b.id},
        ])

        cls.work_bev = cls._create_template(
            "VNT Nec Laboral BEV",
            cls.model_work,
            5,
            public_categ_ids=[Command.set([cls.need_work.id])],
            vehicle_technology="bev",
            vehicle_body_style="suv",
            vehicle_year=2025,
            vehicle_range_cycle="wltp",
            vehicle_range_km=300.0,
            vehicle_range_known=True,
            vehicle_passengers=5,
            vehicle_passengers_known=True,
        )
        cls.fam_bev = cls._create_template(
            "VNT Nec Familiar BEV",
            cls.model_family,
            10,
            public_categ_ids=[Command.set([cls.need_family.id])],
            vehicle_technology="bev",
            vehicle_body_style="suv",
            vehicle_year=2025,
            vehicle_range_cycle="wltp",
            vehicle_range_km=480.0,
            vehicle_range_known=True,
            vehicle_passengers=5,
            vehicle_passengers_known=True,
        )
        # Una misma plantilla puede pertenecer a varias necesidades nativas.
        cls.multi_bev = cls._create_template(
            "VNT Nec Multipropósito BEV",
            cls.model_multi,
            15,
            public_categ_ids=[Command.set([
                cls.need_family.id,
                cls.need_work.id,
            ])],
            vehicle_technology="bev",
            vehicle_body_style="suv",
            vehicle_year=2026,
            vehicle_range_cycle="wltp",
            vehicle_range_km=450.0,
            vehicle_range_known=True,
            vehicle_passengers=7,
            vehicle_passengers_known=True,
        )
        cls.outside_prod = cls._create_template(
            "VNT Nec Externo BEV",
            cls.model_outside,
            18,
            public_categ_ids=[Command.set([cls.need_outside.id])],
            vehicle_technology="bev",
            vehicle_body_style="suv",
            vehicle_year=2023,
            vehicle_range_cycle="wltp",
            vehicle_range_km=250.0,
            vehicle_range_known=True,
            vehicle_passengers=5,
            vehicle_passengers_known=True,
        )
        # Versión alternativa del modelo familiar, también en dos necesidades.
        cls.fam_phev = cls._create_template(
            "VNT Nec Familiar PHEV",
            cls.model_family,
            20,
            public_categ_ids=[Command.set([
                cls.need_family.id,
                cls.need_work.id,
            ])],
            vehicle_technology="phev",
            vehicle_body_style="suv",
            vehicle_year=2024,
            vehicle_range_cycle="cltc",
            vehicle_range_km=450.0,
            vehicle_range_known=True,
            vehicle_passengers=7,
            vehicle_passengers_known=True,
        )

        cls.hidden_unpublished = cls._create_template(
            "VNT Nec Producto Borrador",
            cls.model_hidden,
            1,
            is_published=False,
            public_categ_ids=[Command.set([cls.need_hidden.id])],
            vehicle_technology="bev",
            vehicle_body_style="coupe",
            vehicle_year=2099,
        )
        cls.other_site = cls._create_template(
            "VNT Nec Producto Otro Sitio",
            cls.model_other,
            2,
            website_id=cls.other_website.id,
            public_categ_ids=[Command.set([cls.need_other_site.id])],
            vehicle_technology="bev",
            vehicle_body_style="coupe",
            vehicle_year=2098,
        )
        cls.not_saleable = cls._create_template(
            "VNT Nec Producto No Venta",
            cls.model_notsale,
            3,
            sale_ok=False,
            public_categ_ids=[Command.set([cls.need_notsale.id])],
            vehicle_technology="bev",
            vehicle_body_style="coupe",
            vehicle_year=2097,
        )
        cls.shop_hidden = cls._create_template(
            "VNT Nec Producto Fuera Tienda",
            cls.model_shop_hidden,
            4,
            public_categ_ids=[Command.set([
                cls.need_hidden_shop.id,
                cls.need_hidden_root.id,
            ])],
            vehicle_technology="bev",
            vehicle_body_style="coupe",
            vehicle_year=2096,
        )

        cls.baseline_cards = [
            cls.work_bev.name,
            cls.fam_bev.name,
            cls.multi_bev.name,
            cls.outside_prod.name,
        ]
        cls.hidden_product_names = [
            cls.hidden_unpublished.name,
            cls.other_site.name,
            cls.not_saleable.name,
            cls.shop_hidden.name,
        ]
        cls.hidden_category_names = [
            cls.need_empty.name,
            cls.need_hidden.name,
            cls.need_other_site.name,
            cls.need_notsale.name,
            cls.need_hidden_shop.name,
            cls.need_outside.name,
            cls.need_hidden_root.name,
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
            "vanteras_catalog_need_root_id": self.root.id,
        })
        self.other_website.write({
            "vanteras_catalog_filters": False,
            "vanteras_catalog_group_by_model": False,
            "vanteras_catalog_need_root_id": False,
        })
        self.env.flush_all()
        self.authenticate(None, None)

    # Helpers -------------------------------------------------------------

    def _get(self, path):
        response = self.url_open(path, allow_redirects=False)
        self.assertEqual(response.status_code, 200, path)
        return response

    @staticmethod
    def _doc(response):
        return lxml_html.fromstring(response.text)

    @staticmethod
    def _cards(response):
        doc = lxml_html.fromstring(response.text)
        return [
            article.get("aria-label")
            for article in doc.xpath(
                "//section[@id='o_wsale_products_grid']//article["
                "contains(concat(' ', normalize-space(@class), ' '), ' oe_product_cart ')]"
            )
        ]

    @staticmethod
    def _count(response):
        doc = lxml_html.fromstring(response.text)
        nodes = doc.xpath("//*[@id='o_wsale_offcanvas_product_count']")
        if not nodes:
            return None
        return int(nodes[0].text_content().strip())

    @staticmethod
    def _wrapper(doc, mobile=False):
        flag = "true" if mobile else "false"
        nodes = doc.xpath(
            "//*[contains(concat(' ', normalize-space(@class), ' '), "
            "' o_vanteras_shop_filters ') and @data-vf-mobile=$flag]",
            flag=flag,
        )
        return nodes[0] if nodes else None

    @staticmethod
    def _section(wrapper, key):
        nodes = wrapper.xpath(".//*[@data-vf-section=$key]", key=key)
        return nodes[0] if nodes else None

    @staticmethod
    def _section_keys(wrapper):
        return wrapper.xpath(".//*[@data-vf-section]/@data-vf-section")

    @staticmethod
    def _option_links(section, include_default=False):
        links = section.xpath(".//a[@data-vf-param]")
        if include_default:
            return links
        return [link for link in links if not link.get("data-vf-default")]

    @staticmethod
    def _href_params(href):
        return parse_qs(urlparse(href).query)

    def _assert_cards(self, path, expected_cards, expected_count):
        response = self._get(path)
        self.assertEqual(self._cards(response), expected_cards, path)
        self.assertEqual(self._count(response), expected_count, path)
        return response

    # HTTP tests ----------------------------------------------------------

    def test_needs_section_requires_root_and_lists_only_visible_children(self):
        response = self._get("/shop")
        doc = self._doc(response)
        desktop = self._wrapper(doc, mobile=False)
        mobile = self._wrapper(doc, mobile=True)
        self.assertIsNotNone(desktop)
        self.assertIsNotNone(mobile)
        self.assertEqual(
            self._section_keys(desktop),
            ["need", "brand", "year", "technology", "body", "passengers", "cycle"],
        )
        self.assertEqual(self._section_keys(mobile), self._section_keys(desktop))
        need_section = self._section(desktop, "need")
        self.assertIsNotNone(need_section)
        self.assertEqual(
            need_section.xpath(".//h3")[0].text_content().strip(),
            "Necesidad",
        )
        option_values = [
            link.get("data-vf-value")
            for link in self._option_links(need_section)
        ]
        self.assertEqual(
            option_values,
            [str(self.need_family.id), str(self.need_work.id)],
        )
        option_labels = [
            link.text_content().strip()
            for link in self._option_links(need_section)
        ]
        self.assertEqual(
            option_labels,
            ["VNT Nec Familiar", "VNT Nec Trabajo"],
        )
        all_link = need_section.xpath(
            ".//a[@data-vf-default='1']"
        )[0]
        self.assertEqual(
            all_link.text_content().strip(), "Todas las necesidades"
        )
        self.assertEqual(all_link.get("aria-current"), "true")

        for name in self.hidden_category_names + self.hidden_product_names:
            self.assertNotIn(name, response.text)

        # La raíz es imprescindible: sin ella no hay sección ni efecto vf_need.
        self.website.vanteras_catalog_need_root_id = False
        self.env.flush_all()
        response = self._get(f"/shop?vf_need={self.need_work.id}")
        self.assertEqual(self._cards(response), self.baseline_cards)
        self.assertEqual(self._count(response), 4)
        doc = self._doc(response)
        desktop = self._wrapper(doc, mobile=False)
        self.assertIsNone(self._section(desktop, "need"))
        self.assertFalse(doc.xpath("//*[@data-vf-section='need']"))

        # El opt-out general desactiva también la sección de necesidades.
        self.website.vanteras_catalog_need_root_id = self.root.id
        self.website.vanteras_catalog_filters = False
        self.env.flush_all()
        response = self._get(f"/shop?vf_need={self.need_work.id}")
        self.assertEqual(self._cards(response), self.baseline_cards)
        self.assertEqual(self._count(response), 4)
        self.assertFalse(
            self._doc(response).xpath("//*[@data-vf-section='need']")
        )

    def test_needs_filter_applies_before_grouping_and_combines(self):
        # Trabajo incluye la versión PHEV no representativa del modelo familiar.
        self._assert_cards(
            f"/shop?vf_need={self.need_work.id}",
            [self.work_bev.name, self.multi_bev.name, self.fam_phev.name],
            3,
        )
        # Familiar muestra una sola tarjeta para el modelo familiar.
        self._assert_cards(
            f"/shop?vf_need={self.need_family.id}",
            [self.fam_bev.name, self.multi_bev.name],
            2,
        )
        self._assert_cards(
            f"/shop?vf_need={self.need_family.id}&vf_tech=phev",
            [self.fam_phev.name],
            1,
        )
        self._assert_cards(
            f"/shop?vf_need={self.need_work.id}&vf_tech=bev",
            [self.work_bev.name, self.multi_bev.name],
            2,
        )
        # Búsqueda nativa y filtros vf_* se combinan con AND en la misma versión.
        self._assert_cards(
            f"/shop?search=Familiar+PHEV&vf_need={self.need_work.id}",
            [self.fam_phev.name],
            1,
        )
        self._assert_cards(
            "/shop?search=Multiprop&vf_need="
            f"{self.need_work.id}",
            [self.multi_bev.name],
            1,
        )
        # El orden no monetario elegido se conserva al filtrar por necesidad.
        self._assert_cards(
            f"/shop?vf_need={self.need_work.id}&order=name+desc",
            [self.multi_bev.name, self.work_bev.name, self.fam_phev.name],
            3,
        )

    def test_hidden_outside_and_malformed_needs_are_ignored(self):
        ignored_values = [
            self.need_empty.id,
            self.need_hidden.id,
            self.need_other_site.id,
            self.need_notsale.id,
            self.need_hidden_shop.id,
            self.need_outside.id,
            self.need_hidden_root.id,
            99999999,
            "abc",
            "-3",
            "0",
        ]
        for value in ignored_values:
            response = self._assert_cards(
                f"/shop?vf_need={value}",
                self.baseline_cards,
                4,
            )
            for name in self.hidden_category_names + self.hidden_product_names:
                self.assertNotIn(name, response.text, str(value))
            desktop = self._wrapper(self._doc(response), mobile=False)
            active = desktop.xpath(
                ".//*[@data-vf-section='need']//a[@aria-current='true']"
                "[not(@data-vf-default)]"
            )
            self.assertFalse(active, value)

        # Un vf_need inválido no impide aplicar los demás filtros válidos.
        self._assert_cards(
            "/shop?vf_need=abc&vf_tech=phev",
            [self.fam_phev.name],
            1,
        )

        # Una raíz marcada «Not in Shop» no ofrece hijas ni filtra.
        self.website.vanteras_catalog_need_root_id = self.root_hidden_shop.id
        self.env.flush_all()
        response = self._get(
            f"/shop?vf_need={self.need_hidden_root.id}"
        )
        self.assertEqual(self._cards(response), self.baseline_cards)
        self.assertEqual(self._count(response), 4)
        self.assertFalse(
            self._doc(response).xpath("//*[@data-vf-section='need']")
        )

    def test_needs_pagination_reset_and_links_preserve_context(self):
        self.website.shop_ppg = 1
        self.env.flush_all()
        work = self.need_work.id
        response = self._get(
            f"/shop?vf_need={work}&search=VNT+Nec&order=name+asc"
        )
        self.assertEqual(self._cards(response), [self.fam_phev.name])
        self.assertEqual(self._count(response), 3)
        doc = self._doc(response)
        page2_hrefs = sorted({
            href
            for href in doc.xpath("//div[@id='o_wsale_pager']//a/@href")
            if "/shop/page/2" in href
        })
        self.assertTrue(page2_hrefs)
        for href in page2_hrefs:
            self.assertIn(f"vf_need={work}", href)
        page2 = self._get(page2_hrefs[0])
        self.assertEqual(self._cards(page2), [self.work_bev.name])
        self.assertEqual(self._count(page2), 3)
        page2_desktop = self._wrapper(self._doc(page2), mobile=False)
        active = page2_desktop.xpath(
            ".//*[@data-vf-section='need']//a[@aria-current='true']"
            "[not(@data-vf-default)]"
        )
        self.assertEqual(len(active), 1)
        self.assertEqual(active[0].get("data-vf-value"), str(work))
        for link in page2_desktop.xpath(".//a[@data-vf-param]"):
            self.assertNotIn("/page/", link.get("href"))
        clear_link = page2_desktop.xpath(".//a[@data-vf-clear='true']")[0]
        self.assertNotIn("/page/", clear_link.get("href"))

        # Los enlaces de necesidad conservan búsqueda y orden, sin importes.
        base_response = self._get("/shop?search=VNT+Nec&order=name+asc")
        base_desktop = self._wrapper(self._doc(base_response), mobile=False)
        need_link = self._section(base_desktop, "need").xpath(
            ".//a[@data-vf-value=$value]", value=str(work)
        )[0]
        link_params = self._href_params(need_link.get("href"))
        self.assertEqual(link_params.get("vf_need"), [str(work)])
        self.assertEqual(link_params.get("search"), ["VNT Nec"])
        self.assertEqual(link_params.get("order"), ["name asc"])
        self.assertNotIn("min_price", link_params)
        self.assertNotIn("max_price", link_params)

        # Limpiar filtros borra vf_need y conserva búsqueda y orden.
        clear = self._wrapper(self._doc(self._get(
            f"/shop?vf_need={work}&search=VNT+Nec&order=name+asc"
        )), mobile=False).xpath(".//a[@data-vf-clear='true']")[0]
        clear_params = self._href_params(clear.get("href"))
        self.assertFalse(
            [key for key in clear_params if key.startswith("vf_")], clear_params
        )
        self.assertEqual(clear_params.get("search"), ["VNT Nec"])
        self.assertEqual(clear_params.get("order"), ["name asc"])
        cleared = self._get(clear.get("href"))
        self.assertEqual(self._count(cleared), self._count(base_response))
        self.assertFalse(
            self._wrapper(self._doc(cleared), mobile=False).xpath(
                ".//*[@data-vf-section='need']//a[@aria-current='true']"
                "[not(@data-vf-default)]"
            )
        )

    def test_need_options_for_public_user_without_auto_classification(self):
        public_user = self.env.ref("base.public_user")
        website_public = self.website.with_user(public_user)
        public_templates = self.env["product.template"].with_user(
            public_user
        ).search(website_public.sale_product_domain())
        options = website_public._vanteras_catalog_filter_options_from_templates(
            public_templates
        )
        self.assertEqual(
            options["needs"],
            {
                self.need_family.id: "VNT Nec Familiar",
                self.need_work.id: "VNT Nec Trabajo",
            },
        )
        for category in (
            self.need_empty,
            self.need_hidden,
            self.need_other_site,
            self.need_notsale,
            self.need_hidden_shop,
            self.need_outside,
            self.need_hidden_root,
        ):
            self.assertNotIn(category.id, options["needs"])

        # Un vehículo con datos técnicos pero sin categorías públicas no se
        # clasifica automáticamente en ninguna necesidad.
        not_classified = self.env["product.template"].create({
            "name": "VNT Nec Sin Clasificar BEV",
            "vehicle_model_id": self.model_outside.id,
            "website_sequence": 1,
            "list_price": 1000.0,
            "sale_ok": True,
            "is_published": True,
            "company_id": self.company.id,
            "taxes_id": [Command.clear()],
            "public_categ_ids": [Command.clear()],
            "vehicle_technology": "bev",
            "vehicle_body_style": "suv",
            "vehicle_year": 2026,
            "vehicle_range_cycle": "wltp",
            "vehicle_range_km": 480.0,
            "vehicle_range_known": True,
            "vehicle_passengers": 5,
            "vehicle_passengers_known": True,
        })
        self.env.flush_all()
        self.assertFalse(not_classified.public_categ_ids)
        public_templates = self.env["product.template"].with_user(
            public_user
        ).search(website_public.sale_product_domain())
        options = website_public._vanteras_catalog_filter_options_from_templates(
            public_templates
        )
        self.assertEqual(
            options["needs"],
            {
                self.need_family.id: "VNT Nec Familiar",
                self.need_work.id: "VNT Nec Trabajo",
            },
        )

    def test_ui_need_section_reuses_desktop_and_mobile_controls(self):
        response = self._get(
            f"/shop?search=VNT+Nec&order=name+asc"
        )
        doc = self._doc(response)
        desktop = self._wrapper(doc, mobile=False)
        mobile = self._wrapper(doc, mobile=True)
        self.assertIsNotNone(desktop)
        self.assertIsNotNone(mobile)
        self.assertEqual(self._section_keys(desktop)[0], "need")
        self.assertEqual(self._section_keys(mobile)[0], "need")
        desktop_need = self._section(desktop, "need")
        mobile_need = self._section(mobile, "need")
        self.assertEqual(
            [link.get("data-vf-value") for link in self._option_links(desktop_need)],
            [link.get("data-vf-value") for link in self._option_links(mobile_need)],
        )
        for link in desktop_need.xpath(".//a[@data-vf-param]"):
            self.assertFalse(
                link.xpath("ancestor::form[contains(@class,'js_attributes')]")
            )
            params = self._href_params(link.get("href"))
            self.assertEqual(params.get("search"), ["VNT Nec"])
            self.assertEqual(params.get("order"), ["name asc"])
            self.assertNotIn("/page/", link.get("href"))

        family_link = desktop_need.xpath(
            ".//a[@data-vf-value=$value]", value=str(self.need_family.id)
        )[0]
        filtered = self._get(family_link.get("href"))
        filtered_doc = self._doc(filtered)
        filtered_desktop = self._wrapper(filtered_doc, mobile=False)
        filtered_mobile = self._wrapper(filtered_doc, mobile=True)
        for wrapper in (filtered_desktop, filtered_mobile):
            active = wrapper.xpath(
                ".//*[@data-vf-section='need']//a[@aria-current='true']"
                "[not(@data-vf-default)]"
            )
            self.assertEqual(len(active), 1)
            self.assertEqual(
                active[0].get("data-vf-value"), str(self.need_family.id)
            )
            self.assertEqual(active[0].get("data-vf-param"), "vf_need")
            toggle_params = self._href_params(active[0].get("href"))
            self.assertNotIn("vf_need", toggle_params)
        self.assertEqual(
            self._cards(filtered),
            [self.fam_bev.name, self.multi_bev.name],
        )
        self.assertEqual(self._count(filtered), 2)
        clear = filtered_desktop.xpath(".//a[@data-vf-clear='true']")[0]
        clear_params = self._href_params(clear.get("href"))
        self.assertFalse(
            [key for key in clear_params if key.startswith("vf_")], clear_params
        )
        self.assertEqual(clear_params.get("search"), ["VNT Nec"])
        self.assertEqual(clear_params.get("order"), ["name asc"])
        cleared = self._get(clear.get("href"))
        self.assertEqual(self._count(cleared), self._count(response))
        self.assertEqual(sorted(self._cards(cleared)), sorted(self._cards(response)))
