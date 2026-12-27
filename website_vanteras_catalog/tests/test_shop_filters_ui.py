# Part of website_vanteras_catalog. See LICENSE file for full copyright and licensing details.

from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

from lxml import html as lxml_html

from odoo import Command
from odoo.tests import HttpCase, common as odoo_tests_common, tagged


@tagged("post_install", "-at_install")
class TestWebsiteVanterasShopFiltersUI(HttpCase):
    """Pruebas HttpCase transaccionales de la interfaz QWeb de filtros ``vf_*``.

    Los datos son sintéticos y viven en la transacción de prueba. La interfaz
    solo aparece con ``website.vanteras_catalog_filters`` activo en el sitio y
    únicamente cuando hay opciones visibles.
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # El runner local graba screencasts y su limpieza compite con el cierre
        # del WebSocket de Chrome (BrokenPipe aleatorio en ``stopScreencast``).
        # En estas pruebas se desactiva solo el grabador en memoria; no se
        # modifica la configuración global de Odoo ni de Docker.
        cls.enterClassContext(patch.object(
            odoo_tests_common,
            "Screencaster",
            lambda *args, **kwargs: odoo_tests_common.NoScreencast(),
        ))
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
            "name": "Sitio sintético VNT UI (otro)",
            "company_id": cls.company.id,
        })

        cls.cat_suv = cls.env["product.public.category"].create({
            "name": "VNT UI Necesidad SUV",
            "not_in_shop": False,
        })
        cls.cat_van = cls.env["product.public.category"].create({
            "name": "VNT UI Necesidad Van",
            "not_in_shop": False,
        })

        cls.brand_a, cls.brand_b = cls.env["product.vehicle.brand"].create([
            {"name": "VNT UI Marca Alfa"},
            {"name": "VNT UI Marca Beta"},
        ])
        cls.brand_hidden = cls.env["product.vehicle.brand"].create({
            "name": "VNT UI Marca Oculta",
        })

        (
            cls.model_a,
            cls.model_b,
            cls.model_c,
            cls.model_d,
            cls.model_hidden,
        ) = cls.env["product.vehicle.model"].create([
            {"name": "VNT UI Modelo Alfa", "brand_id": cls.brand_a.id},
            {"name": "VNT UI Modelo Beta", "brand_id": cls.brand_b.id},
            {"name": "VNT UI Modelo Gamma", "brand_id": cls.brand_a.id},
            {"name": "VNT UI Modelo Delta", "brand_id": cls.brand_b.id},
            {"name": "VNT UI Modelo Oculto", "brand_id": cls.brand_hidden.id},
        ])

        cls.a_bev = cls._create_template(
            "VNT UI Alfa BEV",
            cls.model_a,
            10,
            public_categ_ids=[Command.set([cls.cat_suv.id])],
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
            "VNT UI Alfa PHEV",
            cls.model_a,
            20,
            public_categ_ids=[Command.set([cls.cat_suv.id])],
            vehicle_technology="phev",
            vehicle_body_style="suv",
            vehicle_year=2024,
            vehicle_range_cycle="cltc",
            vehicle_range_km=450.0,
            vehicle_range_known=True,
            vehicle_passengers=7,
            vehicle_passengers_known=True,
        )
        cls.b_bev = cls._create_template(
            "VNT UI Beta BEV",
            cls.model_b,
            5,
            public_categ_ids=[Command.set([cls.cat_suv.id])],
            vehicle_technology="bev",
            vehicle_body_style="suv",
            vehicle_year=2025,
            vehicle_range_cycle="wltp",
            vehicle_range_km=300.0,
            vehicle_range_known=True,
            vehicle_passengers=5,
            vehicle_passengers_known=True,
        )
        cls.c_van = cls._create_template(
            "VNT UI Gamma Van",
            cls.model_c,
            25,
            public_categ_ids=[Command.set([cls.cat_van.id])],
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
            "VNT UI Delta Gasolina",
            cls.model_d,
            30,
            vehicle_technology="gasoline",
            vehicle_body_style="sedan",
            vehicle_year=2023,
        )
        cls.hidden = cls._create_template(
            "VNT UI Oculta Sin Publicar",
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
            "VNT UI Producto Otro Sitio",
            cls.model_d,
            7,
            website_id=cls.other_website.id,
            vehicle_technology="bev",
            vehicle_body_style="coupe",
            vehicle_year=2098,
        )

        cls.baseline_cards = [
            cls.b_bev.name,
            cls.a_bev.name,
            cls.c_van.name,
            cls.d_gas.name,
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

    # HTTP tests ----------------------------------------------------------

    def test_ui_visible_only_with_opt_in_and_with_options(self):
        response = self._get("/shop")
        doc = self._doc(response)
        wrappers = doc.xpath(
            "//*[contains(concat(' ', normalize-space(@class), ' '), "
            "' o_vanteras_shop_filters ')]"
        )
        self.assertEqual(len(wrappers), 2, "Debe haber barra lateral y offcanvas.")
        desktop = self._wrapper(doc, mobile=False)
        mobile = self._wrapper(doc, mobile=True)
        self.assertIsNotNone(desktop)
        self.assertIsNotNone(mobile)

        expected_keys = [
            "brand",
            "year",
            "technology",
            "body",
            "passengers",
            "cycle",
        ]
        self.assertEqual(self._section_keys(desktop), expected_keys)
        self.assertEqual(self._section_keys(mobile), expected_keys)
        # Sin ciclo activo no se muestra la sección de autonomía.
        self.assertIsNone(self._section(desktop, "range"))
        self.assertEqual(
            [node.text_content().strip() for node in desktop.xpath(".//h3")],
            [
                "Marca",
                "Año",
                "Tecnología",
                "Carrocería",
                "Pasajeros",
                "Ciclo de autonomía",
            ],
        )

        brand_labels = [
            link.text_content().strip()
            for link in self._option_links(self._section(desktop, "brand"))
        ]
        self.assertEqual(brand_labels, ["VNT UI Marca Alfa", "VNT UI Marca Beta"])
        self.assertNotIn("VNT UI Marca Oculta", response.text)

        tech_values = [
            link.get("data-vf-value")
            for link in self._option_links(self._section(desktop, "technology"))
        ]
        self.assertEqual(tech_values, ["bev", "phev"])
        tech_labels = [
            link.text_content().strip()
            for link in self._option_links(self._section(desktop, "technology"))
        ]
        self.assertEqual(tech_labels, ["BEV", "PHEV"])

        year_values = [
            link.get("data-vf-value")
            for link in self._option_links(self._section(desktop, "year"))
        ]
        self.assertEqual(year_values, ["2026", "2025", "2024", "2023"])
        passenger_values = [
            link.get("data-vf-value")
            for link in self._option_links(self._section(desktop, "passengers"))
        ]
        self.assertEqual(passenger_values, ["5", "7"])
        self.assertEqual(
            self._option_links(self._section(desktop, "passengers"))[-1]
            .text_content()
            .strip(),
            "7 pasajeros",
        )
        # Móvil ofrece las mismas opciones que escritorio.
        for key in expected_keys:
            self.assertEqual(
                [
                    link.get("data-vf-value")
                    for link in self._option_links(self._section(mobile, key))
                ],
                [
                    link.get("data-vf-value")
                    for link in self._option_links(self._section(desktop, key))
                ],
                key,
            )

        # Sin opt-in no hay interfaz nueva ni efecto de vf_*.
        self.website.vanteras_catalog_filters = False
        self.env.flush_all()
        response = self._get(f"/shop?vf_tech=bev")
        doc = self._doc(response)
        self.assertFalse(
            doc.xpath(
                "//*[contains(concat(' ', normalize-space(@class), ' '), "
                "' o_vanteras_shop_filters ')]"
            )
        )
        self.assertFalse(
            doc.xpath("//a[contains(@href, 'vf_')]"),
            "Sin opt-in no deben existir enlaces con parámetros vf_*",
        )
        self.assertEqual(self._cards(response), self.baseline_cards)

        # Con opt-in pero sin opciones visibles, los filtros no se muestran.
        self.website.vanteras_catalog_filters = True
        self.env.flush_all()
        response = self._get("/shop?search=ZZZ_SinResultados_UI")
        doc = self._doc(response)
        self.assertFalse(
            doc.xpath(
                "//*[contains(concat(' ', normalize-space(@class), ' '), "
                "' o_vanteras_shop_filters ')]"
            )
        )

    def test_ui_links_preserve_search_order_and_clear_restores(self):
        response = self._get("/shop?search=VNT+UI&order=name+asc")
        doc = self._doc(response)
        desktop = self._wrapper(doc)
        self.assertIsNotNone(desktop)
        brand_section = self._section(desktop, "brand")
        option = brand_section.xpath(
            ".//a[@data-vf-value=$value]", value=str(self.brand_a.id)
        )[0]
        href = option.get("href")
        params = self._href_params(href)
        self.assertEqual(params.get("vf_brand"), [str(self.brand_a.id)])
        self.assertEqual(params.get("search"), ["VNT UI"])
        self.assertEqual(params.get("order"), ["name asc"])
        self.assertNotIn("min_price", params)
        self.assertNotIn("max_price", params)

        filtered = self._get(href)
        filtered_doc = self._doc(filtered)
        filtered_wrapper = self._wrapper(filtered_doc)
        active = filtered_wrapper.xpath(
            ".//*[@data-vf-section='brand']//a[@aria-current='true']"
        )
        self.assertEqual(len(active), 1)
        self.assertEqual(active[0].get("data-vf-value"), str(self.brand_a.id))
        self.assertEqual(
            sorted(self._cards(filtered)),
            sorted([self.a_bev.name, self.c_van.name]),
        )
        self.assertEqual(self._count(filtered), 2)

        # El enlace activo permite desactivar el propio filtro.
        toggle_href = active[0].get("href")
        toggle_params = self._href_params(toggle_href)
        self.assertNotIn("vf_brand", toggle_params)
        self.assertEqual(toggle_params.get("search"), ["VNT UI"])

        clear = filtered_wrapper.xpath(".//a[@data-vf-clear='true']")
        self.assertEqual(len(clear), 1)
        self.assertEqual(clear[0].text_content().strip(), "Limpiar filtros")
        clear_href = clear[0].get("href")
        clear_params = self._href_params(clear_href)
        self.assertFalse(
            [key for key in clear_params if key.startswith("vf_")], clear_params
        )
        self.assertEqual(clear_params.get("search"), ["VNT UI"])
        self.assertEqual(clear_params.get("order"), ["name asc"])
        self.assertNotIn("min_price", clear_params)
        self.assertNotIn("max_price", clear_params)

        cleared = self._get(clear_href)
        self.assertEqual(sorted(self._cards(cleared)), sorted(self.baseline_cards))
        cleared_doc = self._doc(cleared)
        self.assertFalse(
            self._wrapper(cleared_doc).xpath(
                ".//a[@aria-current='true'][not(@data-vf-default)]"
            )
        )

        # Categoría nativa: los enlaces la conservan y filtran dentro de ella.
        category_path = self.cat_suv.website_url
        response = self._get(f"{category_path}?vf_brand={self.brand_a.id}")
        doc = self._doc(response)
        desktop = self._wrapper(doc)
        self.assertIsNotNone(desktop)
        for link in desktop.xpath(".//a[@data-vf-param]"):
            link_href = link.get("href")
            self.assertTrue(
                urlparse(link_href).path == category_path,
                f"{link_href} debe conservar {category_path}",
            )
        self.assertEqual(self._cards(response), [self.a_bev.name])
        clear = desktop.xpath(".//a[@data-vf-clear='true']")[0]
        self.assertTrue(
            urlparse(clear.get("href")).path == category_path,
            clear.get("href"),
        )
        self.assertNotIn("vf_", self._href_params(clear.get("href")))

    def test_ui_cycle_range_never_mixes_cycles(self):
        response = self._get("/shop?vf_cycle=wltp&vf_range=400-499")
        doc = self._doc(response)
        desktop = self._wrapper(doc)
        cycle_section = self._section(desktop, "cycle")
        active_cycle = cycle_section.xpath(".//a[@aria-current='true']")
        self.assertEqual(len(active_cycle), 1)
        self.assertEqual(active_cycle[0].get("data-vf-value"), "wltp")

        other_cycle = cycle_section.xpath(".//a[@data-vf-value='cltc']")[0]
        other_params = self._href_params(other_cycle.get("href"))
        self.assertEqual(other_params.get("vf_cycle"), ["cltc"])
        self.assertNotIn("vf_range", other_params)

        range_section = self._section(desktop, "range")
        self.assertIsNotNone(range_section)
        range_links = self._option_links(range_section)
        self.assertEqual(
            [link.get("data-vf-value") for link in range_links],
            ["300-399", "400-499"],
        )
        active_range = range_section.xpath(".//a[@aria-current='true']")
        self.assertEqual(len(active_range), 1)
        self.assertEqual(active_range[0].get("data-vf-value"), "400-499")
        active_params = self._href_params(active_range[0].get("href"))
        self.assertNotIn("vf_range", active_params)
        self.assertEqual(active_params.get("vf_cycle"), ["wltp"])

        lower_band = range_links[0]
        lower_params = self._href_params(lower_band.get("href"))
        self.assertEqual(lower_params.get("vf_cycle"), ["wltp"])
        self.assertEqual(lower_params.get("vf_range"), ["300-399"])
        # Sin ciclo activo la sección de autonomía no existe.
        no_cycle = self._get("/shop?vf_brand=" + str(self.brand_a.id))
        no_cycle_desktop = self._wrapper(self._doc(no_cycle))
        self.assertIsNone(self._section(no_cycle_desktop, "range"))
        self.assertEqual(self._cards(response), [self.a_bev.name])

    def test_ui_pagination_keeps_filters_and_filter_links_drop_page(self):
        self.website.shop_ppg = 1
        self.env.flush_all()
        response = self._get(f"/shop?vf_brand={self.brand_a.id}")
        self.assertEqual(self._cards(response), [self.a_bev.name])
        self.assertEqual(self._count(response), 2)
        doc = self._doc(response)
        page2_hrefs = sorted({
            href
            for href in doc.xpath("//div[@id='o_wsale_pager']//a/@href")
            if "/shop/page/2" in href
        })
        self.assertTrue(page2_hrefs)
        for href in page2_hrefs:
            self.assertIn(f"vf_brand={self.brand_a.id}", href)

        page2 = self._get(page2_hrefs[0])
        self.assertEqual(self._cards(page2), [self.c_van.name])
        self.assertEqual(self._count(page2), 2)
        page2_desktop = self._wrapper(self._doc(page2))
        active = page2_desktop.xpath(
            ".//*[@data-vf-section='brand']//a[@aria-current='true']"
        )
        self.assertEqual(len(active), 1)
        self.assertEqual(active[0].get("data-vf-value"), str(self.brand_a.id))
        for link in page2_desktop.xpath(".//a[@data-vf-param]"):
            self.assertNotIn("/page/", link.get("href"))
        self.assertNotIn(
            "/page/",
            page2_desktop.xpath(".//a[@data-vf-clear='true']")[0].get("href"),
        )

    def test_ui_accessibility_and_no_duplicate_ids(self):
        response = self._get("/shop?vf_tech=bev")
        doc = self._doc(response)
        desktop = self._wrapper(doc, mobile=False)
        mobile = self._wrapper(doc, mobile=True)
        self.assertIsNotNone(desktop)
        self.assertIsNotNone(mobile)

        # Ningún control nuevo está dentro del formulario JS de atributos.
        links = doc.xpath(
            "//*[contains(concat(' ', normalize-space(@class), ' '), "
            "' o_vanteras_shop_filters ')]//a"
        )
        self.assertTrue(links)
        for link in links:
            self.assertFalse(
                link.xpath("ancestor::form[contains(@class,'js_attributes')]")
            )
            self.assertTrue(link.get("href"), link)
            self.assertTrue(link.text_content().strip(), link)
            self.assertNotEqual(link.get("tabindex"), "-1")

        active = desktop.xpath(
            ".//*[@data-vf-section='technology']//a[@aria-current='true']"
            "[not(@data-vf-default)]"
        )
        self.assertEqual(len(active), 1)
        self.assertEqual(active[0].get("data-vf-value"), "bev")
        self.assertEqual(active[0].get("data-vf-param"), "vf_tech")
        self.assertEqual(
            len(desktop.xpath(
                ".//a[@aria-current='true'][not(@data-vf-default)]"
            )),
            1,
        )

        # Encabezados de escritorio y acordeón móvil con aria-controls válido.
        self.assertEqual(len(desktop.xpath(".//h3")), len(self._section_keys(desktop)))
        buttons = mobile.xpath(".//button[@data-bs-toggle='collapse']")
        self.assertEqual(len(buttons), len(self._section_keys(mobile)))
        for button in buttons:
            controls = button.get("aria-controls")
            self.assertTrue(controls)
            self.assertEqual(
                len(doc.xpath("//*[@id=$node_id]", node_id=controls)),
                1,
                controls,
            )
            self.assertIn(button.get("aria-expanded"), ("true", "false"))

        # Sin IDs duplicados entre barra lateral y offcanvas para los controles
        # nuevos.
        new_ids = doc.xpath("//*[@id[starts-with(., 'o_vanteras_filter')]]/@id")
        self.assertTrue(new_ids)
        self.assertEqual(len(new_ids), len(set(new_ids)))

    # Browser tests (transaccionales, Chrome headless) ---------------------

    def _browser_js(self, path, code, ready, size, touch):
        original_size = self.browser_size
        original_touch = self.touch_enabled
        self.browser_size = size
        self.touch_enabled = touch
        try:
            self.browser_js(path, code, ready=ready, login=None, timeout=120)
        finally:
            self.browser_size = original_size
            self.touch_enabled = original_touch

    def test_browser_desktop_filters_flow(self):
        ready = (
            "document.querySelector('#products_grid_before .o_vanteras_shop_filters')"
            " && document.querySelectorAll('#o_wsale_products_grid "
            "article.oe_product_cart').length > 0"
        )
        code = """(async function () {
            const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
            const waitFor = async (fn, timeout = 15000) => {
                const t0 = performance.now();
                while (performance.now() - t0 < timeout) {
                    if (fn()) { return true; }
                    await sleep(100);
                }
                return false;
            };
            const desktop = document.querySelector(
                '#products_grid_before .o_vanteras_shop_filters');
            if (!desktop) { console.error('UI escritorio: faltan filtros'); return; }
            if (desktop.getBoundingClientRect().width === 0) {
                console.error('UI escritorio: filtros no visibles'); return;
            }
            const keys = Array.from(
                desktop.querySelectorAll('[data-vf-section]')
            ).map((el) => el.getAttribute('data-vf-section'));
            const expected = ['brand', 'year', 'technology', 'body',
                              'passengers', 'cycle'];
            if (keys.join(',') !== expected.join(',')) {
                console.error('UI escritorio: secciones inesperadas ' + keys.join(','));
                return;
            }
            const brandLink = desktop.querySelector(
                '[data-vf-section="brand"] a[data-vf-param]:not([data-vf-default])');
            if (!brandLink) { console.error('UI escritorio: falta enlace de marca'); return; }
            brandLink.focus();
            if (document.activeElement !== brandLink) {
                console.error('UI escritorio: enlace de filtro no enfocable'); return;
            }
            const href = brandLink.getAttribute('href');
            if (!href.includes('vf_brand=') || !href.includes('search=') ||
                !href.includes('order=')) {
                console.error('UI escritorio: href no preserva búsqueda/orden: ' + href);
                return;
            }
            const baseCards = document.querySelectorAll(
                '#o_wsale_products_grid article.oe_product_cart').length;
            const filteredRes = await fetch(href, {credentials: 'same-origin'});
            const filteredDoc = new DOMParser().parseFromString(
                await filteredRes.text(), 'text/html');
            const filteredDesktop = filteredDoc.querySelector(
                '#products_grid_before .o_vanteras_shop_filters');
            if (!filteredDesktop) {
                console.error('UI escritorio: la respuesta filtrada no trae filtros');
                return;
            }
            const active = filteredDesktop.querySelector(
                '[data-vf-section="brand"] a[aria-current="true"]');
            if (!active) { console.error('UI escritorio: falta estado activo'); return; }
            const filteredCards = filteredDoc.querySelectorAll(
                '#o_wsale_products_grid article.oe_product_cart').length;
            if (!(filteredCards > 0 && filteredCards < baseCards)) {
                console.error('UI escritorio: resultados no se reducen ' +
                              filteredCards + '/' + baseCards);
                return;
            }
            const clear = filteredDesktop.querySelector('a[data-vf-clear="true"]');
            if (!clear) { console.error('UI escritorio: falta limpiar filtros'); return; }
            const clearHref = clear.getAttribute('href');
            if (clearHref.includes('vf_') || !clearHref.includes('search=') ||
                !clearHref.includes('order=') || clearHref.includes('min_price')) {
                console.error('UI escritorio: href de limpieza incorrecto: ' + clearHref);
                return;
            }
            const clearedRes = await fetch(clearHref, {credentials: 'same-origin'});
            const clearedDoc = new DOMParser().parseFromString(
                await clearedRes.text(), 'text/html');
            const clearedCards = clearedDoc.querySelectorAll(
                '#o_wsale_products_grid article.oe_product_cart').length;
            if (clearedCards !== baseCards) {
                console.error('UI escritorio: limpiar no restaura ' +
                              clearedCards + '/' + baseCards);
                return;
            }
            if (clearedDoc.querySelector(
                '.o_vanteras_shop_filters a[aria-current="true"]:not([data-vf-default])')) {
                console.error('UI escritorio: sigue activo tras limpiar'); return;
            }
            const ids = Array.from(
                document.querySelectorAll('[id^="o_vanteras_filter"]')
            ).map((el) => el.id);
            if (new Set(ids).size !== ids.length) {
                console.error('UI escritorio: IDs duplicados'); return;
            }
            const mobile = document.querySelector(
                '#o_wsale_offcanvas .o_vanteras_shop_filters');
            if (!mobile) { console.error('UI escritorio: falta espejo móvil'); return; }
            await sleep(300);
            console.log('test successful');
        })();"""
        self._browser_js("/shop?search=VNT+UI&order=name+asc", code, ready,
                         "1440x900", False)

    def test_browser_mobile_offcanvas_filters_flow(self):
        ready = (
            "Boolean(document.querySelector('#o_wsale_products_grid "
            "article.oe_product_cart') && "
            "document.querySelector('button[data-bs-target=\"#o_wsale_offcanvas\"]'))"
        )
        code = """(async function () {
            const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
            const waitFor = async (fn, timeout = 15000) => {
                const t0 = performance.now();
                while (performance.now() - t0 < timeout) {
                    if (fn()) { return true; }
                    await sleep(100);
                }
                return false;
            };
            const sidebar = document.querySelector('#products_grid_before');
            if (sidebar && sidebar.getBoundingClientRect().width > 0) {
                console.error('UI móvil: barra lateral visible en móvil'); return;
            }
            const filtersBtn = document.querySelector(
                'button[data-bs-target="#o_wsale_offcanvas"]');
            if (!filtersBtn || filtersBtn.getBoundingClientRect().width === 0) {
                console.error('UI móvil: botón Filtros no visible'); return;
            }
            filtersBtn.click();
            const opened = await waitFor(
                () => document.querySelector('#o_wsale_offcanvas.show'));
            if (!opened) { console.error('UI móvil: offcanvas no se abrió'); return; }
            const offcanvas = document.querySelector('#o_wsale_offcanvas');
            const wrapper = offcanvas.querySelector('.o_vanteras_shop_filters');
            if (!wrapper) { console.error('UI móvil: faltan filtros en offcanvas'); return; }
            const rect = wrapper.getBoundingClientRect();
            if (rect.width === 0 || rect.height === 0) {
                console.error('UI móvil: filtros no visibles en offcanvas'); return;
            }
            const keys = Array.from(
                wrapper.querySelectorAll('[data-vf-section]')
            ).map((el) => el.getAttribute('data-vf-section'));
            const expected = ['brand', 'year', 'technology', 'body',
                              'passengers', 'cycle'];
            if (keys.join(',') !== expected.join(',')) {
                console.error('UI móvil: secciones inesperadas ' + keys.join(','));
                return;
            }
            const techLink = wrapper.querySelector(
                '[data-vf-section="technology"] a[data-vf-value="bev"]');
            if (!techLink) { console.error('UI móvil: falta enlace de tecnología'); return; }
            techLink.focus();
            if (document.activeElement !== techLink) {
                console.error('UI móvil: enlace no enfocable'); return;
            }
            const baseCards = document.querySelectorAll(
                '#o_wsale_products_grid article.oe_product_cart').length;
            const href = techLink.getAttribute('href');
            const filteredRes = await fetch(href, {credentials: 'same-origin'});
            const filteredDoc = new DOMParser().parseFromString(
                await filteredRes.text(), 'text/html');
            const filteredMobile = filteredDoc.querySelector(
                '#o_wsale_offcanvas .o_vanteras_shop_filters');
            if (!filteredMobile) {
                console.error('UI móvil: respuesta sin filtros móviles'); return;
            }
            const active = filteredMobile.querySelector(
                '[data-vf-section="technology"] a[aria-current="true"]');
            if (!active) { console.error('UI móvil: falta estado activo'); return; }
            const filteredCards = filteredDoc.querySelectorAll(
                '#o_wsale_products_grid article.oe_product_cart').length;
            if (!(filteredCards > 0 && filteredCards < baseCards)) {
                console.error('UI móvil: resultados no se reducen ' +
                              filteredCards + '/' + baseCards);
                return;
            }
            const nativeClear = filteredDoc.querySelector(
                '#o_wsale_offcanvas .offcanvas-body a[aria-disabled]');
            if (!nativeClear || nativeClear.getAttribute('aria-disabled') === 'true') {
                console.error('UI móvil: limpiar nativo sigue deshabilitado'); return;
            }
            const clear = filteredMobile.querySelector('a[data-vf-clear="true"]');
            if (!clear) { console.error('UI móvil: falta limpiar filtros'); return; }
            const clearHref = clear.getAttribute('href');
            if (clearHref.includes('vf_')) {
                console.error('UI móvil: limpiar conserva vf_*: ' + clearHref); return;
            }
            const clearedRes = await fetch(clearHref, {credentials: 'same-origin'});
            const clearedDoc = new DOMParser().parseFromString(
                await clearedRes.text(), 'text/html');
            const clearedCards = clearedDoc.querySelectorAll(
                '#o_wsale_products_grid article.oe_product_cart').length;
            if (clearedCards !== baseCards) {
                console.error('UI móvil: limpiar no restaura ' +
                              clearedCards + '/' + baseCards);
                return;
            }
            const ids = Array.from(
                document.querySelectorAll('[id^="o_vanteras_filter"]')
            ).map((el) => el.id);
            if (new Set(ids).size !== ids.length) {
                console.error('UI móvil: IDs duplicados'); return;
            }
            await sleep(300);
            console.log('test successful');
        })();"""
        self._browser_js("/shop?search=VNT+UI", code, ready, "390x844", True)

    def test_browser_opt_out_hides_filters_ui(self):
        self.website.vanteras_catalog_filters = False
        self.env.flush_all()
        expected_cards = len(self.baseline_cards)
        ready = (
            "document.querySelectorAll('#o_wsale_products_grid "
            "article.oe_product_cart').length === %d" % expected_cards
        )
        code = """(async function () {
            if (document.querySelector('.o_vanteras_shop_filters')) {
                console.error('Opt-out: aparecen filtros nuevos'); return;
            }
            const cards = document.querySelectorAll(
                '#o_wsale_products_grid article.oe_product_cart').length;
            if (cards !== %d) {
                console.error('Opt-out: vf_* alteró resultados: ' + cards); return;
            }
            const links = Array.from(document.querySelectorAll('a[href*="vf_"]'));
            if (links.length) {
                console.error('Opt-out: hay enlaces con vf_: ' + links[0].href); return;
            }
            const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
            await sleep(500);
            console.log('test successful');
        })();""" % expected_cards
        self._browser_js("/shop?vf_tech=bev", code, ready, "1440x900", False)
