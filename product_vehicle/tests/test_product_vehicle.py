# Part of product_vehicle. See LICENSE file for full copyright and licensing details.

from psycopg2 import IntegrityError

from odoo import Command
from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user
from odoo.tools import mute_logger


@tagged("post_install", "-at_install")
class TestProductVehicle(TransactionCase):
    """Transactional tests with synthetic data for product_vehicle."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Brand = cls.env["product.vehicle.brand"]
        cls.Model = cls.env["product.vehicle.model"]
        cls.Template = cls.env["product.template"]
        cls.brand = cls.Brand.create({"name": "Marca de prueba A"})
        cls.model = cls.Model.create(
            {
                "name": "Modelo de prueba A1",
                "brand_id": cls.brand.id,
            }
        )

    def test_brand_name_is_unique(self):
        with self.assertRaises(IntegrityError), mute_logger("odoo.sql_db"):
            with self.env.cr.savepoint():
                self.Brand.create({"name": "Marca de prueba A"})
                self.env.flush_all()

    def test_model_name_is_unique_per_brand(self):
        other_brand = self.Brand.create({"name": "Marca de prueba B"})
        with self.assertRaises(IntegrityError), mute_logger("odoo.sql_db"):
            with self.env.cr.savepoint():
                self.Model.create(
                    {
                        "name": "Modelo de prueba A1",
                        "brand_id": self.brand.id,
                    }
                )
                self.env.flush_all()
        same_name_other_brand = self.Model.create(
            {
                "name": "Modelo de prueba A1",
                "brand_id": other_brand.id,
            }
        )
        self.assertEqual(same_name_other_brand.brand_id, other_brand)

    def test_product_link_is_optional(self):
        template = self.Template.create({"name": "Producto sin vehículo de prueba"})
        self.assertFalse(template.vehicle_model_id)
        self.assertFalse(template.vehicle_brand_id)
        self.assertFalse(template.vehicle_year)

    def test_product_template_links_model_brand_and_year(self):
        template = self.Template.create(
            {
                "name": "Versión comercial de prueba",
                "vehicle_model_id": self.model.id,
                "vehicle_year": 2026,
            }
        )
        self.assertEqual(template.vehicle_model_id, self.model)
        self.assertEqual(template.vehicle_brand_id, self.brand)
        self.assertEqual(template.vehicle_year, 2026)
        template.write({"vehicle_model_id": False, "vehicle_year": False})
        self.assertFalse(template.vehicle_model_id)
        self.assertFalse(template.vehicle_brand_id)
        self.assertFalse(template.vehicle_year)

    def test_color_variants_use_native_product_variants(self):
        color = self.env["product.attribute"].create(
            {
                "name": "Color de prueba",
                "display_type": "color",
                "value_ids": [
                    Command.create(
                        {"name": "Rojo de prueba", "html_color": "#ff0000"}
                    ),
                    Command.create(
                        {"name": "Blanco de prueba", "html_color": "#ffffff"}
                    ),
                ],
            }
        )
        template = self.Template.create(
            {
                "name": "Vehículo con colores de prueba",
                "vehicle_model_id": self.model.id,
                "vehicle_year": 2026,
                "attribute_line_ids": [
                    Command.create(
                        {
                            "attribute_id": color.id,
                            "value_ids": [Command.set(color.value_ids.ids)],
                        }
                    ),
                ],
            }
        )
        self.assertEqual(len(template.product_variant_ids), 2)
        variant_values = set()
        for variant in template.product_variant_ids:
            self.assertEqual(variant.product_tmpl_id, template)
            values = variant.product_template_attribute_value_ids.mapped(
                "product_attribute_value_id"
            )
            self.assertEqual(values.attribute_id, color)
            variant_values.update(values.mapped("name"))
        self.assertEqual(
            variant_values, {"Rojo de prueba", "Blanco de prueba"}
        )

    def test_internal_read_only_and_product_manager_write(self):
        internal = new_test_user(
            self.env,
            login="pv_internal_test",
            groups="base.group_user",
        )
        manager = new_test_user(
            self.env,
            login="pv_manager_test",
            groups="base.group_user,product.group_product_manager",
        )
        self.assertEqual(self.brand.with_user(internal).name, "Marca de prueba A")
        self.assertEqual(
            self.model.with_user(internal).brand_id, self.brand
        )
        with self.assertRaises(AccessError):
            self.Brand.with_user(internal).create(
                {"name": "Marca no permitida de prueba"}
            )
        with self.assertRaises(AccessError):
            self.brand.with_user(internal).write(
                {"name": "Marca cambiada de prueba"}
            )
        with self.assertRaises(AccessError):
            self.model.with_user(internal).write(
                {"name": "Modelo cambiado de prueba"}
            )
        with self.assertRaises(AccessError):
            self.model.with_user(internal).unlink()
        managed_brand = self.Brand.with_user(manager).create(
            {"name": "Marca gestionada de prueba"}
        )
        managed_brand.with_user(manager).write(
            {"name": "Marca gestionada actualizada"}
        )
        managed_model = self.Model.with_user(manager).create(
            {
                "name": "Modelo gestionado de prueba",
                "brand_id": managed_brand.id,
            }
        )
        self.assertEqual(managed_model.brand_id, managed_brand)
        managed_model.with_user(manager).unlink()

    def test_vehicle_version_is_optional_and_does_not_replace_name(self):
        template = self.Template.create(
            {
                "name": "Nombre comercial de prueba",
                "vehicle_model_id": self.model.id,
                "vehicle_version": "Versión comercial de prueba",
            }
        )
        self.assertEqual(template.name, "Nombre comercial de prueba")
        self.assertEqual(template.vehicle_version, "Versión comercial de prueba")
        template.write({"vehicle_version": False})
        self.assertFalse(template.vehicle_version)
        self.assertEqual(template.name, "Nombre comercial de prueba")

    def test_vehicle_model_display_name_includes_brand_for_selector(self):
        other_brand = self.Brand.create({"name": "Marca de prueba B"})
        homonym_model = self.Model.create(
            {"name": self.model.name, "brand_id": other_brand.id}
        )
        self.assertEqual(
            self.model.display_name, f"{self.brand.name} {self.model.name}"
        )
        self.assertEqual(
            homonym_model.display_name,
            f"{other_brand.name} {homonym_model.name}",
        )
        self.assertNotEqual(
            self.model.display_name, homonym_model.display_name
        )
        labels = dict(self.Model.name_search(self.model.name))
        self.assertIn(self.model.id, labels)
        self.assertIn(homonym_model.id, labels)
        self.assertIn(self.brand.name, labels[self.model.id])
        self.assertIn(other_brand.name, labels[homonym_model.id])

    def test_vehicle_model_name_search_matches_brand_and_name(self):
        other_brand = self.Brand.create({"name": "Marca buscable B"})
        homonym_model = self.Model.create(
            {"name": self.model.name, "brand_id": other_brand.id}
        )
        by_brand = dict(self.Model.name_search(other_brand.name))
        self.assertIn(homonym_model.id, by_brand)
        self.assertNotIn(self.model.id, by_brand)
        self.assertEqual(
            by_brand[homonym_model.id],
            f"{other_brand.name} {homonym_model.name}",
        )
        by_name = dict(self.Model.name_search(self.model.name))
        self.assertIn(self.model.id, by_name)
        self.assertIn(homonym_model.id, by_name)
        self.assertEqual(
            by_name[self.model.id], f"{self.brand.name} {self.model.name}"
        )

    def test_product_template_keeps_native_display_name_with_and_without_code(self):
        without_code = self.Template.create(
            {
                "name": "Versión comercial nativa sin código",
                "vehicle_model_id": self.model.id,
                "vehicle_version": "Premium",
            }
        )
        with_code = self.Template.create(
            {
                "name": "Versión comercial nativa con código",
                "default_code": "PV-NAT-001",
                "vehicle_model_id": self.model.id,
                "vehicle_version": "Premium",
            }
        )
        self.assertEqual(
            without_code.display_name, "Versión comercial nativa sin código"
        )
        self.assertEqual(
            with_code.display_name,
            "[PV-NAT-001] Versión comercial nativa con código",
        )
        self.assertEqual(with_code.name, "Versión comercial nativa con código")
        self.assertEqual(with_code.default_code, "PV-NAT-001")

    def test_non_vehicle_product_keeps_default_display_name_and_empty_specs(self):
        template = self.Template.create({"name": "Producto no vehículo de prueba"})
        self.assertEqual(template.display_name, "Producto no vehículo de prueba")
        self.assertFalse(template.vehicle_version)
        self.assertFalse(template.vehicle_technology)
        self.assertFalse(template.vehicle_body_type)
        self.assertFalse(template.vehicle_battery_known)
        self.assertFalse(template.vehicle_power_known)
        self.assertFalse(template.vehicle_range_known)
        self.assertFalse(template.vehicle_battery_kwh)
        self.assertFalse(template.vehicle_power_kw)
        self.assertFalse(template.vehicle_range_km)
        self.assertFalse(template.vehicle_range_cycle)
        self.assertFalse(template.vehicle_range_source)
        self.assertFalse(template.vehicle_body_style)

    def test_vehicle_structured_specifications_and_range_metadata(self):
        template = self.Template.create(
            {
                "name": "Vehículo con especificaciones de prueba",
                "vehicle_model_id": self.model.id,
                "vehicle_technology": "bev",
                "vehicle_body_type": "SUV compacto",
                "vehicle_body_style": "suv",
                "vehicle_battery_kwh": 51.9,
                "vehicle_battery_known": True,
                "vehicle_power_kw": 120.0,
                "vehicle_power_known": True,
                "vehicle_range_km": 506.0,
                "vehicle_range_known": True,
                "vehicle_range_cycle": "wltp",
                "vehicle_range_source": "Ficha técnica interna de prueba",
            }
        )
        self.assertEqual(template.vehicle_technology, "bev")
        self.assertEqual(template.vehicle_body_type, "SUV compacto")
        self.assertEqual(template.vehicle_body_style, "suv")
        self.assertAlmostEqual(template.vehicle_battery_kwh, 51.9)
        self.assertAlmostEqual(template.vehicle_power_kw, 120.0)
        self.assertAlmostEqual(template.vehicle_range_km, 506.0)
        self.assertEqual(template.vehicle_range_cycle, "wltp")
        self.assertEqual(
            template.vehicle_range_source, "Ficha técnica interna de prueba"
        )

    def test_vehicle_body_style_is_separate_from_original_body_label(self):
        template = self.Template.create(
            {
                "name": "Vehículo con carrocería normalizada de prueba",
                "vehicle_model_id": self.model.id,
                "vehicle_body_type": "SUV familiar",
                "vehicle_body_style": "suv",
            }
        )
        self.assertEqual(template.vehicle_body_type, "SUV familiar")
        self.assertEqual(template.vehicle_body_style, "suv")
        template.write({"vehicle_body_style": "other"})
        self.assertEqual(template.vehicle_body_type, "SUV familiar")
        self.assertEqual(template.vehicle_body_style, "other")
        selection = self.Template._fields["vehicle_body_style"].selection
        self.assertIn("other", dict(selection))

    def test_known_indicators_distinguish_zero_from_absent(self):
        zero = self.Template.create(
            {
                "name": "Vehículo con ceros de prueba",
                "vehicle_model_id": self.model.id,
                "vehicle_battery_kwh": 0.0,
                "vehicle_battery_known": True,
                "vehicle_power_kw": 0.0,
                "vehicle_power_known": True,
                "vehicle_range_km": 0.0,
                "vehicle_range_known": True,
            }
        )
        absent = self.Template.create(
            {
                "name": "Vehículo sin datos de prueba",
                "vehicle_model_id": self.model.id,
            }
        )
        self.assertTrue(zero.vehicle_battery_known)
        self.assertTrue(zero.vehicle_power_known)
        self.assertTrue(zero.vehicle_range_known)
        self.assertFalse(absent.vehicle_battery_known)
        self.assertFalse(absent.vehicle_power_known)
        self.assertFalse(absent.vehicle_range_known)
        self.assertFalse(absent.vehicle_range_cycle)
        self.assertFalse(absent.vehicle_range_source)

    def test_vehicle_view_contains_specification_fields(self):
        view = self.env.ref("product_vehicle.product_template_form_view_vehicle")
        arch = str(view.arch_db)
        for field_name in (
            "vehicle_brand_name",
            "vehicle_version",
            "vehicle_technology",
            "vehicle_body_type",
            "vehicle_body_style",
            "vehicle_battery_kwh",
            "vehicle_battery_known",
            "vehicle_power_kw",
            "vehicle_power_known",
            "vehicle_range_km",
            "vehicle_range_known",
            "vehicle_range_cycle",
            "vehicle_range_source",
            "vehicle_passengers",
            "vehicle_passengers_known",
        ):
            self.assertIn(field_name, arch)

    def test_vehicle_brand_name_is_stored_related_and_follows_brand_rename(self):
        template = self.Template.create(
            {
                "name": "Vehículo con marca renombrable de prueba",
                "vehicle_model_id": self.model.id,
            }
        )
        self.assertEqual(template.vehicle_brand_name, self.brand.name)
        self.brand.write({"name": "Marca de prueba A renombrada"})
        template.invalidate_recordset(["vehicle_brand_name"])
        self.assertEqual(
            template.vehicle_brand_name, "Marca de prueba A renombrada"
        )
        template.write({"vehicle_model_id": False})
        self.assertFalse(template.vehicle_brand_name)

    def test_product_without_vehicle_has_no_brand_name_nor_passengers(self):
        template = self.Template.create(
            {"name": "Producto común sin vehículo de prueba"}
        )
        self.assertFalse(template.vehicle_brand_name)
        self.assertFalse(template.vehicle_passengers_known)
        self.assertFalse(template.vehicle_passengers)

    def test_vehicle_brand_name_is_readable_without_opening_brand_acl(self):
        template = self.Template.create(
            {
                "name": "Vehículo publicado con marca de prueba",
                "vehicle_model_id": self.model.id,
                "sale_ok": True,
                "is_published": True,
            }
        )
        portal = new_test_user(
            self.env,
            login="pv_portal_brand_name_test",
            groups="base.group_portal",
        )
        public = self.env.ref("base.public_user")
        self.assertEqual(
            template.with_user(portal).vehicle_brand_name, self.brand.name
        )
        self.assertEqual(
            template.with_user(public).vehicle_brand_name, self.brand.name
        )
        with self.assertRaises(AccessError):
            self.brand.with_user(portal).read(["name"])
        with self.assertRaises(AccessError):
            self.brand.with_user(public).read(["name"])
        field = self.Template._fields["vehicle_brand_name"]
        self.assertTrue(
            self.Template.with_user(portal).has_field_access(field, "read")
        )
        self.assertTrue(
            self.Template.with_user(public).has_field_access(field, "read")
        )

    def test_vehicle_passengers_are_optional_and_never_inferred(self):
        template = self.Template.create(
            {
                "name": "Vehículo sin pasajeros declarados de prueba",
                "vehicle_model_id": self.model.id,
                "vehicle_technology": "bev",
                "vehicle_body_type": "SUV familiar",
                "vehicle_body_style": "suv",
            }
        )
        self.assertFalse(template.vehicle_passengers_known)
        self.assertEqual(template.vehicle_passengers, 0)
        with_passengers = self.Template.create(
            {
                "name": "Vehículo con pasajeros declarados de prueba",
                "vehicle_model_id": self.model.id,
                "vehicle_passengers": 5,
                "vehicle_passengers_known": True,
            }
        )
        self.assertTrue(with_passengers.vehicle_passengers_known)
        self.assertEqual(with_passengers.vehicle_passengers, 5)

    def test_known_vehicle_passengers_must_be_positive(self):
        for invalid in (0, -1):
            with self.assertRaises(IntegrityError), mute_logger("odoo.sql_db"):
                with self.env.cr.savepoint():
                    self.Template.create(
                        {
                            "name": f"Pasajeros inválidos {invalid} de prueba",
                            "vehicle_model_id": self.model.id,
                            "vehicle_passengers": invalid,
                            "vehicle_passengers_known": True,
                        }
                    )
                    self.env.flush_all()

    def test_management_views_exist(self):
        brand_action = self.env.ref("product_vehicle.product_vehicle_brand_action")
        model_action = self.env.ref("product_vehicle.product_vehicle_model_action")
        self.assertEqual(brand_action.res_model, "product.vehicle.brand")
        self.assertEqual(model_action.res_model, "product.vehicle.model")
        self.assertTrue(self.env.ref("product_vehicle.product_vehicle_menu_root"))

    def test_vehicle_range_source_field_requires_internal_user_without_sudo(self):
        internal = new_test_user(
            self.env,
            login="pv_internal_range_test",
            groups="base.group_user",
        )
        portal = new_test_user(
            self.env,
            login="pv_portal_range_test",
            groups="base.group_portal",
        )
        template = self.Template.create(
            {
                "name": "Vehículo con fuente interna de prueba",
                "vehicle_model_id": self.model.id,
                "vehicle_range_source": "Ficha técnica interna reservada",
            }
        )
        field = self.Template._fields["vehicle_range_source"]
        self.assertTrue(
            self.Template.with_user(internal).has_field_access(field, "read")
        )
        self.assertEqual(
            template.with_user(internal).vehicle_range_source,
            "Ficha técnica interna reservada",
        )
        self.assertFalse(
            self.Template.with_user(portal).has_field_access(field, "read")
        )
        with self.assertRaises(AccessError):
            self.Template.with_user(portal).check_field_access(field, "read")
