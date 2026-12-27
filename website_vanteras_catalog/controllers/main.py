# Part of website_vanteras_catalog. See LICENSE file for full copyright and licensing details.

from urllib.parse import urlencode

from werkzeug.exceptions import NotFound

from odoo.fields import Domain
from odoo.http import request, route

from odoo.addons.website_sale.controllers.main import WebsiteSale
from odoo.addons.website_sale.controllers.website import Website as WebsiteSaleWebsite

from ..models.website import (
    VANTERAS_CATALOG_FILTER_PARAMS,
    VANTERAS_CATALOG_TECHNOLOGY_LABELS,
    is_vanteras_catalog_price_order,
)


class WebsiteVanterasCatalogWebsite(WebsiteSaleWebsite):
    def _get_search_order(self, order):
        """Ignore monetary sorting in global search on quote-only websites."""
        website = self.env.website
        if (
            website
            and website.vanteras_catalog_group_by_model
            and is_vanteras_catalog_price_order(order)
        ):
            order = None
        return super()._get_search_order(order)

    @route()
    def autocomplete(
        self,
        search_type=None,
        term=None,
        order=None,
        offset=0,
        limit=5,
        max_nb_chars=999,
        options=None,
    ):
        """Drop internal price bounds and price sort from quote-only search."""
        website = self.env.website
        if website and website.vanteras_catalog_group_by_model:
            options = dict(options or {})
            options.pop("min_price", None)
            options.pop("max_price", None)
        return super().autocomplete(
            search_type, term, order, offset, limit, max_nb_chars, options
        )


