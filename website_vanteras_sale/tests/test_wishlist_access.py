# Part of website_vanteras_sale. See LICENSE file for full copyright and licensing details.

from odoo.tests import HttpCase, tagged
from odoo.tests.common import new_test_user


@tagged("post_install", "-at_install")
class TestWebsiteVanterasSaleWishlist(HttpCase):
    """Pruebas transaccionales de GET /shop/wishlist con el acceso de tienda.

    El usuario interno es ficticio y vive solo en la transacción de prueba:
    no se usan usuarios reales ni se persisten cambios en el sitio.
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.website = cls.env["website"].search([], limit=1)
        cls.internal_login = "vnt_wishlist_internal_test"
        new_test_user(
            cls.env,
            login=cls.internal_login,
            groups="base.group_user",
        )

    def _restrictive(self):
        self.website.write({"ecommerce_access": "logged_in"})

    def test_anonymous_restricted_wishlist_redirects_to_login(self):
        """Anónimo + tienda restringida: 303 a login, sin seguir redirección."""
        self._restrictive()
        self.authenticate(None, None)
        response = self.url_open("/shop/wishlist", allow_redirects=False)
        self.assertEqual(response.status_code, 303)
        self.assertURLEqual(
            response.headers["Location"], "/web/login?redirect=/shop/wishlist"
        )

    def test_anonymous_everyone_wishlist_is_public(self):
        """Anónimo + tienda pública: la página sigue respondiendo 200."""
        self.website.write({"ecommerce_access": "everyone"})
        self.authenticate(None, None)
        response = self.url_open("/shop/wishlist", allow_redirects=False)
        self.assertEqual(response.status_code, 200)

    def test_internal_user_keeps_wishlist_access_when_restricted(self):
        """Interno conectado + tienda restringida: conserva acceso (200)."""
        self._restrictive()
        self.authenticate(self.internal_login, self.internal_login)
        response = self.url_open("/shop/wishlist", allow_redirects=False)
        self.assertEqual(response.status_code, 200)
