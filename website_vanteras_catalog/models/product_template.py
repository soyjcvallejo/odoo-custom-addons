# Part of website_vanteras_catalog. See LICENSE file for full copyright and licensing details.

from odoo import models


class ProductTemplate(models.Model):
    _inherit = "product.template"

    def _get_sales_prices(self, pricelist_sudo, fiscal_position_sudo, website):
        """Hide quote-only vehicle prices only in the explicit website catalogue."""
        prices = super()._get_sales_prices(
            pricelist_sudo, fiscal_position_sudo, website
        )
        if not website:
            return prices
        for template in self:
            if not website._vanteras_catalog_is_quote_only_product(template):
                continue
            values = prices.get(template.id)
            if not values:
                continue
            values = dict(values)
            values["raw_pricelist_price"] = 0.0
            values["price_reduce"] = 0.0
            values.pop("base_price", None)
            values.pop("base_unit_price", None)
            prices[template.id] = values
        return prices

    def _get_additional_combination_info(
        self, product_or_template, quantity, uom, website, pricelist,
        fiscal_position, **kwargs
    ):
        """Hide quote-only vehicle prices in the explicit website product page."""
        info = super()._get_additional_combination_info(
            product_or_template, quantity, uom, website, pricelist,
            fiscal_position, **kwargs
        )
        if not website or not website._vanteras_catalog_is_quote_only_product(
            product_or_template
        ):
            return info
        info = dict(info)
        info.update({
            "price": 0.0,
            "list_price": 0.0,
            "raw_pricelist_price": 0.0,
            "has_discounted_price": False,
            "compare_list_price": 0,
            "hide_price": True,
            "prevent_sale": True,
        })
        info.pop("base_unit_price", None)
        if info.get("packaging_prices"):
            info["packaging_prices"] = {
                uom_id: 0.0 for uom_id in info["packaging_prices"]
            }
        return info

    def _website_show_quick_add(self, product=None):
        """Never offer quick add for opt-in quote-only vehicles."""
        website = self.env.website
        product_or_template = product or self
        if website and website._vanteras_catalog_is_quote_only_product(
            product_or_template
        ):
            return False
        return super()._website_show_quick_add(product=product)
