# Part of website_vanteras. See LICENSE file for full copyright and licensing details.

from lxml import html as lxml_html

from odoo.tests import HttpCase, tagged
from odoo.tools.binary import BinaryBytes


@tagged("post_install", "-at_install")
class TestWebsiteVanteras(HttpCase):
    """Comprueba la página /vanteras: configuración, render y datos de compañía.

    Los datos de contacto usados aquí son ficticios y viven solo en la
    transacción de prueba.
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.page = cls.env.ref("website_vanteras.vanteras_page_record")
        cls.website = cls.page.website_id or cls.env["website"].search([], limit=1)
        cls.company = cls.website.company_id or cls.env.company
        cls.view_xmlid = cls.env["ir.model.data"].search(
            [
                ("module", "=", "website_vanteras"),
                ("name", "=", "vanteras_page"),
            ],
            limit=1,
        )

    def setUp(self):
        super().setUp()
        # Fixture: sin foto de portada configurada al iniciar cada prueba.
        self.website.write(
            {
                "vanteras_hero_image": False,
                "vanteras_hero_image_alt": False,
            }
        )

    def _render_page(self):
        response = self.url_open("/vanteras")
        self.assertEqual(response.status_code, 200)
        document = lxml_html.fromstring(response.text)
        nodes = document.xpath(
            "//*[contains(concat(' ', normalize-space(@class), ' '), ' vnt-page ')]"
        )
        self.assertEqual(len(nodes), 1, "La página debe tener un único contenedor .vnt-page")
        return lxml_html.tostring(nodes[0], encoding="unicode")

    def test_page_configuration(self):
        """La página es nativa, publicada, con url propia y sin cabecera/pie."""
        self.assertEqual(self.page.url, "/vanteras")
        self.assertTrue(self.page.is_published)
        self.assertFalse(self.page.header_visible)
        self.assertFalse(self.page.footer_visible)
        self.assertEqual(self.page.view_id.type, "qweb")
        self.assertIn("vnt-page", self.page.view_id.arch)
        self.assertTrue(self.page.website_indexed)

    def test_page_data_is_noupdate(self):
        """El archivo de vista/página lleva noupdate para conservar ediciones."""
        self.assertTrue(self.view_xmlid, "Falta el xmlid website_vanteras.vanteras_page")
        self.assertTrue(self.view_xmlid.noupdate)
        page_xmlid = self.env["ir.model.data"].search(
            [
                ("module", "=", "website_vanteras"),
                ("name", "=", "vanteras_page_record"),
            ],
            limit=1,
        )
        self.assertTrue(page_xmlid, "Falta el xmlid website_vanteras.vanteras_page_record")
        self.assertTrue(page_xmlid.noupdate)

    def test_page_renders_with_company_contact(self):
        """El contacto sale de la compañía y el logo del sitio, no del repo."""
        self.company.write(
            {
                "phone": "+591 70000000",
                "email": "pruebas@example.com",
                "street": "Calle Prueba 123",
                "city": "Santa Cruz de la Sierra",
            }
        )
        content = self._render_page()
        self.assertIn("¿Eléctrico o híbrido para tu día a día?", content)
        self.assertIn("Tu vehículo se importa bajo pedido.", content)
        self.assertIn("wa.me/59170000000", content)
        self.assertIn("tel:+59170000000", content)
        self.assertIn("mailto:pruebas@example.com", content)
        self.assertIn("Calle Prueba 123", content)
        self.assertIn("/web/image/website/%s/logo" % self.website.id, content)
        # Sin foto configurada se sirve el marcador de posición de Odoo.
        self.assertIn("/web/static/img/placeholder.png", content)

    def test_page_renders_without_contact_data(self):
        """Sin teléfono, correo ni dirección la página renderiza sin enlaces vacíos."""
        self.company.write(
            {
                "phone": False,
                "email": False,
                "street": False,
                "street2": False,
                "city": False,
                "zip": False,
                "state_id": False,
            }
        )
        content = self._render_page()
        self.assertIn("¿Eléctrico o híbrido para tu día a día?", content)
        self.assertNotIn("wa.me/", content)
        self.assertNotIn("tel:", content)
        self.assertNotIn("mailto:", content)

    def test_hero_image_from_website_field(self):
        """La foto de portada es un campo binario del sitio, servido por /web/image."""
        self.website.vanteras_hero_image = BinaryBytes(b"fake-image-bytes")
        content = self._render_page()
        self.assertIn(
            "/web/image/website/%s/vanteras_hero_image" % self.website.id, content
        )
        self.assertNotIn("/web/static/img/placeholder.png", content)

    def test_page_can_be_homepage(self):
        """El sitio puede usar /vanteras como página de inicio."""
        self.website.write({"homepage_url": "/vanteras"})
        self.assertEqual(self.website.homepage_url, "/vanteras")
        self.website.write({"homepage_url": "/"})
