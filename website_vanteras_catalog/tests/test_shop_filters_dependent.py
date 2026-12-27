# Part of website_vanteras_catalog. See LICENSE file for full copyright and licensing details.

from urllib.parse import parse_qs, urlparse

from lxml import html as lxml_html

from odoo import Command
from odoo.tests import HttpCase, tagged


@tagged("post_install", "-at_install")
class TestWebsiteVanterasShopDependentFilters(HttpCase):
    """Pruebas HttpCase transaccionales de facetas dependientes ``vf_*``.

    Cada familia debe ofrecer opciones que correspondan a las coincidencias de
    todas las demás selecciones vigentes (búsqueda, categoría, atributos,
    etiquetas y filtros nativos incluidos), sobre versiones visibles antes de
    agrupar. Los datos son sintéticos y viven en la transacción de prueba.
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
            "name": "Sitio sintético VNT dep (otro)",
            "company_id": cls.company.id,
        })

        Category = cls.env["product.public.category"]
        cls.root = Category.create({
            "name": "VNT Dep Raíz Necesidades",
            "not_in_shop": False,
        })
        cls.need_family = Category.create({
            "name": "VNT Dep Necesidad Familiar",
            "parent_id": cls.root.id,
            "sequence": 10,
            "not_in_shop": False,
        })
        cls.sub_family = Category.create({
            "name": "VNT Dep Subcategoría Familiar",
            "parent_id": cls.need_family.id,
            "sequence": 10,
            "not_in_shop": False,
        })
        cls.need_work = Category.create({
            "name": "VNT Dep Necesidad Trabajo",
            "parent_id": cls.root.id,
            "sequence": 20,
            "not_in_shop": False,
        })
        cls.need_other_only = Category.create({
            "name": "VNT Dep Necesidad Solo Otro Sitio",
            "parent_id": cls.root.id,
            "sequence": 30,
            "not_in_shop": False,
        })
        cls.need_other_child = Category.create({
            "name": "VNT Dep Subcategoría Otro Sitio",
            "parent_id": cls.need_other_only.id,
            "sequence": 10,
            "not_in_shop": False,
            "website_id": cls.other_website.id,
        })
        cls.need_hidden_only = Category.create({
            "name": "VNT Dep Necesidad Solo Oculta",
            "parent_id": cls.root.id,
            "sequence": 40,
            "not_in_shop": False,
        })
        cls.need_hidden_child = Category.create({
            "name": "VNT Dep Subcategoría Oculta",
            "parent_id": cls.need_hidden_only.id,
            "sequence": 10,
            "not_in_shop": True,
        })
        cls.cat_suv = Category.create({
            "name": "VNT Dep Categoría General SUV",
            "not_in_shop": False,
        })

        cls.brand_a, cls.brand_b = cls.env["product.vehicle.brand"].create([
            {"name": "VNT Dep Marca Alfa"},
            {"name": "VNT Dep Marca Beta"},
        ])
        (
            cls.model_a,
            cls.model_b,
            cls.model_c,
            cls.model_sub,
            cls.model_other,
            cls.model_hidden,
        ) = cls.env["product.vehicle.model"].create([
            {"name": "VNT Dep Modelo Alfa", "brand_id": cls.brand_a.id},
            {"name": "VNT Dep Modelo Beta", "brand_id": cls.brand_b.id},
            {"name": "VNT Dep Modelo Gamma", "brand_id": cls.brand_b.id},
            {"name": "VNT Dep Modelo Delta", "brand_id": cls.brand_a.id},
            {"name": "VNT Dep Modelo Otro", "brand_id": cls.brand_b.id},
            {"name": "VNT Dep Modelo Oculto", "brand_id": cls.brand_b.id},
        ])

        cls.a_bev = cls._create_template(
            "VNT Dep Alfa BEV",
            cls.model_a,
            10,
            public_categ_ids=[Command.set([
                cls.need_family.id,
                cls.cat_suv.id,
            ])],
            vehicle_technology="bev",
            vehicle_body_style="suv",
            vehicle_year=2025,
            vehicle_range_cycle="wltp",
            vehicle_range_km=480.0,
            vehicle_range_known=True,
            vehicle_passengers=5,
            vehicle_passengers_known=True,
        )
        cls.a_phev = cls._create_template(
            "VNT Dep Alfa PHEV",
            cls.model_a,
            20,
            public_categ_ids=[Command.set([
                cls.need_family.id,
                cls.cat_suv.id,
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
        cls.sub_only = cls._create_template(
            "VNT Dep Alfa Descendiente",
            cls.model_sub,
            15,
            public_categ_ids=[Command.set([cls.sub_family.id])],
            vehicle_technology="bev",
            vehicle_body_style="van",
            vehicle_year=2026,
            vehicle_range_cycle="cltc",
            vehicle_range_km=350.0,
            vehicle_range_known=True,
            vehicle_passengers=5,
            vehicle_passengers_known=True,
        )
        cls.b_bev = cls._create_template(
            "VNT Dep Beta BEV",
            cls.model_b,
            5,
            public_categ_ids=[Command.set([
                cls.need_work.id,
                cls.cat_suv.id,
            ])],
            vehicle_technology="bev",
            vehicle_body_style="suv",
            vehicle_year=2025,
            vehicle_range_cycle="wltp",
            vehicle_range_km=300.0,
            vehicle_range_known=True,
            vehicle_passengers=5,
            vehicle_passengers_known=True,
        )
        cls.b_gas = cls._create_template(
            "VNT Dep Beta Gasolina",
            cls.model_c,
            30,
            public_categ_ids=[Command.set([cls.need_work.id])],
            vehicle_technology="gasoline",
            vehicle_body_style="sedan",
            vehicle_year=2023,
        )
        # Producto visible en el sitio principal pero cuya única necesidad es
        # una subcategoría de otro sitio: no debe sostener ni activar la opción
        # padre al filtrar por necesidad.
        cls.other_child_prod = cls._create_template(
            "VNT Dep Producto Categoría Otro Sitio",
            cls.model_b,
            6,
            public_categ_ids=[Command.set([cls.need_other_child.id])],
            vehicle_technology="bev",
            vehicle_body_style="suv",
            vehicle_year=2025,
            vehicle_range_cycle="wltp",
            vehicle_range_km=300.0,
            vehicle_range_known=True,
            vehicle_passengers=5,
            vehicle_passengers_known=True,
        )
        # Producto cuya única categoría hija está marcada «Not in Shop».
        cls.hidden_child_prod = cls._create_template(
            "VNT Dep Producto Categoría Oculta",
            cls.model_hidden,
            7,
            public_categ_ids=[Command.set([cls.need_hidden_child.id])],
            vehicle_technology="bev",
            vehicle_body_style="coupe",
            vehicle_year=2030,
            vehicle_range_cycle="epa",
            vehicle_range_km=600.0,
            vehicle_range_known=True,
            vehicle_passengers=9,
            vehicle_passengers_known=True,
        )

        cls.visible_tag = cls.env["product.tag"].create({
            "name": "VNT Dep Etiqueta Visible",
            "visible_to_customers": True,
        })
        cls.a_bev.write({"product_tag_ids": [Command.link(cls.visible_tag.id)]})

        cls.attribute = cls.env["product.attribute"].create({
            "name": "VNT Dep Tracción",
            "value_ids": [Command.create({"name": "VNT Dep Integral"})],
        })
        cls.env["product.template.attribute.line"].create({
            "product_tmpl_id": cls.a_bev.id,
            "attribute_id": cls.attribute.id,
            "value_ids": [Command.set(cls.attribute.value_ids.ids)],
        })

        cls.baseline_cards = [
            cls.b_bev.name,
            cls.a_bev.name,
            cls.sub_only.name,
            cls.b_gas.name,
        ]
        cls.hidden_product_names = [
            cls.hidden_child_prod.name,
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
    def _option_values(section):
        if section is None:
            return []
        return [
            link.get("data-vf-value")
            for link in section.xpath(".//a[@data-vf-param]")
            if not link.get("data-vf-default")
        ]

    def _options(self, response, mobile=False):
        wrapper = self._wrapper(self._doc(response), mobile=mobile)
        self.assertIsNotNone(wrapper)
        return {
            key: self._option_values(self._section(wrapper, key))
            for key in self._section_keys(wrapper)
        }

    def _assert_cards(self, path, expected_cards, expected_count):
        response = self._get(path)
        self.assertEqual(self._cards(response), expected_cards, path)
        self.assertEqual(self._count(response), expected_count, path)
        return response

    # Tests ---------------------------------------------------------------

    def test_family_options_follow_other_active_selections(self):
        # Universo base sin filtros vf_*.
        baseline = self._options(self._get("/shop"))
        self.assertEqual(baseline["brand"], [str(self.brand_a.id), str(self.brand_b.id)])
        self.assertEqual(baseline["year"], ["2026", "2025", "2024", "2023"])
        self.assertEqual(baseline["technology"], ["bev", "phev"])
        self.assertEqual(baseline["body"], ["sedan", "suv", "van"])
        self.assertEqual(baseline["passengers"], ["5", "7"])
        self.assertEqual(baseline["cycle"], ["wltp", "cltc"])
        self.assertEqual(
            baseline["need"],
            [str(self.need_family.id), str(self.need_work.id)],
        )

        # Marca Alfa: sus opciones de año/tecnología/carrocería/pasajeros/ciclo
        # salen solo de versiones de Alfa; la marca conserva todas las marcas.
        response = self._assert_cards(
            f"/shop?vf_brand={self.brand_a.id}",
            [self.a_bev.name, self.sub_only.name],
            2,
        )
        options = self._options(response)
        self.assertEqual(options["brand"], [str(self.brand_a.id), str(self.brand_b.id)])
        self.assertEqual(options["year"], ["2026", "2025", "2024"])
        self.assertEqual(options["technology"], ["bev", "phev"])
        self.assertEqual(options["body"], ["suv", "van"])
        self.assertEqual(options["passengers"], ["5", "7"])
        self.assertEqual(options["cycle"], ["wltp", "cltc"])
        self.assertEqual(options["need"], [str(self.need_family.id)])
        self.assertEqual(self._cards(response), [self.a_bev.name, self.sub_only.name])

        # Tecnología BEV: año/carrocería/pasajeros/ciclo solo de versiones BEV.
        response = self._assert_cards(
            "/shop?vf_tech=bev",
            [self.b_bev.name, self.a_bev.name, self.sub_only.name],
            3,
        )
        options = self._options(response)
        self.assertEqual(options["brand"], [str(self.brand_a.id), str(self.brand_b.id)])
        self.assertEqual(options["year"], ["2026", "2025"])
        self.assertEqual(options["technology"], ["bev", "phev"])
        self.assertEqual(options["body"], ["suv", "van"])
        self.assertEqual(options["passengers"], ["5"])
        self.assertEqual(options["cycle"], ["wltp", "cltc"])
        self.assertEqual(
            options["need"],
            [str(self.need_family.id), str(self.need_work.id)],
        )

        # Combinación marca + tecnología: cada familia excluye solo la suya.
        response = self._assert_cards(
            f"/shop?vf_brand={self.brand_a.id}&vf_tech=bev",
            [self.a_bev.name, self.sub_only.name],
            2,
        )
        options = self._options(response)
        self.assertEqual(options["brand"], [str(self.brand_a.id), str(self.brand_b.id)])
        self.assertEqual(options["year"], ["2026", "2025"])
        self.assertEqual(options["technology"], ["bev", "phev"])
        self.assertEqual(options["body"], ["suv", "van"])
        self.assertEqual(options["passengers"], ["5"])
        self.assertEqual(options["cycle"], ["wltp", "cltc"])
        self.assertEqual(options["need"], [str(self.need_family.id)])

        # Búsqueda nativa incluida en el cálculo de opciones.
        response = self._get("/shop?search=Alfa")
        options = self._options(response)
        self.assertEqual(options["brand"], [str(self.brand_a.id)])
        self.assertEqual(options["year"], ["2026", "2025", "2024"])
        self.assertEqual(options["technology"], ["bev", "phev"])
        self.assertEqual(options["body"], ["suv", "van"])
        self.assertEqual(options["passengers"], ["5", "7"])
        self.assertEqual(options["cycle"], ["wltp", "cltc"])
        self.assertEqual(options["need"], [str(self.need_family.id)])

        # Categoría nativa incluida en el cálculo de opciones.
        response = self._get(self.cat_suv.website_url)
        options = self._options(response)
        self.assertEqual(options["brand"], [str(self.brand_a.id), str(self.brand_b.id)])
        self.assertEqual(options["year"], ["2025", "2024"])
        self.assertEqual(options["technology"], ["bev", "phev"])
        self.assertEqual(options["body"], ["suv"])
        self.assertEqual(options["passengers"], ["5", "7"])
        self.assertEqual(options["cycle"], ["wltp", "cltc"])
        self.assertEqual(
            options["need"],
            [str(self.need_family.id), str(self.need_work.id)],
        )

    def test_native_attribute_and_tag_filters_restrict_options(self):
        slug = self.env["ir.http"]._slug
        attribute_slug = slug(self.attribute)
        value_slug = slug(self.attribute.value_ids[:1])

        response = self._get(f"/shop?{attribute_slug}={value_slug}")
        self.assertEqual(self._cards(response), [self.a_bev.name])
        options = self._options(response)
        self.assertEqual(options["brand"], [str(self.brand_a.id)])
        self.assertEqual(options["year"], ["2025"])
        self.assertEqual(options["technology"], ["bev"])
        self.assertEqual(options["body"], ["suv"])
        self.assertEqual(options["passengers"], ["5"])
        self.assertEqual(options["cycle"], ["wltp"])
        self.assertEqual(options["need"], [str(self.need_family.id)])

        tag_slug = slug(self.visible_tag)
        response = self._get(f"/shop?tags={tag_slug}")
        self.assertEqual(self._cards(response), [self.a_bev.name])
        options = self._options(response)
        self.assertEqual(options["brand"], [str(self.brand_a.id)])
        self.assertEqual(options["year"], ["2025"])
        self.assertEqual(options["technology"], ["bev"])
        self.assertEqual(options["body"], ["suv"])
        self.assertEqual(options["passengers"], ["5"])
        self.assertEqual(options["cycle"], ["wltp"])
        self.assertEqual(options["need"], [str(self.need_family.id)])

    def test_category_ignored_params_not_resurrected_in_keep_or_pager(self):
        self.website.shop_ppg = 1
        self.env.flush_all()
        path = self.need_work.website_url
        # vf_brand es válido en la categoría; vf_year 2026 solo existe fuera.
        response = self._get(
            f"{path}?vf_brand={self.brand_b.id}&vf_year=2026&order=name+asc"
        )
        self.assertEqual(self._cards(response), [self.b_bev.name])
        self.assertEqual(self._count(response), 2)
        doc = self._doc(response)
        wrapper = self._wrapper(doc)
        # La categoría ya impone una necesidad: no se muestra la sección.
        self.assertIsNone(self._section(wrapper, "need"))
        self.assertFalse(doc.xpath("//*[@data-vf-section='need']"))
        # Estado activo: solo la marca válida.
        active_brand = wrapper.xpath(
            ".//*[@data-vf-section='brand']//a[@aria-current='true']"
            "[not(@data-vf-default)]"
        )
        self.assertEqual(len(active_brand), 1)
        self.assertEqual(active_brand[0].get("data-vf-value"), str(self.brand_b.id))
        active_year = wrapper.xpath(
            ".//*[@data-vf-section='year']//a[@aria-current='true']"
            "[not(@data-vf-default)]"
        )
        self.assertFalse(active_year)

        hrefs = doc.xpath("//a/@href")
        for href in hrefs:
            self.assertNotIn("vf_year=2026", href)
            self.assertNotIn("vf_need=", href)
        # Los enlaces de orden (keep) y el paginador no deben resucitar el año
        # ignorado; sí conservan la marca válida.
        keep_and_pager_hrefs = doc.xpath(
            "//a[not(@data-vf-param)]/@href"
        )
        for href in keep_and_pager_hrefs:
            params = parse_qs(urlparse(href).query)
            self.assertNotIn("vf_year", params, href)
            self.assertNotIn("vf_need", params, href)
        keep_brand_hrefs = [
            href for href in keep_and_pager_hrefs
            if parse_qs(urlparse(href).query).get("vf_brand") == [str(self.brand_b.id)]
        ]
        self.assertTrue(keep_brand_hrefs, "keep()/pager deben conservar la marca válida")
        pager_hrefs = sorted({
            href for href in keep_and_pager_hrefs if "/page/2" in href
        })
        self.assertTrue(pager_hrefs)
        for href in pager_hrefs:
            self.assertIn(f"vf_brand={self.brand_b.id}", href)
            self.assertNotIn("vf_year", href)

        page2 = self._get(pager_hrefs[0])
        self.assertEqual(self._cards(page2), [self.b_gas.name])
        self.assertEqual(self._count(page2), 2)

        # Limpiar filtros borra todos los vf_* y conserva ruta y orden.
        clear = wrapper.xpath(".//a[@data-vf-clear='true']")[0]
        clear_href = clear.get("href")
        clear_params = parse_qs(urlparse(clear_href).query)
        self.assertFalse(
            [key for key in clear_params if key.startswith("vf_")], clear_params
        )
        self.assertEqual(urlparse(clear_href).path, path)
        self.assertEqual(clear_params.get("order"), ["name asc"])
        cleared = self._get(clear_href)
        self.assertEqual(self._count(cleared), 2)
        cleared_wrapper = self._wrapper(self._doc(cleared))
        self.assertFalse(
            cleared_wrapper.xpath(
                ".//a[@aria-current='true'][not(@data-vf-default)]"
            )
        )

        # Un vf_* inválido aislado tampoco se propaga a ningún enlace.
        self.website.shop_ppg = 10
        self.env.flush_all()
        response = self._get(f"{path}?vf_brand={self.brand_a.id}")
        self.assertEqual(self._cards(response), [self.b_bev.name, self.b_gas.name])
        self.assertEqual(self._count(response), 2)
        doc = self._doc(response)
        for href in doc.xpath("//a/@href"):
            self.assertNotIn(f"vf_brand={self.brand_a.id}", href)
        for href in doc.xpath("//a[not(@data-vf-param)]/@href"):
            params = parse_qs(urlparse(href).query)
            self.assertNotIn("vf_brand", params, href)

    def test_vf_need_covers_visible_descendants_and_ignores_other_sites(self):
        # La opción padre Familiar incluye su subcategoría visible.
        response = self._assert_cards(
            f"/shop?vf_need={self.need_family.id}",
            [self.a_bev.name, self.sub_only.name],
            2,
        )
        options = self._options(response)
        self.assertEqual(
            options["need"],
            [str(self.need_family.id), str(self.need_work.id)],
        )
        self.assertNotIn(str(self.need_other_only.id), options["need"])
        self.assertNotIn(str(self.need_hidden_only.id), options["need"])
        for name in self.hidden_product_names:
            self.assertNotIn(name, response.text)

        # La opción padre no se sostiene solo por una subcategoría de otro
        # sitio ni por una subcategoría fuera de tienda.
        self.assertNotIn(
            f"vf_need={self.need_other_only.id}",
            response.text,
        )
        response = self._assert_cards(
            f"/shop?vf_need={self.need_other_only.id}",
            self.baseline_cards,
            4,
        )
        options = self._options(response)
        self.assertNotIn(str(self.need_other_only.id), options["need"])
        self.assertNotIn("VNT Dep Subcategoría Otro Sitio", response.text)

        response = self._assert_cards(
            f"/shop?vf_need={self.need_hidden_only.id}",
            self.baseline_cards,
            4,
        )
        options = self._options(response)
        self.assertNotIn(str(self.need_hidden_only.id), options["need"])
        self.assertNotIn("VNT Dep Subcategoría Oculta", response.text)

        # En la categoría que ya impone una necesidad, la sección se oculta y
        # vf_need se ignora sin resucitar en enlaces ni paginación.
        category_path = self.need_family.website_url
        response = self._get(
            f"{category_path}?vf_need={self.need_work.id}"
        )
        self.assertEqual(self._cards(response), [self.a_bev.name, self.sub_only.name])
        doc = self._doc(response)
        self.assertFalse(doc.xpath("//*[@data-vf-section='need']"))
        for href in doc.xpath("//a/@href"):
            self.assertNotIn("vf_need", parse_qs(urlparse(href).query), href)

        # También en una subcategoría descendiente de la necesidad.
        sub_path = self.sub_family.website_url
        response = self._get(f"{sub_path}?vf_need={self.need_work.id}")
        self.assertEqual(self._cards(response), [self.sub_only.name])
        doc = self._doc(response)
        self.assertFalse(doc.xpath("//*[@data-vf-section='need']"))
        for href in doc.xpath("//a/@href"):
            self.assertNotIn("vf_need", parse_qs(urlparse(href).query), href)

        # Una categoría general no impone una necesidad: la sección sigue.
        response = self._get(self.cat_suv.website_url)
        wrapper = self._wrapper(self._doc(response))
        self.assertIsNotNone(self._section(wrapper, "need"))
        self.assertEqual(
            self._option_values(self._section(wrapper, "need")),
            [str(self.need_family.id), str(self.need_work.id)],
        )

    def test_cycle_and_range_stay_linked_with_dependent_options(self):
        response = self._get(f"/shop?vf_brand={self.brand_a.id}")
        wrapper = self._wrapper(self._doc(response))
        self.assertIsNone(self._section(wrapper, "range"))
        self.assertEqual(
            self._option_values(self._section(wrapper, "cycle")),
            ["wltp", "cltc"],
        )

        response = self._get(
            f"/shop?vf_brand={self.brand_a.id}&vf_cycle=wltp"
        )
        wrapper = self._wrapper(self._doc(response))
        self.assertEqual(
            self._option_values(self._section(wrapper, "cycle")),
            ["wltp", "cltc"],
        )
        self.assertEqual(
            self._option_values(self._section(wrapper, "range")),
            ["400-499"],
        )
        self.assertEqual(self._cards(response), [self.a_bev.name])

        response = self._assert_cards(
            f"/shop?vf_brand={self.brand_a.id}&vf_cycle=cltc&vf_range=300-399",
            [self.sub_only.name],
            1,
        )
        wrapper = self._wrapper(self._doc(response))
        self.assertEqual(
            self._option_values(self._section(wrapper, "cycle")),
            ["wltp", "cltc"],
        )
        self.assertEqual(
            self._option_values(self._section(wrapper, "range")),
            ["300-399", "400-499"],
        )
        options = self._options(response)
        # Con ciclo+tramo activos, las demás familias se restringen.
        self.assertEqual(options["brand"], [str(self.brand_a.id)])
        self.assertEqual(options["year"], ["2026"])
        self.assertEqual(options["body"], ["van"])

        # Cambiar de ciclo limpia el tramo anterior.
        cycle_section = self._section(wrapper, "cycle")
        wltp_link = cycle_section.xpath(".//a[@data-vf-value='wltp']")[0]
        params = parse_qs(urlparse(wltp_link.get("href")).query)
        self.assertEqual(params.get("vf_cycle"), ["wltp"])
        self.assertNotIn("vf_range", params)

    def test_dependent_ui_is_consistent_mobile_and_desktop(self):
        response = self._get(
            f"/shop?search=VNT+Dep&order=name+asc"
            f"&vf_brand={self.brand_a.id}&vf_tech=bev"
        )
        doc = self._doc(response)
        desktop = self._wrapper(doc, mobile=False)
        mobile = self._wrapper(doc, mobile=True)
        self.assertIsNotNone(desktop)
        self.assertIsNotNone(mobile)
        self.assertEqual(self._section_keys(desktop), self._section_keys(mobile))
        for key in self._section_keys(desktop):
            self.assertEqual(
                self._option_values(self._section(desktop, key)),
                self._option_values(self._section(mobile, key)),
                key,
            )
        # Estado activo y limpieza visibles en ambos.
        for wrapper in (desktop, mobile):
            active = wrapper.xpath(
                ".//*[@data-vf-section='brand']//a[@aria-current='true']"
                "[not(@data-vf-default)]"
            )
            self.assertEqual(len(active), 1)
            self.assertEqual(active[0].get("data-vf-value"), str(self.brand_a.id))
            clear = wrapper.xpath(".//a[@data-vf-clear='true']")
            self.assertEqual(len(clear), 1)
            clear_params = parse_qs(urlparse(clear[0].get("href")).query)
            self.assertFalse(
                [p for p in clear_params if p.startswith("vf_")], clear_params
            )
            self.assertEqual(clear_params.get("search"), ["VNT Dep"])
            self.assertEqual(clear_params.get("order"), ["name asc"])
        self.assertEqual(
            self._cards(response),
            [self.a_bev.name, self.sub_only.name],
        )

    def test_dependent_options_have_no_n_plus_one_per_value(self):
        website = self.website
        public_user = self.env.ref("base.public_user")
        website_public = website.with_user(public_user)
        templates = self.env["product.template"].with_user(public_user).search(
            website_public.sale_product_domain()
        )
        templates.fetch([
            "public_categ_ids",
            "vehicle_brand_id",
            "vehicle_brand_name",
            "vehicle_year",
            "vehicle_technology",
            "vehicle_body_style",
            "vehicle_passengers",
            "vehicle_passengers_known",
            "vehicle_range_cycle",
            "vehicle_range_known",
            "vehicle_range_km",
        ])
        raw_params = {"vf_year": "2025"}
        # Calentamiento (cachés y búsqueda de necesidades).
        website_public._vanteras_catalog_filter_state_from_templates(
            templates, raw_params
        )
        self.env.flush_all()
        count0 = self.env.cr.sql_log_count
        options_one, active_one = (
            website_public._vanteras_catalog_filter_state_from_templates(
                templates, raw_params
            )
        )
        self.env.flush_all()
        delta_small = self.env.cr.sql_log_count - count0
        self.assertIn("vf_year", active_one)

        # Añadir muchas marcas/años alternativos no debe multiplicar consultas
        # por cada valor distinto de opción.
        extra_brands = self.env["product.vehicle.brand"].create([
            {"name": f"VNT Dep Marca Escala {index}"}
            for index in range(12)
        ])
        extra_models = self.env["product.vehicle.model"].create([
            {
                "name": f"VNT Dep Modelo Escala {index}",
                "brand_id": brand.id,
            }
            for index, brand in enumerate(extra_brands)
        ])
        for index, model in enumerate(extra_models):
            self._create_template(
                f"VNT Dep Escala {index}",
                model,
                100 + index,
                vehicle_technology="bev",
                vehicle_body_style="suv",
                vehicle_year=2025,
                vehicle_range_cycle="wltp",
                vehicle_range_km=300.0,
                vehicle_range_known=True,
                vehicle_passengers=5,
                vehicle_passengers_known=True,
            )
        self.env.flush_all()
        templates = self.env["product.template"].with_user(public_user).search(
            website_public.sale_product_domain()
        )
        templates.fetch([
            "public_categ_ids",
            "vehicle_brand_id",
            "vehicle_brand_name",
            "vehicle_year",
            "vehicle_technology",
            "vehicle_body_style",
            "vehicle_passengers",
            "vehicle_passengers_known",
            "vehicle_range_cycle",
            "vehicle_range_known",
            "vehicle_range_km",
        ])
        website_public._vanteras_catalog_filter_state_from_templates(
            templates, raw_params
        )
        self.env.flush_all()
        count0 = self.env.cr.sql_log_count
        options_many, active_many = (
            website_public._vanteras_catalog_filter_state_from_templates(
                templates, raw_params
            )
        )
        self.env.flush_all()
        delta_many = self.env.cr.sql_log_count - count0
        self.assertIn("vf_year", active_many)
        self.assertGreater(len(options_many["brands"]), len(options_one["brands"]))
        self.assertLessEqual(delta_many, max(delta_small, 3))