class WebsiteSaleVanterasCatalog(WebsiteSale):
    @route()
    def product(self, product, pricelist=None, **kwargs):
        """Return 404 for hidden technologies on native direct product routes.

        The native product route does not use ``sale_product_domain()``. The
        check is done before ``super()`` so anonymous and portal requests get
        the native 404 even when the product is published and saleable. Internal
        users keep the native editor preview.
        """
        if self.env.website._vanteras_catalog_is_technology_hidden(product):
            raise NotFound()
        return super().product(product, pricelist=pricelist, **kwargs)

    def _get_search_order(self, post):
        """Ignore monetary ordering on the opt-in catalogue website."""
        website = self.env.website
        if website.vanteras_catalog_group_by_model:
            order = post.get("order") or website.shop_default_sort
            if is_vanteras_catalog_price_order(order):
                post["order"] = website._vanteras_catalog_default_sort()
        return super()._get_search_order(post)

    @route()
    def shop(
        self,
        page=0,
        category=None,
        search="",
        min_price=0.0,
        max_price=0.0,
        tags="",
        on_sale=None,
        in_stock=None,
        **post,
    ):
        """Sanitize vf_* before native keep() and pager use the post dict."""
        website = self.env.website
        self._vanteras_filter_cache = {}
        self._vanteras_current_category = None
        self._vanteras_current_tags = None
        if website.vanteras_catalog_filters:
            validated_category = self._validate_and_get_category(category)
            attribute_value_params = self._get_attribute_value_params(post)
            if not attribute_value_params:
                attribute_values = request.httprequest.args.getlist(
                    "attribute_values"
                )
                if attribute_values:
                    attribute_value_params = dict([
                        pair.split("-")
                        for pair in attribute_values
                        if pair and pair.count("-") == 1
                    ])
            attribute_value_dict = self._get_attribute_value_dict(
                attribute_value_params
            )
            tag_ids = self._vanteras_catalog_tag_ids(website, tags)
            raw_params = {
                param: post.get(param)
                for param in VANTERAS_CATALOG_FILTER_PARAMS
            }
            _options, active = self._vanteras_catalog_filter_state(
                website,
                validated_category,
                search or "",
                attribute_value_dict,
                raw_params,
                tags=tag_ids,
            )
            self._vanteras_current_category = validated_category
            self._vanteras_current_tags = tag_ids
            for param in VANTERAS_CATALOG_FILTER_PARAMS:
                if param in active:
                    post[param] = active[param]
                else:
                    post.pop(param, None)
        return super().shop(
            page=page,
            category=category,
            search=search,
            min_price=min_price,
            max_price=max_price,
            tags=tags,
            on_sale=on_sale,
            in_stock=in_stock,
            **post,
        )

    def _vanteras_catalog_tag_ids(self, website, tags):
        """Return native product.tag ids from a slug string, set or list."""
        if not tags or not website.is_view_active(
            "website_sale.filter_products_tags"
        ):
            return None
        if isinstance(tags, str):
            unslug = self.env["ir.http"]._unslug
            return {
                tag_id
                for tag in tags.split(",")
                if (tag_id := unslug(tag)[1])
            } or None
        if isinstance(tags, (set, list, tuple)):
            return {int(tag) for tag in tags if tag} or None
        return None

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
        """Drop internal list_price bounds and apply vf_* filters on opt-in."""
        website = self.env.website
        if website.vanteras_catalog_group_by_model:
            min_price = 0.0
            max_price = 0.0
        if website.vanteras_catalog_filters:
            _options, active = self._vanteras_catalog_filter_state(
                website,
                category,
                post.get("search") or "",
                attribute_value_dict,
                {
                    param: post.get(param)
                    for param in VANTERAS_CATALOG_FILTER_PARAMS
                },
                tags=self._vanteras_catalog_tag_ids(website, tags),
            )
            if active:
                filter_domain = website._vanteras_catalog_filter_domain(active)
                native_extra_domain = post.get("extra_domain")
                post["extra_domain"] = (
                    Domain.AND([native_extra_domain, filter_domain])
                    if native_extra_domain
                    else filter_domain
                )
        return super()._get_search_options(
            category=category,
            attribute_value_dict=attribute_value_dict,
            tags=tags,
            min_price=min_price,
            max_price=max_price,
            conversion_rate=conversion_rate,
            **post,
        )

    def _vanteras_catalog_filter_base_templates(
        self, website, category, search, attribute_value_dict, tags=None
    ):
        """Return visible templates used to validate filter options (no sudo)."""
        base_domain = self._get_shop_domain(
            search or "",
            category,
            attribute_value_dict or {},
            tags=tags,
        )
        if not (category or search):
            base_domain = Domain.AND([
                base_domain,
                Domain.OR([
                    Domain("public_categ_ids", "=", False),
                    Domain(
                        "public_categ_ids",
                        "any!",
                        Domain("not_in_shop", "=", False),
                    ),
                ]),
            ])
        return self.env["product.template"].search(base_domain)

    def _vanteras_catalog_filter_state(
        self, website, category, search, attribute_value_dict, raw_params,
        tags=None,
    ):
        """Compute dependent options and active params for this request."""
        cache = getattr(self, "_vanteras_filter_cache", None)
        raw_key = tuple(sorted(
            (key, str(value))
            for key, value in raw_params.items()
            if value not in (None, False, "")
        ))
        attribute_key = tuple(sorted(
            (str(key), str(value))
            for key, value in (attribute_value_dict or {}).items()
        ))
        cache_key = (
            website.id,
            category.id if category else 0,
            search or "",
            attribute_key,
            tuple(sorted(tags or ())),
            raw_key,
        )
        if cache is not None and cache_key in cache:
            return cache[cache_key]
        templates = self._vanteras_catalog_filter_base_templates(
            website, category, search, attribute_value_dict, tags=tags
        )
        options, active = website._vanteras_catalog_filter_state_from_templates(
            templates, raw_params, category=category
        )
        result = (options, active)
        if cache is not None:
            cache[cache_key] = result
        return result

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
        """Never propagate internal price bounds, price sorts or invalid vf_*."""
        website = self.env.website
        if website.vanteras_catalog_group_by_model:
            min_price = 0
            max_price = 0
            if is_vanteras_catalog_price_order(order):
                order = None
        result = super()._shop_get_query_url_kwargs(
            search,
            min_price,
            max_price,
            order=order,
            tags=tags,
            on_sale=on_sale,
            in_stock=in_stock,
            **kwargs,
        )
        if website.vanteras_catalog_filters:
            attribute_value_params = self._get_attribute_value_params(kwargs)
            if not attribute_value_params:
                attribute_value_params = request.session.get(
                    "attribute_value_params", {}
                )
            _options, active = self._vanteras_catalog_filter_state(
                website,
                getattr(self, "_vanteras_current_category", None),
                search or "",
                self._get_attribute_value_dict(attribute_value_params),
                {
                    param: kwargs.get(param)
                    for param in VANTERAS_CATALOG_FILTER_PARAMS
                },
                tags=self._vanteras_catalog_tag_ids(
                    website,
                    tags or getattr(self, "_vanteras_current_tags", None),
                ),
            )
            if active:
                result.update(active)
        return result

    def _get_shop_filter_reset_params(self):
        """Clear vf_* filters with the native reset link on opt-in websites."""
        reset_attribute_value_params, reset_filters = (
            super()._get_shop_filter_reset_params()
        )
        if self.env.website.vanteras_catalog_filters:
            reset_filters = {
                **reset_filters,
                **{param: 0 for param in VANTERAS_CATALOG_FILTER_PARAMS},
            }
        return reset_attribute_value_params, reset_filters

    def _get_additional_shop_values(self, values, **post):
        """Expose the filter section contract without rendering UI yet."""
        result = super()._get_additional_shop_values(values, **post)
        website = self.env.website
        if website.vanteras_catalog_filters:
            values_tags = values.get("tags")
            if values_tags is not None:
                tag_ids = self._vanteras_catalog_tag_ids(website, values_tags)
            else:
                tag_ids = self._vanteras_catalog_tag_ids(
                    website, post.get("tags")
                )
            options, active = self._vanteras_catalog_filter_state(
                website,
                values.get("category"),
                post.get("search") or "",
                values.get("attrib_values") or {},
                {
                    param: post.get(param)
                    for param in VANTERAS_CATALOG_FILTER_PARAMS
                },
                tags=tag_ids,
            )
            result["vanteras_shop_filters"] = (
                website._vanteras_catalog_filter_sections(options, active)
            )
        else:
            result["vanteras_shop_filters"] = {
                "enabled": False,
                "active": {},
                "has_active": False,
                "has_visible_sections": False,
                "sections": [],
            }
        return result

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
        technology_key = template.vehicle_technology
        technology = VANTERAS_CATALOG_TECHNOLOGY_LABELS.get(technology_key)
        if not technology and technology_key:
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
