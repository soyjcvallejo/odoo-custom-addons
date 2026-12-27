# Part of website_vanteras_catalog. See LICENSE file for full copyright and licensing details.

from lxml import html as lxml_html

from odoo import Command
from odoo.tests import HttpCase, tagged


@tagged("post_install", "-at_install")
class TestWebsiteVanterasShopPriceInference(HttpCase):
    """Pruebas transaccionales de neutralización de precios en /shop.

    Con ``vanteras_catalog_group_by_model`` activo, el sitio no debe permitir
    inferir los precios internos mediante ``min_price``/``max_price``, rangos
    visibles ni orden por ``list_price``. El sitio sin opt-in conserva el
    comportamiento nativo. Todos los datos son sintéticos y transaccionales.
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
        })

        published = cls.env["product.template"].search([("is_published", "=", True)])
        if published:
            published.write({"is_published": False})

        brand = cls.env["product.vehicle.brand"].create({
            "name": "Marca sintética VNT inferencia",
        })
        cls.models = cls.env["product.vehicle.model"].create([
            {"name": "Modelo inferencia Alfa", "brand_id": brand.id},
            {"name": "Modelo inferencia Beta", "brand_id": brand.id},
            {"name": "Modelo inferencia Gamma", "brand_id": brand.id},
            {"name": "Modelo inferencia Delta", "brand_id": brand.id},
        ])

        def create_template(name, model, sequence, price):
            return cls.env["product.template"].create({
                "name": name,
                "vehicle_model_id": model.id,
                "website_sequence": sequence,
                "list_price": price,
                "sale_ok": True,
                "is_published": True,
                "company_id": cls.company.id,
                "taxes_id": [Command.clear()],
            })

        cls.p1 = create_template("VNT Rango Uno", cls.models[0], 30, 4000.0)
        cls.p2 = create_template("VNT Rango Dos", cls.models[1], 10, 1000.0)
        cls.p3 = create_template("VNT Rango Tres", cls.models[2], 40, 3000.0)
        cls.p4 = create_template("VNT Rango Cuatro", cls.models[3], 20, 2000.0)

        cls.default_order = [
            cls.p2.name,
            cls.p4.name,
            cls.p1.name,
            cls.p3.name,
        ]
        cls.price_asc_order = [
            cls.p2.name,
            cls.p4.name,
            cls.p3.name,
            cls.p1.name,
        ]
        cls.name_order = [
            cls.p4.name,
            cls.p2.name,
            cls.p3.name,
            cls.p1.name,
        ]

    def setUp(self):
        super().setUp()
        self.website.write({
            "ecommerce_access": "everyone",
            "shop_ppg": 10,
            "prevent_sale": False,
            "shop_default_sort": "website_sequence asc",
            "vanteras_catalog_group_by_model": False,
        })
        self.env.ref("website_sale.filter_products_price").active = False
        self.env.flush_all()
        self.authenticate(None, None)

    def _activate_grouping(self):
        self.website.vanteras_catalog_group_by_model = True
        self.env.flush_all()

    def _set_price_filter_view(self, active):
        self.env.ref("website_sale.filter_products_price").active = active
        self.env.flush_all()

    def _shop(self, path):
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

    def _assert_price_sort_labels_absent(self, response):
        for label in (
            "Precio - Bajo a alto",
            "Precio - Alto a bajo",
            "Price - Low to High",
            "Price - High to Low",
        ):
            self.assertNotIn(label, response.text)

    def test_grouping_neutralizes_price_filters_and_hides_controls(self):
        """min_price/max_price explícitos no filtran ni se expone el rango."""
        self._activate_grouping()
        self._set_price_filter_view(True)

        response = self._shop("/shop?min_price=1500&max_price=2500")
        self.assertEqual(self._cards(response), self.default_order)
        self.assertEqual(self._shop_count(response), 4)
        self.assertNotIn("o_wsale_price_range_option", response.text)
        self.assertNotIn("Price Range", response.text)
        self.assertNotIn("Rango de precio", response.text)
        self.assertNotIn('type="range"', response.text)
        self.assertNotIn("min_price", response.text)
        self.assertNotIn("max_price", response.text)
        self.assertNotIn("list_price", response.text)

        self.assertEqual(
            self._cards(self._shop("/shop?min_price=3500")),
            self.default_order,
        )
        self.assertEqual(
            self._cards(self._shop("/shop?max_price=1500")),
            self.default_order,
        )
        # Los demás filtros siguen aplicándose.
        self.assertEqual(
            self._cards(self._shop("/shop?search=Dos&min_price=1500&max_price=2500")),
            [self.p2.name],
        )

    def test_grouping_ignores_price_ordering_and_preserves_non_monetary_order(self):
        """El orden por list_price no altera el listado; nombre sí se conserva."""
        self._activate_grouping()
        self._set_price_filter_view(True)

        self.assertEqual(
            self._cards(self._shop("/shop")),
            self.default_order,
        )
        for order in ("list_price+asc", "list_price+desc"):
            response = self._shop(f"/shop?order={order}")
            self.assertEqual(self._cards(response), self.default_order, order)
            self._assert_price_sort_labels_absent(response)

        named = self._shop("/shop?order=name+asc")
        self.assertEqual(self._cards(named), self.name_order)
        self.assertTrue(
            "Nombre (A-Z)" in named.text or "Name (A-Z)" in named.text,
            "La ordenación no monetaria debe conservarse.",
        )

    def test_grouping_ignores_monetary_default_sort(self):
        """Si el sitio ordena por defecto por precio, el catálogo no lo revela."""
        self._activate_grouping()
        self.website.shop_default_sort = "list_price desc"
        self.env.flush_all()

        response = self._shop("/shop")
        self.assertEqual(self._cards(response), self.default_order)
        self._assert_price_sort_labels_absent(response)

    def test_grouping_pagination_ignores_price_params_and_keeps_links_clean(self):
        """La paginación conserva el catálogo completo y no arrastra precios."""
        self._activate_grouping()
        self.website.shop_ppg = 2
        self.env.flush_all()

        path = "min_price=1500&max_price=2500&order=list_price+desc"
        page1 = self._shop(f"/shop?{path}")
        self.assertEqual(self._cards(page1), [self.p2.name, self.p4.name])
        self.assertEqual(self._shop_count(page1), 4)
        doc = lxml_html.fromstring(page1.text)
        hrefs = doc.xpath("//div[@id='o_wsale_pager']//a/@href")
        self.assertTrue(hrefs, "La primera página debe enlazar a la siguiente.")
        for href in hrefs:
            self.assertNotIn("min_price", href)
            self.assertNotIn("max_price", href)
            self.assertNotIn("list_price", href)

        page2 = self._shop(f"/shop/page/2?{path}")
        self.assertEqual(self._cards(page2), [self.p1.name, self.p3.name])
        self.assertEqual(self._shop_count(page2), 4)
        self.assertFalse(
            set(self._cards(page1)).intersection(self._cards(page2))
        )

    def test_site_with_grouping_off_keeps_native_price_filter_and_order(self):
        """El sitio sin opt-in mantiene rango, filtro y orden nativos por precio."""
        self.assertFalse(self.website.vanteras_catalog_group_by_model)
        self._set_price_filter_view(True)

        filtered = self._shop("/shop?min_price=1500&max_price=2500")
        self.assertEqual(self._cards(filtered), [self.p4.name])
        self.assertIn("o_wsale_price_range_option", filtered.text)
        self.assertTrue(
            "Price Range" in filtered.text or "Rango de precio" in filtered.text,
            "El sitio sin opt-in debe conservar el rango de precio nativo.",
        )

        ascending = self._shop("/shop?order=list_price+asc")
        self.assertEqual(self._cards(ascending), self.price_asc_order)
