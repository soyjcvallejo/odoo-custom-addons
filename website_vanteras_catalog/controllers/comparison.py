# Part of website_vanteras_catalog. See LICENSE file for full copyright and licensing details.

from odoo.http import route

from odoo.addons.website_sale.controllers.comparison import ProductComparison


class ProductComparisonVanterasCatalog(ProductComparison):
    """Align the native product comparator with technology visibility.

    The native comparator searches ``product.product`` by IDs without using
    ``sale_product_domain()``. These overrides only exclude products hidden by
    the website technology rule for public/portal requests; they do not
    reimplement the comparator view or widen permissions (no ``sudo``).
    """

    def _vanteras_catalog_filter_visible_products(self, products):
        website = self.env.website
        if not website._vanteras_catalog_technology_visibility_active():
            return products
        return products.filtered(
            lambda product: not website._vanteras_catalog_is_technology_hidden(
                product
            )
        )

    @route()
    def product_compare(self, **post):
        website = self.env.website
        if website._vanteras_catalog_technology_visibility_active():
            requested = [
                int(value)
                for value in post.get("products", "").split(",")
                if value.isdigit()
            ]
            visible = self._vanteras_catalog_filter_visible_products(
                self.env["product.product"].search([("id", "in", requested)])
            )
            post["products"] = ",".join(str(product.id) for product in visible)
        return super().product_compare(**post)

    @route()
    def get_product_data(self, product_ids):
        website = self.env.website
        if website._vanteras_catalog_technology_visibility_active():
            visible = self._vanteras_catalog_filter_visible_products(
                self.env["product.product"].search(
                    [("id", "in", product_ids)]
                )
            )
            product_ids = visible.ids
        return super().get_product_data(product_ids)
