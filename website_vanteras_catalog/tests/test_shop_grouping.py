# Part of website_vanteras_catalog. See LICENSE file for full copyright and licensing details.

from lxml import html as lxml_html

from odoo import Command
from odoo.tests import HttpCase, tagged
from odoo.tests.common import new_test_user


@tagged("post_install", "-at_install")
class TestWebsiteVanterasCatalog(HttpCase):
    """Pruebas HttpCase transaccionales de la agrupación por modelo en /shop.

    Todos los datos son sintéticos y viven únicamente en la transacción de
    prueba: no se usan productos, marcas ni modelos reales del cliente.
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.website = cls.env["website"].search([], order="id", limit=1)
        if not cls.website:
            raise AssertionError("Debe existir un sitio web en la base de pruebas.")
        cls.website.write({"ecommerce_access": "everyone", "shop_ppg": 10})

        # Aislar el catálogo de prueba de productos preexistentes en la base.
        # Solo se despublican los ya publicados, dentro de la transacción de la
        # clase; los productos privados del cliente no se tocan ni se publican.
        published = cls.env["product.template"].search([("is_published", "=", True)])
        if published:
            published.write({"is_published": False})

        cls.internal_login = "vnt_catalog_internal_test"
        new_test_user(
            cls.env,
            login=cls.internal_login,
            groups="base.group_user",
        )

        cls.other_website = cls.env["website"].create({
            "name": "Sitio sintético VNT catálogo (otro)",
            "company_id": cls.website.company_id.id or cls.env.company.id,
        })
        brand = cls.env["product.vehicle.brand"].create({
            "name": "Marca sintética VNT catálogo",
        })
        cls.model_a, cls.model_b, cls.model_c = cls.env["product.vehicle.model"].create([
            {"name": "Modelo Alfa sintético", "brand_id": brand.id},
            {"name": "Modelo Beta sintético", "brand_id": brand.id},
            {"name": "Modelo Gamma sintético", "brand_id": brand.id},
        ])

        # Orden nativo por website_sequence: b1, a1, c1, c2, a2, b2.
        cls.a1 = cls._create_template("VNT Cat Alfa Uno", cls.model_a, 20, list_price=1100.0)
        cls.a2 = cls._create_template(
            "VNT Cat AlfaDosUnica", cls.model_a, 50, list_price=1200.0
        )
        cls.b1 = cls._create_template("VNT Cat Beta Uno", cls.model_b, 10, list_price=2100.0)
        cls.b2 = cls._create_template("VNT Cat Beta Dos", cls.model_b, 60, list_price=2200.0)
        cls.c1 = cls._create_template("VNT Cat Gamma Uno", cls.model_c, 30, list_price=3100.0)
        cls.c2 = cls._create_template("VNT Cat Gamma Dos", cls.model_c, 40, list_price=3200.0)

        # Productos que no deben aparecer en el catálogo público del sitio.
        cls.hidden = cls._create_template(
            "VNT Cat Oculta Sin Publicar", False, 5, is_published=False
        )
        cls.other_site = cls._create_template(
            "VNT Cat Producto Otro Sitio",
            False,
            6,
            website_id=cls.other_website.id,
        )
        cls.not_saleable = cls._create_template(
            "VNT Cat Producto No Venta", False, 7, sale_ok=False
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
            "company_id": cls.website.company_id.id or cls.env.company.id,
            "taxes_id": [Command.clear()],
        }
        vals.update(overrides)
        return cls.env["product.template"].create(vals)

    def setUp(self):
        super().setUp()
        self.website.write({
            "ecommerce_access": "everyone",
            "shop_ppg": 10,
            "vanteras_catalog_group_by_model": False,
        })
        self.authenticate(None, None)

    def _shop_response(self, path="/shop"):
        response = self.url_open(path, allow_redirects=False)
        self.assertEqual(response.status_code, 200)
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

    def test_opt_in_is_disabled_by_default_and_per_website(self):
        """Sin opt-in se muestran todas las versiones; el campo es por sitio."""
        self.assertFalse(self.other_website.vanteras_catalog_group_by_model)

        response = self._shop_response("/shop")
        self.assertEqual(
            self._cards(response),
            [
                self.b1.name,
                self.a1.name,
                self.c1.name,
                self.c2.name,
                self.a2.name,
                self.b2.name,
            ],
        )
        self.assertEqual(self._shop_count(response), 6)

        self.website.vanteras_catalog_group_by_model = True
        self.assertTrue(self.website.vanteras_catalog_group_by_model)
        self.assertFalse(self.other_website.vanteras_catalog_group_by_model)

        # El opt-in temporal de la transacción cambia la respuesta anónima de
        # /shop de inmediato y puede revertirse sin dejar estado persistente.
        grouped = self._shop_response("/shop")
        self.assertEqual(
            self._cards(grouped),
            [self.b1.name, self.a1.name, self.c1.name],
        )
        self.assertEqual(self._shop_count(grouped), 3)

        self.website.vanteras_catalog_group_by_model = False
        restored = self._shop_response("/shop")
        self.assertEqual(self._shop_count(restored), 6)

    def test_grouping_shows_one_representative_per_model_in_native_order(self):
        """Con opt-in: una tarjeta por modelo, representante = primera aparición."""
        self.website.vanteras_catalog_group_by_model = True

        response = self._shop_response("/shop")
        self.assertEqual(
            self._cards(response),
            [self.b1.name, self.a1.name, self.c1.name],
        )
        self.assertEqual(self._shop_count(response), 3)

        cards = self._cards(response)
        for discarded in (self.a2, self.b2, self.c2):
            self.assertNotIn(discarded.name, cards)

    def test_pagination_is_applied_after_grouping(self):
        """La paginación se calcula sobre modelos ya agrupados."""
        self.website.write({
            "vanteras_catalog_group_by_model": True,
            "shop_ppg": 2,
        })

        page1 = self._shop_response("/shop")
        self.assertEqual(self._cards(page1), [self.b1.name, self.a1.name])
        self.assertEqual(self._shop_count(page1), 3)
        page1_doc = lxml_html.fromstring(page1.text)
        page1_hrefs = page1_doc.xpath("//div[@id='o_wsale_pager']//a/@href")
        self.assertIn("/shop/page/2", page1_hrefs)

        page2 = self._shop_response("/shop/page/2")
        self.assertEqual(self._cards(page2), [self.c1.name])
        self.assertEqual(self._shop_count(page2), 3)
        page2_doc = lxml_html.fromstring(page2.text)
        page2_hrefs = page2_doc.xpath("//div[@id='o_wsale_pager']//a/@href")
        self.assertNotIn("/shop/page/3", page2_hrefs)

        self.assertFalse(
            set(self._cards(page1)).intersection(self._cards(page2))
        )

    def test_unpublished_non_sale_and_other_website_products_are_excluded(self):
        """Ocultos, no vendibles y de otro sitio no entran en tarjetas ni conteo."""
        excluded_names = [
            self.hidden.name,
            self.other_site.name,
            self.not_saleable.name,
        ]

        self.website.vanteras_catalog_group_by_model = True
        grouped = self._shop_response("/shop")
        self.assertEqual(
            self._cards(grouped),
            [self.b1.name, self.a1.name, self.c1.name],
        )
        self.assertEqual(self._shop_count(grouped), 3)
        for name in excluded_names:
            self.assertNotIn(name, grouped.text)

        self.website.vanteras_catalog_group_by_model = False
        native = self._shop_response("/shop")
        self.assertEqual(self._shop_count(native), 6)
        for name in excluded_names:
            self.assertNotIn(name, native.text)

    def test_non_vehicle_products_keep_their_own_cards_and_count(self):
        """Un producto común no se agrupa con otros ni con vehículos."""
        common_one = self._create_template(
            "VNT Cat Complemento Uno", False, 15, list_price=1500.0
        )
        common_two = self._create_template(
            "VNT Cat Complemento Dos", False, 25, list_price=1600.0
        )
        self.website.vanteras_catalog_group_by_model = True

        response = self._shop_response("/shop")
        self.assertEqual(
            self._cards(response),
            [
                self.b1.name,
                common_one.name,
                self.a1.name,
                common_two.name,
                self.c1.name,
            ],
        )
        self.assertEqual(self._shop_count(response), 5)

    def test_grouping_uses_filtered_results(self):
        """Búsqueda y categoría se aplican antes de agrupar."""
        self.website.vanteras_catalog_group_by_model = True

        search_response = self._shop_response("/shop?search=AlfaDosUnica")
        self.assertEqual(self._cards(search_response), [self.a2.name])
        self.assertEqual(self._shop_count(search_response), 1)

        # Una búsqueda que coincide con dos versiones del mismo modelo deja
        # una sola tarjeta, con la versión que aparece primero en el orden.
        model_search = self._shop_response("/shop?search=Alfa")
        self.assertEqual(self._cards(model_search), [self.a1.name])
        self.assertEqual(self._shop_count(model_search), 1)

        category = self.env["product.public.category"].create({
            "name": "Categoría sintética VNT catálogo",
        })
        self.b1.write({"public_categ_ids": [Command.link(category.id)]})
        self.b2.write({"public_categ_ids": [Command.link(category.id)]})
        slug = self.env["ir.http"]._slug(category)
        category_response = self._shop_response(f"/shop/category/{slug}")
        self.assertEqual(self._cards(category_response), [self.b1.name])
        self.assertEqual(self._shop_count(category_response), 1)

    def test_shop_access_behavior_is_unchanged(self):
        """El módulo no altera el acceso nativo de /shop."""
        self.website.write({
            "vanteras_catalog_group_by_model": True,
            "ecommerce_access": "logged_in",
        })
        self.authenticate(None, None)
        for path in ("/shop", "/shop/page/1"):
            response = self.url_open(path, allow_redirects=False)
            self.assertEqual(response.status_code, 303, path)
            self.assertURLEqual(
                response.headers["Location"], f"/web/login?redirect={path}"
            )

        self.authenticate(self.internal_login, self.internal_login)
        for path in ("/shop", "/shop/page/1"):
            response = self.url_open(path, allow_redirects=False)
            self.assertEqual(response.status_code, 200, path)

    def test_opt_in_is_isolated_between_websites(self):
        """Activar la agrupación en otro sitio no cambia el /shop actual."""
        self.other_website.vanteras_catalog_group_by_model = True
        self.website.vanteras_catalog_group_by_model = False

        response = self._shop_response("/shop")
        self.assertEqual(self._shop_count(response), 6)
        self.assertEqual(
            self._cards(response),
            [
                self.b1.name,
                self.a1.name,
                self.c1.name,
                self.c2.name,
                self.a2.name,
                self.b2.name,
            ],
        )

    def test_other_website_request_uses_its_own_opt_in(self):
        """Petición anónima al segundo sitio: nativo y luego agrupado."""
        self.other_website.write({
            "domain": "vnt-catalogo-otro.test",
            "ecommerce_access": "everyone",
            "shop_ppg": 10,
            "vanteras_catalog_group_by_model": False,
        })
        self.website.vanteras_catalog_group_by_model = False
        headers = {"Host": "vnt-catalogo-otro.test"}

        native = self.url_open("/shop", headers=headers, allow_redirects=False)
        self.assertEqual(native.status_code, 200)
        # Seis plantillas sintéticas (website_id=False) más la plantilla
        # asignada explícitamente al segundo sitio.
        self.assertEqual(self._shop_count(native), 7)
        self.assertIn(self.other_site.name, self._cards(native))

        self.other_website.vanteras_catalog_group_by_model = True
        grouped = self.url_open("/shop", headers=headers, allow_redirects=False)
        self.assertEqual(grouped.status_code, 200)
        self.assertEqual(
            self._cards(grouped),
            [
                self.other_site.name,
                self.b1.name,
                self.a1.name,
                self.c1.name,
            ],
        )
        self.assertEqual(self._shop_count(grouped), 4)

        # El sitio principal sigue sin agrupación y sin el producto ajeno.
        main = self._shop_response("/shop")
        self.assertEqual(self._shop_count(main), 6)
        self.assertNotIn(self.other_site.name, main.text)
