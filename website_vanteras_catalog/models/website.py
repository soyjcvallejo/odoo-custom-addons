# Part of website_vanteras_catalog. See LICENSE file for full copyright and licensing details.

from odoo import api, fields, models

VANTERAS_CATALOG_PRICE_ORDERS = ("list_price asc", "list_price desc")
VANTERAS_CATALOG_FALLBACK_SORT = "website_sequence asc"


def is_vanteras_catalog_price_order(order):
    """Return whether an ``order`` expression sorts by an internal price."""
    if not order:
        return False
    text = str(order).lower()
    return "list_price" in text or "standard_price" in text


class Website(models.Model):
    _inherit = "website"

    vanteras_catalog_group_by_model = fields.Boolean(
        string="Group shop by vehicle model",
        default=False,
        help="When enabled, /shop shows one representative product.template "
        "per vehicle model instead of one card per commercial version, and the "
        "website catalogue works as quote-only for vehicles. Disabled by "
        "default and configured independently per website.",
    )

    def _vanteras_catalog_is_quote_only_product(self, product_or_template):
        """Return whether a product is quote-only on this website.

        The rule is opt-in per website and limited to vehicle templates
        (``vehicle_model_id``) applicable to the website. Non-vehicle products
        and websites without the opt-in keep the native behaviour.
        """
        self.ensure_one()
        if not self.vanteras_catalog_group_by_model:
            return False
        template = product_or_template
        if not template:
            return False
        if template._name == "product.product":
            template = template.product_tmpl_id
        if not template.vehicle_model_id:
            return False
        if template.website_id and template.website_id != self:
            return False
        return True

    @api.model
    def _vanteras_catalog_active_website(self):
        """Return the current website for model-level view checks."""
        website = self.env.website
        if not website:
            website_id = (
                self.env.context.get("website_id")
                or self.env.context.get("host_id")
            )
            if website_id:
                website = self.env["website"].browse(website_id)
        if not website and len(self) == 1:
            website = self
        return website

    @api.model
    def is_view_active(self, key):
        """Hide the native price range control on opt-in catalogue sites.

        With grouping active, the range endpoints come from internal
        ``list_price`` values, so the price filter must not be rendered or
        computed on that website. Other websites keep the native view state.
        """
        if key == "website_sale.filter_products_price":
            website = self._vanteras_catalog_active_website()
            if website and website.vanteras_catalog_group_by_model:
                return False
        return super().is_view_active(key)

    def _get_product_sort_mapping(self):
        mapping = super()._get_product_sort_mapping()
        if self and self.vanteras_catalog_group_by_model:
            mapping = tuple(
                item for item in mapping if item[0] not in VANTERAS_CATALOG_PRICE_ORDERS
            )
        return mapping

    def _vanteras_catalog_default_sort(self):
        """Return the safe default sort for the website catalogue."""
        self.ensure_one()
        if (
            self.vanteras_catalog_group_by_model
            and self.shop_default_sort in VANTERAS_CATALOG_PRICE_ORDERS
        ):
            return VANTERAS_CATALOG_FALLBACK_SORT
        return self.shop_default_sort

    def _prevent_product_sale(self, product_or_template, is_zero_price_product):
        if self._vanteras_catalog_is_quote_only_product(product_or_template):
            return True
        return super()._prevent_product_sale(
            product_or_template, is_zero_price_product
        )
