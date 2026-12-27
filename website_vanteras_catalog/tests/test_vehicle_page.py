# Part of website_vanteras_catalog. See LICENSE file for full copyright and licensing details.

from lxml import etree
from lxml import html as lxml_html

from odoo import Command
from odoo.tests import HttpCase, tagged
from odoo.tests.common import new_test_user


@tagged("post_install", "-at_install")
class TestWebsiteVanterasVehiclePage(HttpCase):
    """Pruebas HttpCase de la ficha nativa de vehículo (versiones y specs).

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

        # Aislar la ficha de prueba de productos preexistentes en la base.
        published = cls.env["product.template"].search([("is_published", "=", True)])
        if published:
            published.write({"is_published": False})

        cls.internal_login = "vnt_vehicle_page_internal_test"
        new_test_user(
            cls.env,
            login=cls.internal_login,
            groups="base.group_user",
        )

        company_id = cls.website.company_id.id or cls.env.company.id
        cls.other_website = cls.env["website"].create({
            "name": "Sitio sintético VNT versiones (otro)",
            "company_id": company_id,
            "domain": "vnt-versiones-otro.test",
            "ecommerce_access": "everyone",
            "shop_ppg": 10,
        })

        brand = cls.env["product.vehicle.brand"].create({
            "name": "Marca sintética VNT versiones",
        })
        cls.model_a, cls.model_b, cls.model_c = cls.env["product.vehicle.model"].create([
            {"name": "Modelo Versiones Alfa", "brand_id": brand.id},
            {"name": "Modelo Versiones Beta", "brand_id": brand.id},
            {"name": "Modelo Versiones Gamma", "brand_id": brand.id},
        ])

        cls.v1 = cls._create_template(
            "VNT Ver Alfa Comfort", cls.model_a, 10,
            list_price=12345.67,
            vehicle_year=2026,
            vehicle_version="Comfort",
            vehicle_technology="bev",
            vehicle_body_type="SUV compacto familiar",
            vehicle_body_style="suv",
            vehicle_power_kw=120.0,
            vehicle_power_known=True,
            vehicle_battery_kwh=51.9,
            vehicle_battery_known=True,
            vehicle_range_km=506.0,
            vehicle_range_known=True,
            vehicle_range_cycle="wltp",
            vehicle_range_source="Fuente interna secreta VNT versiones",
        )
        cls.v2 = cls._create_template(
            "VNT Ver Alfa Premium", cls.model_a, 20,
            list_price=23456.78,
            vehicle_year=2025,
            vehicle_version="Premium",
            vehicle_technology="phev",
        )
        cls.not_saleable = cls._create_template(
            "VNT Ver Alfa No Venta", cls.model_a, 30, sale_ok=False,
            vehicle_year=2024, vehicle_version="NoVenta",
        )
        cls.archived = cls._create_template(
            "VNT Ver Alfa Archivada", cls.model_a, 40, active=False,
            vehicle_year=2024, vehicle_version="Archivada",
        )
        cls.unpublished = cls._create_template(
            "VNT Ver Alfa Sin Publicar", cls.model_a, 50, is_published=False,
            vehicle_year=2023, vehicle_version="Oculta",
        )
        cls.other_site = cls._create_template(
            "VNT Ver Alfa Otro Sitio", cls.model_a, 60,
            website_id=cls.other_website.id,
            vehicle_year=2022, vehicle_version="Ajeno",
        )
        cls.main_site = cls._create_template(
            "VNT Ver Alfa Sitio Principal", cls.model_a, 70,
            website_id=cls.website.id,
            vehicle_year=2026, vehicle_version="Local",
        )

        # Modelo con una única versión: sin alternativas.
        cls.single = cls._create_template(
            "VNT Ver Beta Unica", cls.model_b, 10,
            vehicle_year=2026,
            vehicle_version="Unica",
            vehicle_technology="gasoline",
        )

        # Modelo con datos desconocidos y carrocería normalizada.
        cls.unknown = cls._create_template(
            "VNT Ver Gamma Sin Datos", cls.model_c, 10,
            vehicle_technology="bev",
            vehicle_body_style="pickup",
            vehicle_power_kw=150.0,
            vehicle_power_known=False,
            vehicle_battery_kwh=60.0,
            vehicle_battery_known=False,
            vehicle_range_km=450.0,
            vehicle_range_known=True,
            vehicle_range_cycle=False,
        )

        cls.common = cls._create_template(
            "VNT Ver Producto Comun", False, 5,
            vehicle_power_kw=100.0,
            vehicle_power_known=True,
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
            "vanteras_catalog_group_by_model": False,
        })
        self.other_website.write({"vanteras_catalog_group_by_model": False})
        self.authenticate(None, None)

    def _page(self, product_or_path, headers=None):
        path = product_or_path
        if not isinstance(path, str):
            path = product_or_path.website_url
        response = self.url_open(path, headers=headers, allow_redirects=False)
        self.assertEqual(response.status_code, 200, path)
        return response

    def _selector(self, response):
        """Devuelve (nodo nav, enlaces) o (None, []) si no hay selector."""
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
        """Devuelve el nodo de especificaciones y un dict data-spec -> valor."""
        doc = lxml_html.fromstring(response.text)
        nodes = doc.xpath("//*[@id='o_vanteras_vehicle_specs']")
        if not nodes:
            return None, {}
        self.assertEqual(len(nodes), 1)
        section = nodes[0]
        spec_nodes = section.xpath(".//*[@data-spec]")
        specs = {}
        for spec_node in spec_nodes:
            key = spec_node.get("data-spec")
            self.assertNotIn(key, specs, f"Especificación duplicada: {key}")
            values = spec_node.xpath(".//dd")
            self.assertEqual(len(values), 1, f"Valor único esperado para {key}")
            specs[key] = values[0].text_content().strip()
        return section, specs

    def test_selector_requires_active_opt_in(self):
        """Sin opt-in activo no hay selector; al activarlo aparecen las versiones."""
        response = self._page(self.v1)
        nav, links = self._selector(response)
        self.assertIsNone(nav)
        self.assertEqual(links, [])

        self.website.vanteras_catalog_group_by_model = True
        response = self._page(self.v1)
        nav, links = self._selector(response)
        self.assertIsNotNone(nav)
        self.assertTrue(
            (nav.get("aria-label") or "").strip(),
            "El selector debe ser una región navegable con aria-label.",
        )
        self.assertEqual(
            {link["href"] for link in links},
            {self.v1.website_url, self.v2.website_url, self.main_site.website_url},
        )
        for link in links:
            self.assertTrue(link["href"].startswith("/shop/"))
            if link["href"] == self.v1.website_url:
                self.assertEqual(link["aria_current"], "page")
                self.assertIn("2026", link["label"])
                self.assertIn("Comfort", link["label"])
            else:
                self.assertIsNone(link["aria_current"])
        premium = next(l for l in links if l["href"] == self.v2.website_url)
        self.assertIn("2025", premium["label"])
        self.assertIn("Premium", premium["label"])
        local = next(l for l in links if l["href"] == self.main_site.website_url)
        self.assertIn("Local", local["label"])

    def test_selector_is_hidden_for_non_vehicles_and_single_versions(self):
        """No hay selector en productos comunes ni con una única versión."""
        self.website.vanteras_catalog_group_by_model = True

        common_response = self._page(self.common)
        nav, links = self._selector(common_response)
        self.assertIsNone(nav)
        self.assertEqual(links, [])
        specs_section, _specs = self._specs(common_response)
        self.assertIsNone(specs_section)

        single_response = self._page(self.single)
        nav, links = self._selector(single_response)
        self.assertIsNone(nav)
        self.assertEqual(links, [])
        # Las especificaciones sí se muestran aunque no haya alternativas.
        specs_section, specs = self._specs(single_response)
        self.assertIsNotNone(specs_section)
        self.assertEqual(specs.get("technology"), "Gasolina")

    def test_selector_respects_native_visibility_and_website_isolation(self):
        """Excluye no vendibles, archivadas, sin publicar y de otro sitio/modelo."""
        self.website.vanteras_catalog_group_by_model = True

        response = self._page(self.v1)
        _nav, links = self._selector(response)
        hrefs = {link["href"] for link in links}
        expected = {
            self.v1.website_url,
            self.v2.website_url,
            self.main_site.website_url,
        }
        self.assertEqual(hrefs, expected)
        for excluded in (
            self.not_saleable,
            self.archived,
            self.unpublished,
            self.other_site,
            self.single,
            self.unknown,
            self.common,
        ):
            self.assertNotIn(excluded.website_url, hrefs)
            self.assertNotIn(excluded.name, response.text)

        # El sitio secundario usa su propio opt-in y su propio dominio de sitio.
        self.other_website.vanteras_catalog_group_by_model = False
        headers = {"Host": "vnt-versiones-otro.test"}
        off_response = self._page(self.other_site, headers=headers)
        nav, links = self._selector(off_response)
        self.assertIsNone(nav)
        self.assertEqual(links, [])

        self.other_website.vanteras_catalog_group_by_model = True
        on_response = self._page(self.other_site, headers=headers)
        _nav, links = self._selector(on_response)
        other_hrefs = {link["href"] for link in links}
        self.assertEqual(
            other_hrefs,
            {self.other_site.website_url, self.v1.website_url, self.v2.website_url},
        )
        self.assertNotIn(self.main_site.website_url, other_hrefs)
        current = next(
            link for link in links if link["href"] == self.other_site.website_url
        )
        self.assertEqual(current["aria_current"], "page")

        # El sitio principal no cambia por activar el opt-in del otro sitio.
        main_response = self._page(self.v1)
        _nav, main_links = self._selector(main_response)
        main_hrefs = {link["href"] for link in main_links}
        self.assertEqual(
            main_hrefs,
            {self.v1.website_url, self.v2.website_url, self.main_site.website_url},
        )
        self.assertNotIn(self.other_site.website_url, main_hrefs)

    def test_restricted_access_is_unchanged(self):
        """Con acceso logged_in, anónimo redirige y el interno ve la ficha."""
        self.website.write({
            "ecommerce_access": "logged_in",
            "vanteras_catalog_group_by_model": True,
        })
        self.authenticate(None, None)
        response = self.url_open(self.v1.website_url, allow_redirects=False)
        self.assertEqual(response.status_code, 303)
        self.assertURLEqual(
            response.headers["Location"],
            f"/web/login?redirect={self.v1.website_url}",
        )

        self.authenticate(self.internal_login, self.internal_login)
        response = self._page(self.v1)
        nav, links = self._selector(response)
        self.assertIsNotNone(nav)
        self.assertIn(self.v2.website_url, {link["href"] for link in links})

    def test_real_navigation_between_versions(self):
        """Los enlaces del selector navegan de verdad y actualizan aria-current."""
        self.website.vanteras_catalog_group_by_model = True

        first = self._page(self.v1)
        _nav, links = self._selector(first)
        target = next(link for link in links if link["href"] == self.v2.website_url)

        second = self._page(target["href"])
        _nav2, second_links = self._selector(second)
        self.assertEqual(
            {link["href"] for link in second_links},
            {self.v1.website_url, self.v2.website_url, self.main_site.website_url},
        )
        current = [
            link for link in second_links if link["aria_current"] == "page"
        ]
        self.assertEqual(len(current), 1)
        self.assertEqual(current[0]["href"], self.v2.website_url)
        self.assertIn("Premium", current[0]["label"])

        back = next(
            link for link in second_links if link["href"] == self.v1.website_url
        )
        third = self._page(back["href"])
        _nav3, third_links = self._selector(third)
        current = [
            link for link in third_links if link["aria_current"] == "page"
        ]
        self.assertEqual(len(current), 1)
        self.assertEqual(current[0]["href"], self.v1.website_url)

    def test_specs_expose_only_current_known_values_without_source_or_price(self):
        """Especificaciones de la versión actual; sin fuentes ni precios nuevos."""
        self.website.vanteras_catalog_group_by_model = True

        response = self._page(self.v1)
        section, specs = self._specs(response)
        self.assertIsNotNone(section)
        self.assertEqual(
            set(specs),
            {"technology", "body", "power", "battery", "range"},
        )
        self.assertEqual(specs["technology"], "BEV")
        # Se muestra la etiqueta original y no se duplica con el estilo normalizado.
        self.assertEqual(specs["body"], "SUV compacto familiar")
        self.assertIn("120", specs["power"])
        self.assertIn("kW", specs["power"])
        self.assertIn("51.9", specs["battery"])
        self.assertIn("kWh", specs["battery"])
        self.assertIn("506", specs["range"])
        self.assertIn("WLTP", specs["range"])

        self.assertNotIn("Fuente interna secreta VNT versiones", response.text)

        nav, _links = self._selector(response)
        new_markup = etree.tostring(section, encoding="unicode")
        if nav is not None:
            new_markup += etree.tostring(nav, encoding="unicode")
        for forbidden in ("12345", "12,345", "23456", "23,456", "price", "precio"):
            self.assertNotIn(forbidden, new_markup.lower())
        self.assertNotIn("Fuente interna secreta VNT versiones", new_markup)

    def test_specs_omit_unknown_values_and_range_without_declared_cycle(self):
        """No se infieren potencia/batería desconocidas ni autonomía sin ciclo."""
        self.website.vanteras_catalog_group_by_model = True

        response = self._page(self.unknown)
        section, specs = self._specs(response)
        self.assertIsNotNone(section)
        # Tecnología y carrocería normalizada (sin etiqueta original).
        self.assertEqual(specs["technology"], "BEV")
        self.assertEqual(specs["body"], "Pickup")
        self.assertNotIn("power", specs)
        self.assertNotIn("battery", specs)
        self.assertNotIn("range", specs)
