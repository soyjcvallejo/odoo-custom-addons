# Part of website_vanteras_catalog. See LICENSE file for full copyright and licensing details.

from lxml import etree

from odoo import Command
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import TransactionCase, tagged

TECH_KEYS = ("bev", "hev", "phev", "erev", "mhev", "gasoline", "diesel", "hydrogen")
TECH_FIELDS = tuple((key, f"vanteras_catalog_tech_{key}") for key in TECH_KEYS)
SETTINGS_FIELDS = (
    "vanteras_catalog_group_by_model",
    "vanteras_catalog_filters",
    "vanteras_catalog_need_root_id",
) + tuple(field_name for _key, field_name in TECH_FIELDS)


@tagged("post_install", "-at_install")
class TestWebsiteVanterasCatalogSettings(TransactionCase):
    """Pruebas transaccionales de los ajustes nativos de Website.

    Todos los datos son sintéticos y viven en la transacción de prueba. Los
    campos de ajustes son relacionados al ``website_id`` seleccionado; no se
    tocan valores globales, no se crean datos de ejemplo ni se activa nada por
    defecto.
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.website_a = cls.env["website"].create({
            "name": "VNT Ajustes Sitio A",
            "company_id": cls.company.id,
        })
        cls.website_b = cls.env["website"].create({
            "name": "VNT Ajustes Sitio B",
            "company_id": cls.company.id,
        })
        Category = cls.env["product.public.category"]
        cls.root_shared = Category.create({
            "name": "VNT Ajustes Raíz Compartida",
            "not_in_shop": False,
        })
        cls.root_a = Category.create({
            "name": "VNT Ajustes Raíz Sitio A",
            "not_in_shop": False,
            "website_id": cls.website_a.id,
        })
        cls.root_b = Category.create({
            "name": "VNT Ajustes Raíz Sitio B",
            "not_in_shop": False,
            "website_id": cls.website_b.id,
        })
        cls.root_hidden = Category.create({
            "name": "VNT Ajustes Raíz Oculta",
            "not_in_shop": True,
            "website_id": cls.website_a.id,
        })
        cls.child = Category.create({
            "name": "VNT Ajustes Hija de Necesidad",
            "parent_id": cls.root_shared.id,
            "not_in_shop": False,
        })

    def _tech_vals(self, keys):
        return {field_name: key in keys for key, field_name in TECH_FIELDS}

    def _save_settings(self, website, tech_keys=None, **values):
        vals = {"website_id": website.id}
        if tech_keys is not None:
            vals.update(self._tech_vals(tech_keys))
        vals.update(values)
        self.env["res.config.settings"].create(vals).execute()

    def test_01_combined_view_exposes_block_fields_and_site_domain(self):
        views = self.env["res.config.settings"].get_views([(False, "form")])
        arch = views["views"]["form"]["arch"]
        doc = etree.fromstring(arch.encode())
        block = doc.xpath("//*[@id='vanteras_catalog_settings_block']")
        self.assertEqual(len(block), 1)
        self.assertEqual(block[0].get("invisible"), "not website_id")
        for field_name in SETTINGS_FIELDS:
            self.assertTrue(
                block[0].xpath(f".//field[@name='{field_name}']"),
                field_name,
            )
        # El Char del contrato no se expone: la vista usa las ocho casillas.
        self.assertFalse(
            block[0].xpath(".//field[@name='vanteras_catalog_visible_technologies']")
        )
        self.assertIn('name="website_id"', arch)
        # El bloque hereda la vista nativa de comercio electrónico y no la
        # sustituye: los ajustes de tienda existentes siguen presentes.
        self.assertIn('name="ecommerce_access"', arch)
        root_field = block[0].xpath(
            ".//field[@name='vanteras_catalog_need_root_id']"
        )
        self.assertEqual(len(root_field), 1)
        domain = root_field[0].get("domain")
        self.assertIn("parent_id", domain)
        self.assertIn("not_in_shop", domain)
        self.assertIn("website_id", domain)
        self.assertIn("False", domain)
        self.assertIn("no_create", root_field[0].get("options"))
        # La vista combinada sigue bajo la aplicación Website.
        self.assertTrue(
            doc.xpath("//app[@name='website']//*[@id='vanteras_catalog_settings_block']")
        )

    def test_02_defaults_and_site_isolation(self):
        for website in (self.website_a, self.website_b):
            self.assertFalse(website.vanteras_catalog_group_by_model)
            self.assertFalse(website.vanteras_catalog_filters)
            self.assertFalse(website.vanteras_catalog_need_root_id)
            self.assertEqual(
                website.vanteras_catalog_visible_technologies,
                "bev,hev,phev,erev",
            )

        self._save_settings(
            self.website_a,
            {"bev", "phev"},
            vanteras_catalog_group_by_model=True,
            vanteras_catalog_filters=True,
            vanteras_catalog_need_root_id=self.root_a.id,
        )
        self.assertTrue(self.website_a.vanteras_catalog_group_by_model)
        self.assertTrue(self.website_a.vanteras_catalog_filters)
        self.assertEqual(self.website_a.vanteras_catalog_need_root_id, self.root_a)
        self.assertEqual(
            self.website_a.vanteras_catalog_visible_technologies,
            "bev,phev",
        )

        self.assertFalse(self.website_b.vanteras_catalog_group_by_model)
        self.assertFalse(self.website_b.vanteras_catalog_filters)
        self.assertFalse(self.website_b.vanteras_catalog_need_root_id)
        self.assertEqual(
            self.website_b.vanteras_catalog_visible_technologies,
            "bev,hev,phev,erev",
        )

    def test_03_switching_website_loads_that_site_values(self):
        self._save_settings(
            self.website_a,
            {"bev", "phev"},
            vanteras_catalog_filters=True,
            vanteras_catalog_need_root_id=self.root_a.id,
        )
        self._save_settings(
            self.website_b,
            {"phev", "mhev"},
            vanteras_catalog_filters=False,
            vanteras_catalog_need_root_id=self.root_b.id,
        )

        config_a = self.env["res.config.settings"].create({
            "website_id": self.website_a.id,
        })
        self.assertTrue(config_a.vanteras_catalog_filters)
        self.assertTrue(config_a.vanteras_catalog_tech_bev)
        self.assertFalse(config_a.vanteras_catalog_tech_hev)
        self.assertTrue(config_a.vanteras_catalog_tech_phev)
        self.assertFalse(config_a.vanteras_catalog_tech_erev)
        self.assertFalse(config_a.vanteras_catalog_tech_mhev)
        self.assertEqual(config_a.vanteras_catalog_need_root_id, self.root_a)

        config_b = self.env["res.config.settings"].create({
            "website_id": self.website_b.id,
        })
        self.assertFalse(config_b.vanteras_catalog_filters)
        self.assertFalse(config_b.vanteras_catalog_tech_bev)
        self.assertFalse(config_b.vanteras_catalog_tech_hev)
        self.assertTrue(config_b.vanteras_catalog_tech_phev)
        self.assertFalse(config_b.vanteras_catalog_tech_erev)
        self.assertTrue(config_b.vanteras_catalog_tech_mhev)
        self.assertEqual(config_b.vanteras_catalog_need_root_id, self.root_b)

    def test_04_technology_checkboxes_round_trip_existing_csv_contract(self):
        self.website_a.vanteras_catalog_visible_technologies = (
            "PHEV, bogus, BEV, beV"
        )
        config = self.env["res.config.settings"].create({
            "website_id": self.website_a.id,
        })
        self.assertTrue(config.vanteras_catalog_tech_bev)
        self.assertFalse(config.vanteras_catalog_tech_hev)
        self.assertTrue(config.vanteras_catalog_tech_phev)
        self.assertFalse(config.vanteras_catalog_tech_erev)
        self.assertFalse(config.vanteras_catalog_tech_mhev)
        self.assertFalse(config.vanteras_catalog_tech_gasoline)
        self.assertFalse(config.vanteras_catalog_tech_diesel)
        self.assertFalse(config.vanteras_catalog_tech_hydrogen)

        config.write({"vanteras_catalog_tech_mhev": True})
        self.assertEqual(
            self.website_a.vanteras_catalog_visible_technologies,
            "bev,phev,mhev",
        )
        self.assertEqual(
            self.website_a._vanteras_catalog_allowed_technologies(),
            ["bev", "phev", "mhev"],
        )

    def test_05_new_wizard_partial_and_multi_checkbox_writes_preserve_selection(self):
        # Un único campo escrito en un registro nuevo, sin leer ni precargar
        # las demás casillas: la protección de campos calculados no puede
        # convertir las otras casillas en False ni perder el resto.
        self.env["res.config.settings"].create({
            "website_id": self.website_a.id,
            "vanteras_catalog_tech_mhev": True,
        }).execute()
        self.assertEqual(
            self.website_a.vanteras_catalog_visible_technologies,
            "bev,hev,phev,erev,mhev",
        )

        # Varias casillas a la vez en un registro nuevo: quitar una y añadir
        # dos conserva las no mencionadas.
        self.env["res.config.settings"].create({
            "website_id": self.website_b.id,
            "vanteras_catalog_tech_bev": False,
            "vanteras_catalog_tech_mhev": True,
            "vanteras_catalog_tech_gasoline": True,
        }).execute()
        self.assertEqual(
            self.website_b.vanteras_catalog_visible_technologies,
            "hev,phev,erev,mhev,gasoline",
        )

        # También sobre un registro ya abierto con varias casillas juntas.
        self._save_settings(self.website_b, {"bev", "phev"})
        config = self.env["res.config.settings"].create({
            "website_id": self.website_b.id,
        })
        config.write({
            "vanteras_catalog_tech_bev": False,
            "vanteras_catalog_tech_erev": True,
        })
        self.assertEqual(
            self.website_b.vanteras_catalog_visible_technologies,
            "phev,erev",
        )

    def test_06_empty_technology_selection_is_rejected(self):
        self.website_a.vanteras_catalog_visible_technologies = "bev,phev"
        empty_vals = self._tech_vals(set())
        with self.assertRaises(ValidationError):
            self.env["res.config.settings"].create({
                "website_id": self.website_a.id,
                **empty_vals,
            })
        config = self.env["res.config.settings"].create({
            "website_id": self.website_a.id,
        })
        with self.assertRaises(ValidationError):
            config.write(empty_vals)
        self.assertEqual(
            self.website_a.vanteras_catalog_visible_technologies,
            "bev,phev",
        )

    def test_07_root_domain_and_validation_restrict_to_selected_site(self):
        domain = [
            ("parent_id", "=", False),
            ("not_in_shop", "=", False),
            ("website_id", "in", [self.website_a.id, False]),
        ]
        allowed = self.env["product.public.category"].search(domain)
        self.assertIn(self.root_a, allowed)
        self.assertIn(self.root_shared, allowed)
        self.assertNotIn(self.root_b, allowed)
        self.assertNotIn(self.root_hidden, allowed)
        self.assertNotIn(self.child, allowed)

        with self.assertRaises(ValidationError):
            self._save_settings(
                self.website_a,
                vanteras_catalog_need_root_id=self.root_b.id,
            )
        self.assertFalse(self.website_a.vanteras_catalog_need_root_id)

        self._save_settings(
            self.website_a,
            vanteras_catalog_need_root_id=self.root_shared.id,
        )
        self.assertEqual(self.website_a.vanteras_catalog_need_root_id, self.root_shared)
        self._save_settings(
            self.website_a,
            vanteras_catalog_need_root_id=self.root_a.id,
        )
        self.assertEqual(self.website_a.vanteras_catalog_need_root_id, self.root_a)

        with self.assertRaises(ValidationError):
            self._save_settings(
                self.website_a,
                vanteras_catalog_need_root_id=self.root_b.id,
            )
        with self.assertRaises(ValidationError):
            self.website_a.vanteras_catalog_need_root_id = self.root_b
        self.assertEqual(self.website_a.vanteras_catalog_need_root_id, self.root_a)

    def test_08_settings_do_not_change_storefront_visibility_publicity_or_menus(self):
        website = self.website_a
        before = {
            "ecommerce_access": website.ecommerce_access,
            "prevent_sale": website.prevent_sale,
            "shop_ppg": website.shop_ppg,
            "shop_default_sort": website.shop_default_sort,
            "google_analytics_key": website.google_analytics_key,
            "custom_code_head": website.custom_code_head,
        }
        menu_count = self.env["website.menu"].search_count([
            ("website_id", "=", website.id),
        ])
        category_count = self.env["product.public.category"].search_count([])

        self._save_settings(
            website,
            {"bev", "hev", "phev", "erev"},
            vanteras_catalog_group_by_model=True,
            vanteras_catalog_filters=True,
            vanteras_catalog_need_root_id=self.root_a.id,
        )
        self._save_settings(
            self.website_b,
            vanteras_catalog_need_root_id=self.root_b.id,
        )

        self.assertEqual(website.ecommerce_access, before["ecommerce_access"])
        self.assertEqual(website.prevent_sale, before["prevent_sale"])
        self.assertEqual(website.shop_ppg, before["shop_ppg"])
        self.assertEqual(website.shop_default_sort, before["shop_default_sort"])
        self.assertEqual(website.google_analytics_key, before["google_analytics_key"])
        self.assertEqual(website.custom_code_head, before["custom_code_head"])
        self.assertEqual(
            self.env["website.menu"].search_count([
                ("website_id", "=", website.id),
            ]),
            menu_count,
        )
        self.assertEqual(
            self.env["product.public.category"].search_count([]),
            category_count,
        )

        self._save_settings(
            website,
            {"bev", "hev", "phev", "erev"},
            vanteras_catalog_group_by_model=False,
            vanteras_catalog_filters=False,
            vanteras_catalog_need_root_id=False,
        )
        self.assertFalse(website.vanteras_catalog_need_root_id)
        self.assertFalse(website.vanteras_catalog_group_by_model)
        self.assertFalse(website.vanteras_catalog_filters)
        # Vaciar la raíz en un sitio no toca la del otro.
        self.assertEqual(self.website_b.vanteras_catalog_need_root_id, self.root_b)

    def test_09_settings_require_native_administrator_access(self):
        admin = self.env.ref("base.user_admin")
        self.assertTrue(admin.has_group("base.group_system"))
        self.assertTrue(admin.has_group("website.group_website_designer"))

        designer = self.env["res.users"].create({
            "name": "VNT Ajustes Diseñador",
            "login": "vnt_ajustes_designer",
            "group_ids": [Command.set([
                self.env.ref("base.group_user").id,
                self.env.ref("website.group_website_designer").id,
            ])],
        })
        self.assertTrue(designer.has_group("website.group_website_designer"))
        self.assertFalse(designer.has_group("base.group_system"))
        with self.assertRaises(AccessError):
            self.env["res.config.settings"].with_user(designer).create({
                "website_id": self.website_a.id,
                "vanteras_catalog_filters": True,
            })

        employee = self.env["res.users"].create({
            "name": "VNT Ajustes Empleado",
            "login": "vnt_ajustes_employee",
            "group_ids": [Command.set([self.env.ref("base.group_user").id])],
        })
        with self.assertRaises(AccessError):
            self.env["res.config.settings"].with_user(employee).create({
                "website_id": self.website_a.id,
            })
        with self.assertRaises(AccessError):
            self.env["res.config.settings"].with_user(employee).create({}).execute()
