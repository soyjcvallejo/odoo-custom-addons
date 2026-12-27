# Part of website_vanteras_catalog. See LICENSE file for full copyright and licensing details.

from odoo import models


class ProductProduct(models.Model):
    _inherit = "product.product"

    def _is_add_to_cart_allowed(self) -> bool:
        """Never allow buying opt-in quote-only vehicles, even if prevent_sale is off."""
        website = self.env.website
        if website and website._vanteras_catalog_is_quote_only_product(self):
            return False
        return super()._is_add_to_cart_allowed()

    def _prepare_jsonld_vals(self, **kwargs):
        """Strip ``offers`` from quote-only vehicle variants on the opt-in website.

        Decision 9.3 B authorises this single exception to the native OCB
        JSON-LD generator: keep every native key and value, and only drop
        ``offers`` from variants of vehicles that are quote-only on the
        current website. The website is resolved exactly as OCB does
        (``env.website`` or the ``host_id`` context key).
        """
        vals = super()._prepare_jsonld_vals(**kwargs)
        website = self.env.website or self.env["website"].browse(
            self.env.context.get("host_id")
        )
        if not website or not website._vanteras_catalog_is_quote_only_product(self):
            return vals
        vals = dict(vals)
        vals.pop("offers", None)
        return vals
