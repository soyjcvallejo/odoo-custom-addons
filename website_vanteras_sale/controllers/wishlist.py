# Part of website_vanteras_sale. See LICENSE file for full copyright and licensing details.

from odoo.addons.website_sale.controllers.wishlist import ProductWishlist
from odoo.http import request, route


class ProductWishlistSale(ProductWishlist):
    @route()
    def shop_wishlist(self, **kw):
        """Aplica a la página de deseos el mismo acceso que /shop.

        Solo cubre GET /shop/wishlist. Con el sitio en ``logged_in`` un
        visitante anónimo es redirigido a login (303, igual que /shop); con
        ``everyone`` o un usuario conectado (interno, portal o cliente) la
        conducta es la nativa.
        """
        if not self.env.website.has_ecommerce_access():
            return request.redirect("/web/login?redirect=/shop/wishlist")
        return super().shop_wishlist(**kw)
