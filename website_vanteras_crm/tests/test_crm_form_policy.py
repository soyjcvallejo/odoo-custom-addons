# Part of website_vanteras_crm. See LICENSE file for full copyright and licensing details.
import re
from contextlib import contextmanager
from datetime import timedelta
from unittest.mock import patch

from lxml import etree

from odoo import fields
from odoo.tests import HttpCase, tagged
from odoo.tools import html2plaintext

from odoo.addons.website_vanteras_crm.models.crm_lead import ASESORIA_SUBJECT

POLICY_FIELD = "vanteras_crm_form_policy"


@tagged("post_install", "-at_install")
class TestVanterasCrmFormPolicy(HttpCase):
    """Pruebas funcionales transaccionales de la política por sitio.

    Datos sintéticos, sin correos reales (transporte de correo bloqueado) y
    cursor de prueba con rollback: nada de lo creado aquí persiste.
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.enterClassContext(patch(
            "odoo.addons.base.models.ir_mail_server.IrMail_Server.send_email",
            side_effect=RuntimeError("Envío de correo prohibido en las pruebas de política CRM"),
        ))
        cls.website = cls.env["website"].search([], order="id", limit=1)
        if not cls.website:
            raise AssertionError("Debe existir un sitio web en la base de pruebas.")
        cls.page = cls.env.ref("website_vanteras_crm.vanteras_asesoria_page_record")
        cls.team = cls.env["crm.team"].create({
            "name": "Ventas Política CRM (sintético)",
            "company_id": cls.env.company.id,
        })
        cls.other_team = cls.env["crm.team"].create({
            "name": "Equipo ajeno Política CRM (sintético)",
            "company_id": cls.env.company.id,
        })
        user_vals = {
            "name": "Asesora Política CRM Sintética",
            "login": "politica_crm_asesora_sintetica",
            "email": "politica.crm.asesora@example.com",
            "password": "Politica-crm-sintetica-123!",
            "company_id": cls.env.company.id,
            "company_ids": [(6, 0, [cls.env.company.id])],
        }
        cls.default_user = cls.env["res.users"].with_context(
            no_reset_password=True
        ).create(dict(user_vals))
        cls.other_user = cls.env["res.users"].with_context(
            no_reset_password=True
        ).create(dict(
            user_vals,
            name="Otro usuario Política CRM sintético",
            login="politica_crm_otro_sintetico",
            email="politica.crm.otro@example.com",
        ))
        cls.sales_user = cls.env["res.users"].with_context(
            no_reset_password=True
        ).create({
            "name": "Vendedor Política CRM Sintético",
            "login": "politica_crm_vendedor_sintetico",
            "email": "politica.crm.vendedor@example.com",
            "password": "Politica-crm-vendedor-123!",
            "company_id": cls.env.company.id,
            "company_ids": [(6, 0, [cls.env.company.id])],
            "group_ids": [(6, 0, [cls.env.ref("sales_team.group_sale_salesman").id])],
        })
        cls.website.write({
            "crm_default_team_id": cls.team.id,
            "crm_default_user_id": cls.default_user.id,
        })
        cls.lead_model = cls.env["crm.lead"].sudo()
        cls.medium_website = cls.env.ref("utm.utm_medium_website")

    def _set_policy(self, website, policy):
        website.write({POLICY_FIELD: policy})
        self.env.flush_all()

    def _set_page_published(self, published):
        self.page.write({"is_published": published})
        self.env.flush_all()

    def _create_site_page_copy(self, published=False, **vals):
        copy_vals = {
            "website_id": self.website.id,
            "url": "/asesoria",
            "is_published": published,
        }
        copy_vals.update(vals)
        page = self.page.copy(copy_vals)
        self.env.flush_all()
        return page

    def _asesoria_published(self, website=None):
        result = (website or self.website)._vanteras_asesoria_page_published()
        self.assertIs(type(result), bool, "El helper debe devolver solo un booleano.")
        return result

    def _valid_payload(self):
        return {
            "name": ASESORIA_SUBJECT,
            "contact_name": "Prueba Política CRM Sintética",
            "email_from": "prueba.politica.crm@example.com",
            "phone": "+591 70000002",
            "description": "Uso urbano entre semana; recorridos diarios.",
            "Carga": "En casa por las noches",
        }

    def _post_public(self, payload, url="/website/form/crm.lead", headers=None):
        self.authenticate(None, None)
        return self.url_open(url, data=payload, headers=headers or {})

    def _post_partner(self, payload, headers=None):
        return self._post_public(payload, url="/website/form/res.partner", headers=headers)

    def _post_mail(self, payload):
        return self._post_public(payload, url="/website/form/mail.mail")

    def _count(self, model):
        self.env.invalidate_all()
        return self.env[model].sudo().search_count([])

    def _lead_count(self):
        return self._count("crm.lead")

    def _snapshot(self):
        return {
            model: self._count(model)
            for model in (
                "crm.lead",
                "mail.mail",
                "res.partner",
                "website.visitor",
                "ir.attachment",
                "mail.message",
            )
        }

    def _partner_form_records(self, field_names):
        ir_model = self.env["ir.model"].sudo().search(
            [("model", "=", "res.partner")], limit=1
        )
        self.assertTrue(ir_model, "Debe existir ir.model para res.partner.")
        ir_fields = self.env["ir.model.fields"].sudo().search([
            ("model_id", "=", ir_model.id),
            ("name", "in", list(field_names)),
        ])
        self.assertEqual(
            set(ir_fields.mapped("name")),
            set(field_names),
            "Los campos sintéticos del fixture deben existir en res.partner.",
        )
        return ir_model, ir_fields

    def _set_partner_form_blacklist(self, blacklist_by_field_id):
        self.env.flush_all()
        for field_id, blacklisted in blacklist_by_field_id.items():
            self.env.cr.execute(
                "UPDATE ir_model_fields"
                " SET website_form_blacklisted = %s"
                " WHERE id = %s",
                (blacklisted, field_id),
            )
        self.env.invalidate_all()

    @contextmanager
    def _partner_form_fixture(self, field_names):
        """Fixture local y transaccional para el formulario sintético de partner.

        Reproduce la ausencia de website_sale desactivando el acceso global y
        poniendo en lista negra solo los campos que enviará la prueba. Después
        permite habilitar el acceso y esos campos con el mecanismo nativo,
        restaurando y comprobando el estado original al salir.
        """
        ir_model, ir_fields = self._partner_form_records(field_names)
        original_access = ir_model.website_form_access
        original_blacklist = {
            field.id: field.website_form_blacklisted for field in ir_fields
        }

        def enable_partner_form():
            ir_model.write({"website_form_access": True})
            self.assertTrue(
                self.env["ir.model.fields"].sudo().formbuilder_whitelist(
                    "res.partner", list(field_names)
                )
            )
            self.env.flush_all()
            self.env.invalidate_all()
            self.assertTrue(ir_model.website_form_access)
            for field in ir_fields:
                self.assertFalse(
                    field.website_form_blacklisted,
                    "El fixture debe permitir los campos sintéticos enviados.",
                )

        try:
            ir_model.write({"website_form_access": False})
            self._set_partner_form_blacklist({
                field.id: True for field in ir_fields
            })
            self.env.flush_all()
            self.env.invalidate_all()
            self.assertFalse(ir_model.website_form_access)
            for field in ir_fields:
                self.assertTrue(field.website_form_blacklisted)
            yield enable_partner_form
        finally:
            ir_model.write({"website_form_access": original_access})
            self._set_partner_form_blacklist(original_blacklist)
            self.env.flush_all()
            self.env.invalidate_all()
            self.assertEqual(ir_model.website_form_access, original_access)
            for field in ir_fields:
                self.assertEqual(
                    field.website_form_blacklisted,
                    original_blacklist[field.id],
                    "El fixture debe restaurar el estado original de los campos.",
                )

    def _assert_rejected(self, response):
        self.assertEqual(response.status_code, 200)
        result = response.json()
        self.assertNotIn("id", result)
        self.assertIn("error", result)
        self.assertIn("formulario web", result["error"])
        self.assertNotIn("Traceback", result["error"])

    def test_01_policy_defaults_native_and_settings_are_per_site(self):
        company = self.env.company
        website_a = self.env["website"].create({
            "name": "VNT Política CRM Sitio A",
            "domain": "vnt-crm-politica-a.test",
            "company_id": company.id,
        })
        website_b = self.env["website"].create({
            "name": "VNT Política CRM Sitio B",
            "domain": "vnt-crm-politica-b.test",
            "company_id": company.id,
        })
        self.assertEqual(website_a[POLICY_FIELD], "native")
        self.assertEqual(website_b[POLICY_FIELD], "native")

        views = self.env["res.config.settings"].get_views([(False, "form")])
        arch = views["views"]["form"]["arch"]
        doc = etree.fromstring(arch.encode())
        blocks = doc.xpath("//*[@id='vanteras_crm_policy_settings_block']")
        self.assertEqual(len(blocks), 1)
        self.assertEqual(blocks[0].get("invisible"), "not website_id")
        self.assertTrue(blocks[0].xpath(f".//field[@name='{POLICY_FIELD}']"))
        self.assertIn('name="website_id"', arch)

        self.env["res.config.settings"].create({
            "website_id": website_a.id,
            POLICY_FIELD: "blocked",
        }).execute()
        self.env.flush_all()
        self.assertEqual(website_a[POLICY_FIELD], "blocked")
        self.assertEqual(website_b[POLICY_FIELD], "native")

    def test_02_blocked_rejects_submission_without_side_effects(self):
        self._set_policy(self.website, "blocked")
        self._set_page_published(False)
        before = self._snapshot()

        payload = self._valid_payload()
        payload["team_id"] = str(self.other_team.id)
        payload["user_id"] = str(self.other_user.id)
        response = self._post_public(payload)
        self._assert_rejected(response)
        self.assertEqual(self._snapshot(), before)

        arbitrary = {
            "name": "Consulta arbitraria sintética",
            "contact_name": "Otra persona sintética",
            "email_from": "arbitraria.politica.crm@example.com",
            "phone": "+591 70000003",
        }
        response = self._post_public(arbitrary)
        self._assert_rejected(response)
        self.assertEqual(self._snapshot(), before)

    def test_03_blocked_keeps_other_forms_and_manual_crm_working(self):
        self._set_policy(self.website, "blocked")
        self._set_page_published(False)
        before = self._snapshot()

        mail_count_before = self._count("mail.mail")
        mail_payload = {
            "email_from": "formulario.politica.crm@example.com",
            "email_to": "destino.politica.crm@example.com",
            "subject": "Prueba sintética de correo web",
            "body": "Contenido sintético de prueba.",
        }
        mail_payload["website_form_signature"] = self.env[
            "website"
        ]._get_website_form_signature("mail.mail", mail_payload)
        with patch(
            "odoo.addons.mail.models.mail_mail.MailMail.send",
            return_value=True,
        ):
            response = self._post_mail(mail_payload)
        self.assertEqual(response.status_code, 200)
        result = response.json()
        self.assertIn("id", result)
        self.assertEqual(self._count("mail.mail") - mail_count_before, 1)
        self.assertEqual(self._lead_count(), before["crm.lead"])

        partner_payload = {
            "name": "Contacto Formulario Política CRM Sintético",
            "email": "contacto.politica.crm@example.com",
            "phone": "+591 70000004",
        }
        with self._partner_form_fixture(("name", "email", "phone")) as enable_partner_form:
            # Sin el acceso global de website_sale, el formulario se rechaza
            # sin crear partner ni afectar a CRM.
            partner_count_before = self._count("res.partner")
            response = self._post_partner(partner_payload)
            self.assertEqual(response.status_code, 200)
            result = response.json()
            self.assertNotIn("id", result)
            self.assertTrue(result.get("error"))
            self.assertEqual(self._count("res.partner"), partner_count_before)
            self.assertEqual(self._lead_count(), before["crm.lead"])

            enable_partner_form()
            partner_count_before = self._count("res.partner")
            response = self._post_partner(partner_payload)
            self.assertEqual(response.status_code, 200)
            result = response.json()
            self.assertIn("id", result)
            partner = self.env["res.partner"].sudo().browse(result["id"])
            self.assertTrue(partner.exists())
            self.assertEqual(partner.email, "contacto.politica.crm@example.com")
            self.assertEqual(self._count("res.partner") - partner_count_before, 1)
            self.assertEqual(self._lead_count(), before["crm.lead"])

        im_model = self.env["ir.model"].sudo().search([("model", "=", "crm.lead")], limit=1)
        self.assertTrue(im_model.website_form_access)

        lead = self.lead_model.with_user(self.sales_user).create({
            "name": "Alta manual CRM Política Sintética",
            "contact_name": "Contacto manual sintético",
            "email_from": "manual.politica.crm@example.com",
            "team_id": self.team.id,
            "user_id": self.sales_user.id,
        })
        self.assertTrue(lead.exists())
        self.assertEqual(self._lead_count() - before["crm.lead"], 1)

    def test_04_published_policy_requires_published_asesoria_page(self):
        self._set_policy(self.website, "published")
        self._set_page_published(False)
        before = self._lead_count()

        response = self._post_public(self._valid_payload())
        self._assert_rejected(response)
        self.assertEqual(self._lead_count(), before)

        self._set_page_published(True)
        response = self._post_public(self._valid_payload())
        self.assertEqual(response.status_code, 200)
        result = response.json()
        self.assertIn("id", result)
        self.assertNotIn("error", result)
        self.env.invalidate_all()
        lead = self.lead_model.browse(result["id"])
        self.assertTrue(lead.exists())
        self.assertEqual(lead.name, ASESORIA_SUBJECT)
        self.assertEqual(lead.contact_name, "Prueba Política CRM Sintética")
        self.assertEqual(lead.team_id, self.team)
        self.assertEqual(lead.user_id, self.default_user)
        self.assertEqual(lead.medium_id, self.medium_website)
        self.assertIn("Uso urbano entre semana", html2plaintext(lead.description or ""))
        self.assertEqual(self._lead_count() - before, 1)

        self._set_page_published(False)
        response = self._post_public(self._valid_payload())
        self._assert_rejected(response)
        self.assertEqual(self._lead_count() - before, 1)

    def test_05_native_policy_and_other_website_keep_native_behavior(self):
        self._set_policy(self.website, "native")
        self._set_page_published(False)
        before = self._lead_count()
        response = self._post_public(self._valid_payload())
        self.assertEqual(response.status_code, 200)
        result = response.json()
        self.assertIn("id", result)
        self.assertEqual(self._lead_count() - before, 1)

        other_website = self.env["website"].create({
            "name": "VNT Política CRM Otro Sitio",
            "domain": "vnt-crm-politica-otro.test",
            "company_id": self.env.company.id,
        })
        self.assertEqual(other_website[POLICY_FIELD], "native")
        self._set_policy(self.website, "blocked")
        before_blocked = self._lead_count()
        response = self._post_public(self._valid_payload())
        self._assert_rejected(response)
        self.assertEqual(self._lead_count(), before_blocked)

        response = self._post_public(
            self._valid_payload(),
            headers={"Host": "vnt-crm-politica-otro.test"},
        )
        self.assertEqual(response.status_code, 200)
        result = response.json()
        self.assertIn("id", result)
        self.assertEqual(self._lead_count() - before_blocked, 1)

    def test_06_auth_routes_are_not_captured_by_crm_block(self):
        self._set_policy(self.website, "blocked")
        self._set_page_published(False)
        before = self._lead_count()

        self.authenticate(None, None)
        login_page = self.url_open("/web/login")
        self.assertEqual(login_page.status_code, 200)
        self.assertIn(b'name="login"', login_page.content)

        reset_page = self.url_open("/web/reset_password")
        self.assertIn(reset_page.status_code, (200, 404))
        if reset_page.status_code == 200:
            reset_text = reset_page.text
            match = re.search(
                r'name="csrf_token"\s+value="([^"]+)"', reset_text
            )
            self.assertTrue(match, "La ruta de recuperación debe conservar su formulario nativo.")
            with patch(
                "odoo.addons.mail.models.mail_mail.MailMail.send",
                return_value=True,
            ):
                reset_response = self.url_open("/web/reset_password", data={
                    "login": self.default_user.login,
                    "csrf_token": match.group(1),
                })
            self.assertEqual(reset_response.status_code, 200)
            self.assertNotIn("Traceback", reset_response.text)

        signup_page = self.url_open("/web/signup")
        self.assertNotEqual(signup_page.status_code, 500)
        self.assertEqual(self._lead_count(), before)

    def test_07_published_policy_site_copy_precedence_both_directions(self):
        self._set_policy(self.website, "published")
        before = self._lead_count()

        # Genérica publicada + copia del sitio en borrador: prevalece la copia
        # del sitio y no se permite publicar el formulario.
        self._set_page_published(True)
        site_page = self._create_site_page_copy(published=False)
        self.assertFalse(self._asesoria_published())
        response = self._post_public(self._valid_payload())
        self._assert_rejected(response)
        self.assertEqual(self._lead_count(), before)

        # Case inverso: genérica en borrador + copia del sitio publicada.
        self._set_page_published(False)
        site_page.write({"is_published": True})
        self.env.flush_all()
        self.assertTrue(self._asesoria_published())
        response = self._post_public(self._valid_payload())
        self.assertEqual(response.status_code, 200)
        result = response.json()
        self.assertIn("id", result)
        self.assertNotIn("error", result)
        self.assertEqual(self._lead_count() - before, 1)

        # La consulta con usuario público sigue devolviendo solo un booleano.
        public_user = self.env.ref("base.public_user")
        self.assertTrue(
            self._asesoria_published(self.website.with_user(public_user)),
        )

    def test_08_published_policy_rejects_non_public_inactive_or_scheduled_page(self):
        self._set_policy(self.website, "published")
        # La genérica publicada no debe saltarse una copia del sitio restringida.
        self._set_page_published(True)
        site_page = self._create_site_page_copy(published=True)
        before = self._lead_count()
        self.assertTrue(self._asesoria_published())

        restricted_cases = [
            ({"visibility": "password"}, "contraseña"),
            ({"visibility": "connected"}, "solo conectados"),
            (
                {
                    "visibility": "restricted_group",
                    "group_ids": [(6, 0, [self.env.ref("base.group_user").id])],
                },
                "grupos",
            ),
        ]
        for vals, label in restricted_cases:
            with self.subTest(case=label):
                site_page.write(vals)
                self.env.flush_all()
                self.assertFalse(self._asesoria_published())
                response = self._post_public(self._valid_payload())
                self._assert_rejected(response)
                self.assertEqual(self._lead_count(), before)

        # Volver a pública permite de nuevo; desactivarla lo impide aunque la
        # genérica siga publicada.
        site_page.write({"visibility": "public"})
        self.env.flush_all()
        self.assertTrue(self._asesoria_published())

        site_page.write({"active": False})
        self.env.flush_all()
        self.assertFalse(self._asesoria_published())
        response = self._post_public(self._valid_payload())
        self._assert_rejected(response)
        self.assertEqual(self._lead_count(), before)

        site_page.write({"active": True, "is_published": True})
        self.env.flush_all()
        self.assertTrue(self._asesoria_published())

        # Programada para el futuro: no cuenta como publicada todavía.
        site_page.write({"publish_on": fields.Datetime.now() + timedelta(days=3)})
        self.env.flush_all()
        self.assertFalse(self._asesoria_published())
        response = self._post_public(self._valid_payload())
        self._assert_rejected(response)
        self.assertEqual(self._lead_count(), before)
        self.assertTrue(self.page.is_published)

    def test_09_other_website_ignored_and_blocked_native_preserved(self):
        self._set_policy(self.website, "published")
        self._set_page_published(False)
        before = self._lead_count()

        other_website = self.env["website"].create({
            "name": "VNT Política CRM Otro Sitio Asesoría",
            "domain": "vnt-crm-politica-asesoria-otro.test",
            "company_id": self.env.company.id,
        })
        other_page = self.page.copy({
            "website_id": other_website.id,
            "url": "/asesoria",
            "is_published": True,
        })
        self.env.flush_all()
        self.assertTrue(other_page.is_published)
        self.assertFalse(self._asesoria_published(self.website))
        response = self._post_public(self._valid_payload())
        self._assert_rejected(response)
        self.assertEqual(self._lead_count(), before)

        # blocked rechaza aunque /asesoria esté publicada.
        site_page = self._create_site_page_copy(published=True)
        self._set_page_published(True)
        self.assertTrue(self._asesoria_published())
        self._set_policy(self.website, "blocked")
        self.assertFalse(self.website._vanteras_crm_form_allowed())
        response = self._post_public(self._valid_payload())
        self._assert_rejected(response)
        self.assertEqual(self._lead_count(), before)

        # native sigue permitiendo aunque ambas páginas estén en borrador.
        self._set_page_published(False)
        site_page.write({"is_published": False})
        self.env.flush_all()
        self.assertFalse(self._asesoria_published())
        self._set_policy(self.website, "native")
        self.assertTrue(self.website._vanteras_crm_form_allowed())
        response = self._post_public(self._valid_payload())
        self.assertEqual(response.status_code, 200)
        result = response.json()
        self.assertIn("id", result)
        self.assertNotIn("error", result)
        self.assertEqual(self._lead_count() - before, 1)
