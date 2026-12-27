# Part of website_vanteras_catalog. See LICENSE file for full copyright and licensing details.

from odoo import Command
from odoo.tests import HttpCase, tagged

from odoo.addons.website_sale.tests.common import MockRequest


@tagged("post_install", "-at_install")
class TestWebsiteVanterasJsonldNative(HttpCase):
    """Pruebas transaccionales de la excepción SEO 9.3 B.

    Comparan el JSON-LD nativo de OCB con el devuelto por
    ``product.product._prepare_jsonld_vals`` cuando el opt-in de catálogo
    solo cotización está activo: solo debe desaparecer ``offers`` en las
    variantes de vehículo del sitio habilitado y el resto de claves debe ser
    idéntico al nativo. También cubren opt-out, otros sitios y no vehículos.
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
            "vanteras_catalog_group_by_model": False,
        })

        cls.other_website = cls.env["website"].create({
            "name": "Sitio sintético VNT JSON-LD otro",
            "domain": "vnt-jsonld-otro.test",
            "company_id": cls.company.id,
            "ecommerce_access": "everyone",
            "shop_ppg": 10,
            "vanteras_catalog_group_by_model": False,
        })

        brand = cls.env["product.vehicle.brand"].create({
            "name": "Marca sintética VNT JSON-LD",
        })
        cls.model = cls.env["product.vehicle.model"].create({
            "name": "Modelo sintético VNT JSON-LD",
            "brand_id": brand.id,
        })

        def create_template(name, model, list_price, **overrides):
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

        cls.vehicle = create_template(
            "VNT JSON-LD Vehículo Simple", cls.model, 12345.67
        )
        cls.non_vehicle = create_template(
            "VNT JSON-LD Producto Común", False, 777.77
        )
        cls.other_site_vehicle = create_template(
            "VNT JSON-LD Vehículo Otro Sitio",
            cls.model,
            23456.78,
            website_id=cls.other_website.id,
        )

    def setUp(self):
        super().setUp()
        self.website.write({
            "vanteras_catalog_group_by_model": False,
            "prevent_sale": False,
        })
        self.other_website.write({
            "vanteras_catalog_group_by_model": False,
        })
        self.env.flush_all()

    # === Helpers ===

    def _enable_quote_only(self, website=None):
        (website or self.website).vanteras_catalog_group_by_model = True
        self.env.flush_all()

    def _jsonld(self, variant, website=None, price=12345.67, context=None):
        website = website or self.website
        ctx = {"website_id": website.id} if context is None else dict(context)
        with MockRequest(self.env, website=website):
            return variant.with_context(**ctx)._prepare_jsonld_vals(
                precomputed_price=price
            )

    @staticmethod
    def _without_offers(vals):
        return {key: value for key, value in vals.items() if key != "offers"}

    # === Pruebas ===

    def test_quote_only_variant_equals_native_without_offers(self):
        variant = self.vehicle.product_variant_id
        native_vals = self._jsonld(variant, price=12345.67)
        self.assertIn("offers", native_vals)
        self.assertEqual(native_vals["offers"]["price"], 12345.67)

        self._enable_quote_only()
        quote_vals = self._jsonld(variant, price=12345.67)
        self.assertNotIn("offers", quote_vals)
        self.assertEqual(
            quote_vals,
            self._without_offers(native_vals),
            "El JSON-LD solo puede diferir del nativo por la ausencia de offers.",
        )
        for key in ("@type", "@id", "name", "url", "image"):
            self.assertIn(key, quote_vals)

        # La copia devuelta es independiente entre llamadas.
        quote_vals["name"] = "Mutado"
        fresh = self._jsonld(variant, price=12345.67)
        self.assertNotIn("offers", fresh)
        self.assertNotEqual(fresh["name"], "Mutado")

    def test_opt_out_keeps_native_jsonld_offers(self):
        variant = self.vehicle.product_variant_id
        self.assertFalse(self.website.vanteras_catalog_group_by_model)
        vals = self._jsonld(variant, price=12345.67)
        self.assertIn("offers", vals)
        self.assertEqual(vals["offers"]["price"], 12345.67)
        self.assertEqual(
            set(vals["offers"]),
            {"@type", "price", "priceCurrency"},
        )

    def test_other_website_and_restricted_vehicle_keep_native_offers(self):
        variant = self.vehicle.product_variant_id
        self._enable_quote_only()

        # Otro sitio sin opt-in conserva offers aunque el principal lo active.
        other_vals = self._jsonld(
            variant, website=self.other_website, price=12345.67
        )
        self.assertIn("offers", other_vals)
        self.assertEqual(other_vals["offers"]["price"], 12345.67)

        # Misma resolución por host_id que OCB: el sitio de destino decide.
        host_other = self._jsonld(
            variant,
            website=self.other_website,
            price=12345.67,
            context={"website_id": False, "host_id": self.other_website.id},
        )
        self.assertIn("offers", host_other)
        host_main = self._jsonld(
            variant,
            website=self.website,
            price=12345.67,
            context={"website_id": False, "host_id": self.website.id},
        )
        self.assertNotIn("offers", host_main)

        # Un vehículo restringido a otro sitio no es solo cotización aquí,
        # aunque este sitio tenga el opt-in activo.
        self._enable_quote_only(self.other_website)
        restricted_variant = self.other_site_vehicle.product_variant_id
        restricted = self._jsonld(restricted_variant, price=23456.78)
        self.assertIn("offers", restricted)
        self.assertEqual(restricted["offers"]["price"], 23456.78)

    def test_non_vehicle_keeps_native_jsonld_unchanged(self):
        variant = self.non_vehicle.product_variant_id
        native_vals = self._jsonld(variant, price=777.77)
        self._enable_quote_only()
        quote_vals = self._jsonld(variant, price=777.77)
        self.assertIn("offers", quote_vals)
        self.assertEqual(quote_vals, native_vals)
