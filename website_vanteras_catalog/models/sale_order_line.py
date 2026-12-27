# Part of website_vanteras_catalog. See LICENSE file for full copyright and licensing details.

from odoo import models
from odoo.exceptions import UserError


class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"

    def _check_validity(self):
        """Block quote-only vehicle lines in a website cart regardless of prevent_sale."""
        website = self.order_id.website_id
        if (
            website
            and not self.combo_item_id
            and website._vanteras_catalog_is_quote_only_product(
                self.product_template_id
            )
        ):
            raise UserError(
                self.env._(
                    "The given product does not have a price therefore it cannot be added to cart."
                )
            )
        return super()._check_validity()
