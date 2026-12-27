# Part of website_vanteras_catalog. See LICENSE file for full copyright and licensing details.

from urllib.parse import urlencode

from odoo.fields import Domain

from odoo.addons.website_sale.controllers.main import WebsiteSale

from ..models.website import is_vanteras_catalog_price_order


class WebsiteSaleVanterasCatalog(WebsiteSale):
    def _get_search_order(self, post):
        """Ignore monetary ordering on the opt-in catalogue website."""
        website = self.env.website
        if website.vanteras_catalog_group_by_model:
            order = post.get("order") or website.shop_default_sort
            if is_vanteras_catalog_price_order(order):
                post["order"] = website._vanteras_catalog_default_sort()
        return super()._get_search_order(post)

    def _get_search_options(
        self,
        category=None,
        attribute_value_dict=None,
        tags=None,
        min_price=0.0,
        max_price=0.0,
        conversion_rate=1,
        **post,
    ):
        """Drop internal list_price bounds from the opt-in catalogue search."""
        website = self.env.website
        if website.vanteras_catalog_group_by_model:
            min_price = 0.0
            max_price = 0.0
        return super()._get_search_options(
            category=category,
            attribute_value_dict=attribute_value_dict,
            tags=tags,
            min_price=min_price,
            max_price=max_price,
            conversion_rate=conversion_rate,
            **post,
        )

    def _shop_get_query_url_kwargs(
        self,
        search,
        min_price,
        max_price,
        order=None,
        tags=None,
        on_sale=None,
        in_stock=None,
        **kwargs,
    ):
        """Never propagate internal price bounds or price sorts in shop URLs."""
        website = self.env.website
        if website.vanteras_catalog_group_by_model:
            min_price = 0
            max_price = 0
            if is_vanteras_catalog_price_order(order):
                order = None
        return super()._shop_get_query_url_kwargs(
            search,
            min_price,
            max_price,
            order=order,
            tags=tags,
            on_sale=on_sale,
            in_stock=in_stock,
            **kwargs,
        )

    def _shop_lookup_products(self, options, post, search, website):
        """Group shop results by vehicle model before facets and pagination.

        The native lookup already applies the website/product domain, search
        text, category, attribute, tag and price filters, and returns the full
        result set in the native order. When the website opts in, keep the
        first template of each vehicle model as its representative and let
        every non-vehicle template stand on its own.
        """
        fuzzy_search_term, product_count, search_result = super()._shop_lookup_products(
            options, post, search, website
        )
        if not website.vanteras_catalog_group_by_model or not search_result:
            return fuzzy_search_term, product_count, search_result

        grouped_result = self._group_shop_products_by_model(search_result)
        return fuzzy_search_term, len(grouped_result), grouped_result

    def _group_shop_products_by_model(self, products):
        """Return representative templates in first-appearance order."""
        representative_ids = []
        seen_keys = set()
        for product in products:
            model_id = product.vehicle_model_id.id
            key = ("model", model_id) if model_id else ("product", product.id)
            if key in seen_keys:
                continue
            seen_keys.add(key)
            representative_ids.append(product.id)
        return products.browse(representative_ids)

    def _prepare_product_values(self, product, **kwargs):
        """Add vehicle specifications and version links to the native page.

        Both are opt-in per website and limited to vehicle templates. The
        version links and specs are computed with the request environment
        (no sudo) so native website, publication, active, saleability and
        record-rule permissions keep applying.
        """
        values = super()._prepare_product_values(product, **kwargs)
        values["vanteras_vehicle_specs"] = []
        values["vanteras_vehicle_versions"] = []
        values["vanteras_whatsapp_quote_url"] = False
        website = self.env.website
        if not website.vanteras_catalog_group_by_model or not product.vehicle_model_id:
            return values
        values["vanteras_vehicle_specs"] = self._get_vehicle_specs(product)
        versions = self._get_vehicle_versions(product, website)
        if len(versions) > 1:
            values["vanteras_vehicle_versions"] = versions
        values["vanteras_whatsapp_quote_url"] = (
            self._get_whatsapp_quote_url(product, website)
        )
        return values

    def _get_whatsapp_quote_url(self, product, website):
        """Build the contextual WhatsApp quote URL for a vehicle page.

        The company phone follows the same rule as the cover: it is read from
        the website company (or the current company) and reduced to ASCII
        digits. Only public product data is read through the request
        environment (no sudo and no ACL changes); if a required piece is
        unavailable, no WhatsApp URL is returned so the native Contact Us CTA
        stays valid.
        """
        company = website.company_id or self.env.company
        phone = (company.phone or "").strip()
        digits = "".join(char for char in phone if char.isascii() and char.isdigit())
        if not digits:
            return False
        message = self._get_whatsapp_quote_message(product)
        if not message:
            return False
        return "https://wa.me/%s?%s" % (digits, urlencode({"text": message}))

    def _get_whatsapp_quote_message(self, product):
        """Return the Spanish quote text with brand, model, version and year.

        Only public product fields are read from the request environment (no
        sudo and no ACL changes): the commercial product name already carries
        brand and model, and the explicit version and year are appended when
        present. Amounts, sources and customer data are never included.
        """
        name = (product.name or "").strip()
        if not name:
            return False
        version = (product.vehicle_version or "").strip()
        year = str(product.vehicle_year) if product.vehicle_year else ""
        details = []
        if version:
            details.append(f"versión {version}")
        if year:
            details.append(f"año {year}")
        if details:
            return (
                f"Hola, quiero solicitar una cotización del {name} "
                f"({', '.join(details)})."
            )
        return f"Hola, quiero solicitar una cotización del {name}."

    def _get_vehicle_versions(self, product, website):
        """Return current and alternative versions of the same vehicle model."""
        domain = Domain.AND([
            website.sale_product_domain(),
            [
                ("vehicle_model_id", "=", product.vehicle_model_id.id),
                ("id", "!=", product.id),
            ],
        ])
        alternatives = self.env["product.template"].search(
            domain, order="website_sequence, id"
        )
        if not alternatives:
            return []
        templates = sorted(
            [*alternatives, product],
            key=lambda template: (template.website_sequence, template.id),
        )
        return [
            {
                "id": template.id,
                "label": self._get_vehicle_version_label(template),
                "url": template.website_url,
                "current": template.id == product.id,
            }
            for template in templates
        ]

    @staticmethod
    def _selection_value(template, field_name):
        value = template[field_name]
        if not value:
            return False
        selection = template._fields[field_name].selection
        if callable(selection):
            selection = selection(template)
        return dict(selection).get(value)

    @staticmethod
    def _format_number(value, decimals=2):
        text = f"{value:.{decimals}f}".rstrip("0").rstrip(".")
        return text or "0"

    def _get_vehicle_version_label(self, template):
        parts = []
        if template.vehicle_year:
            parts.append(str(template.vehicle_year))
        if template.vehicle_version and template.vehicle_version.strip():
            parts.append(template.vehicle_version.strip())
        return " · ".join(parts) or template.name

    def _get_vehicle_specs(self, template):
        """Structured specs of the current version, skipping unknown values."""
        specs = []
        technology = self._selection_value(template, "vehicle_technology")
        if technology:
            specs.append({
                "key": "technology",
                "label": "Tecnología",
                "value": technology,
            })
        body = (template.vehicle_body_type or "").strip()
        if not body:
            body = self._selection_value(template, "vehicle_body_style") or ""
        if body:
            specs.append({"key": "body", "label": "Carrocería", "value": body})
        if template.vehicle_power_known:
            specs.append({
                "key": "power",
                "label": "Potencia",
                "value": f"{self._format_number(template.vehicle_power_kw)} kW",
            })
        if template.vehicle_battery_known:
            specs.append({
                "key": "battery",
                "label": "Batería",
                "value": f"{self._format_number(template.vehicle_battery_kwh)} kWh",
            })
        cycle = self._selection_value(template, "vehicle_range_cycle")
        if template.vehicle_range_known and cycle:
            range_value = self._format_number(template.vehicle_range_km, decimals=1)
            specs.append({
                "key": "range",
                "label": "Autonomía eléctrica",
                "value": f"{range_value} km ({cycle})",
            })
        return specs
