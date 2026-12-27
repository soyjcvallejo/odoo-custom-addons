# Part of website_vanteras_catalog. See LICENSE file for full copyright and licensing details.

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError
from odoo.fields import Domain

VANTERAS_CATALOG_PRICE_ORDERS = ("list_price asc", "list_price desc")
VANTERAS_CATALOG_FALLBACK_SORT = "website_sequence asc"

VANTERAS_CATALOG_FILTER_PARAMS = (
    "vf_need",
    "vf_brand",
    "vf_year",
    "vf_tech",
    "vf_body",
    "vf_passengers",
    "vf_cycle",
    "vf_range",
)
VANTERAS_CATALOG_TECHNOLOGY_ORDER = (
    "bev",
    "hev",
    "phev",
    "erev",
    "mhev",
    "gasoline",
    "diesel",
    "hydrogen",
)
VANTERAS_CATALOG_TECHNOLOGY_LABELS = {
    "bev": "BEV",
    "hev": "HEV",
    "phev": "PHEV",
    "erev": "EREV",
    "mhev": "MHEV",
    "gasoline": "Gasolina",
    "diesel": "Diésel",
    "hydrogen": "Hidrógeno",
}
VANTERAS_CATALOG_DEFAULT_TECHNOLOGIES = "bev,hev,phev,erev"
VANTERAS_CATALOG_RANGE_BANDS = (
    ("lt200", "Menos de 200 km"),
    ("200-299", "200-299 km"),
    ("300-399", "300-399 km"),
    ("400-499", "400-499 km"),
    ("gte500", "500 km o más"),
)


def vanteras_catalog_range_band(km):
    """Return the range band key for a known electric range in km."""
    if km is None or km < 0:
        return False
    if km < 200:
        return "lt200"
    if km < 300:
        return "200-299"
    if km < 400:
        return "300-399"
    if km < 500:
        return "400-499"
    return "gte500"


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
    vanteras_catalog_filters = fields.Boolean(
        string="Vehicle shop filters",
        default=False,
        help="When enabled, /shop accepts the structured vf_* filter "
        "parameters (brand, year, technology, body style, passengers and "
        "electric range by cycle) validated against visible products of this "
        "website. Disabled by default and configured independently per "
        "website.",
    )
    vanteras_catalog_visible_technologies = fields.Char(
        string="Visible vehicle technologies",
        default=VANTERAS_CATALOG_DEFAULT_TECHNOLOGIES,
        help="Comma-separated vehicle technology keys offered by the "
        "structured filters on this website and used as the allowed list "
        "when commercial technology visibility is enabled. Keys outside the "
        "product selection or not listed here are hidden/unknown and are "
        "ignored. Default: bev,hev,phev,erev.",
    )
    vanteras_catalog_technology_visibility = fields.Boolean(
        string="Restrict shop visibility by vehicle technology",
        default=False,
        help="Explicit per-website opt-in, disabled by default. It only "
        "applies when 'Group shop by vehicle model' is also enabled and is "
        "independent of the structured shop filters switch. When active, "
        "public and portal surfaces (shop listing, direct product page, "
        "version selector, search/autocomplete, comparator and generated "
        "product sitemap) show only vehicles whose vehicle_technology is in "
        "the allowed list (vanteras_catalog_visible_technologies). Vehicles "
        "with no technology or an unknown/not allowed technology are hidden; "
        "non-vehicle products are not affected. It is a read-only visibility "
        "domain: it never changes is_published/website_published and it does "
        "not block the native internal preview for editors.",
    )
    vanteras_catalog_need_root_id = fields.Many2one(
        "product.public.category",
        string="Needs root category",
        ondelete="set null",
        domain=[("parent_id", "=", False), ("not_in_shop", "=", False)],
        help="Top-level public category whose direct children are offered "
        "as the 'Necesidad' filter on /shop when vehicle shop filters are "
        "enabled. Vehicles must be assigned manually to one or more of "
        "those child categories (Website Product Category). Leave empty to "
        "hide the needs filter. Keep the root and its children with 'Not "
        "in Shop' unchecked so vehicles categorised only there stay in "
        "the general shop listing.",
    )

    @api.constrains("vanteras_catalog_need_root_id")
    def _check_vanteras_catalog_need_root_website(self):
        for website in self:
            root = website.vanteras_catalog_need_root_id
            if root and root.website_id and root.website_id != website:
                raise ValidationError(_(
                    "La categoría raíz de necesidades debe pertenecer al "
                    "sitio seleccionado o ser compartida entre sitios."
                ))

    def _vanteras_catalog_allowed_technologies(self):
        """Return allowed technology keys in the product selection order."""
        self.ensure_one()
        raw = (
            self.vanteras_catalog_visible_technologies
            or VANTERAS_CATALOG_DEFAULT_TECHNOLOGIES
        )
        requested = {
            part.strip().lower() for part in str(raw).split(",") if part.strip()
        }
        return [
            key for key in VANTERAS_CATALOG_TECHNOLOGY_ORDER if key in requested
        ]

    def _vanteras_catalog_technology_visibility_active(self):
        """Return whether the commercial technology restriction applies."""
        self.ensure_one()
        return bool(
            self.vanteras_catalog_group_by_model
            and self.vanteras_catalog_technology_visibility
        )

    def _vanteras_catalog_technology_visibility_domain(self):
        """Return the read domain keeping only allowed-technology vehicles.

        Non-vehicle products (``vehicle_model_id`` empty) are never touched.
        A vehicle must have a known technology present in the website allowed
        list; empty or unknown technologies are excluded in restricted mode.
        """
        self.ensure_one()
        allowed = self._vanteras_catalog_allowed_technologies()
        if not allowed:
            return Domain("vehicle_model_id", "=", False)
        return Domain.OR([
            Domain("vehicle_model_id", "=", False),
            Domain("vehicle_technology", "in", allowed),
        ])

    def _vanteras_catalog_is_technology_hidden(self, product_or_template):
        """Return whether a product is hidden by technology for this request."""
        self.ensure_one()
        if not self._vanteras_catalog_technology_visibility_active():
            return False
        if self.env.user._is_internal():
            return False
        template = product_or_template
        if not template:
            return False
        if template._name == "product.product":
            template = template.product_tmpl_id
        if not template.vehicle_model_id:
            return False
        return (
            template.vehicle_technology
            not in self._vanteras_catalog_allowed_technologies()
        )

    def sale_product_domain(self):
        domain = super().sale_product_domain()
        website = self or self.env.website
        if not website or not website._vanteras_catalog_technology_visibility_active():
            return domain
        if self.env.user._is_internal():
            return domain
        return Domain.AND([
            domain,
            website._vanteras_catalog_technology_visibility_domain(),
        ])

    @api.model
    def _vanteras_catalog_selection_labels(self, field_name):
        """Return the label mapping of a product.template selection field."""
        field = self.env["product.template"]._fields[field_name]
        selection = field.selection
        if callable(selection):
            selection = selection(self.env["product.template"])
        return dict(selection)

    def _vanteras_catalog_need_categories(self):
        """Return configured root's direct children visible to the request.

        The search uses the request environment (no sudo), so the native
        category access rules and the website domain keep applying. Only the
        root id stored on this website is read: the root record itself is not
        opened, which avoids access errors when the root has no direct
        products and is only a grouping node for anonymous visitors.
        """
        self.ensure_one()
        root_id = self.vanteras_catalog_need_root_id.id
        if not root_id:
            return self.env["product.public.category"]
        return self.env["product.public.category"].with_context(
            website_id=self.id
        ).search([
            ("parent_id", "=", root_id),
            ("not_in_shop", "=", False),
            ("website_id", "in", [self.id, False]),
        ])

    def _vanteras_catalog_need_tree(self):
        """Return visible direct need options and their visible descendants.

        The direct options keep the native category order. Descendants include
        the subtree reachable through visible shared/site categories only, so
        a need option can honour ``child_of`` semantics without exposing
        categories or products of another website or hidden subtrees.
        """
        self.ensure_one()
        options = {
            category.id: category
            for category in self._vanteras_catalog_need_categories()
        }
        descendants = {option_id: {option_id} for option_id in options}
        root_id = self.vanteras_catalog_need_root_id.id
        if not root_id or not options:
            return options, descendants
        categories = self.env["product.public.category"].with_context(
            website_id=self.id
        ).search([
            ("id", "child_of", root_id),
            ("not_in_shop", "=", False),
            ("website_id", "in", [self.id, False]),
        ])
        categories.fetch(["parent_id"])
        parent_by_id = {category.id: category.parent_id.id for category in categories}
        for category in categories:
            if category.id in options:
                continue
            current = category.id
            seen = set()
            while current and current not in seen:
                seen.add(current)
                parent = parent_by_id.get(current)
                if not parent:
                    break
                if parent in descendants:
                    descendants[parent].add(category.id)
                current = parent
        return options, descendants

    def _vanteras_catalog_category_imposes_need(self, category, need_options):
        """Return whether the current category already imposes one need."""
        if not category or not need_options:
            return False
        category_path = category.parent_path or ""
        category_id = category.id if hasattr(category, "id") else int(category)
        for option_id, option in need_options.items():
            if category_id == option_id:
                return True
            option_path = option.parent_path or ""
            if option_path and category_path.startswith(option_path):
                return True
        return False

    def _vanteras_catalog_filter_template_rows(self, templates):
        """Extract the stored filter fields of visible templates in one fetch."""
        self.ensure_one()
        templates = templates.with_context(website_id=self.id)
        templates.fetch([
            "vehicle_brand_id",
            "vehicle_brand_name",
            "vehicle_year",
            "vehicle_technology",
            "vehicle_body_style",
            "vehicle_passengers",
            "vehicle_passengers_known",
            "vehicle_range_cycle",
            "vehicle_range_known",
            "vehicle_range_km",
            "public_categ_ids",
        ])
        allowed_technologies = self._vanteras_catalog_allowed_technologies()
        technology_labels = self._vanteras_catalog_selection_labels(
            "vehicle_technology"
        )
        body_labels = self._vanteras_catalog_selection_labels("vehicle_body_style")
        cycle_labels = self._vanteras_catalog_selection_labels("vehicle_range_cycle")
        rows = []
        for template in templates:
            brand_id = False
            brand_name = False
            if template.vehicle_brand_id and template.vehicle_brand_name:
                name = template.vehicle_brand_name.strip()
                if name:
                    brand_id = template.vehicle_brand_id.id
                    brand_name = name
            year = template.vehicle_year if template.vehicle_year > 0 else False
            technology = template.vehicle_technology
            if not (
                technology
                and technology in allowed_technologies
                and technology in technology_labels
            ):
                technology = False
            body = template.vehicle_body_style
            if body not in body_labels:
                body = False
            passengers = False
            if (
                template.vehicle_passengers_known
                and template.vehicle_passengers > 0
            ):
                passengers = template.vehicle_passengers
            cycle = False
            band = False
            if (
                template.vehicle_range_known
                and template.vehicle_range_cycle
                and template.vehicle_range_cycle in cycle_labels
            ):
                candidate_band = vanteras_catalog_range_band(
                    template.vehicle_range_km
                )
                if candidate_band:
                    cycle = template.vehicle_range_cycle
                    band = candidate_band
            rows.append({
                "id": template.id,
                "brand": brand_id,
                "brand_name": brand_name,
                "year": year,
                "tech": technology,
                "body": body,
                "passengers": passengers,
                "cycle": cycle,
                "band": band,
                "category_ids": frozenset(template.public_categ_ids.ids),
            })
        meta = {
            "technology_labels": technology_labels,
            "body_labels": body_labels,
            "cycle_labels": cycle_labels,
        }
        return rows, meta

    def _vanteras_catalog_options_from_rows(
        self, rows, need_options, need_descendants, meta
    ):
        """Build the visible option contract from a set of template rows."""
        brands = {}
        years = set()
        technologies = set()
        bodies = set()
        passengers = set()
        cycles = {}
        for row in rows:
            if row["brand"] and row["brand_name"]:
                brands[row["brand"]] = row["brand_name"]
            if row["year"]:
                years.add(row["year"])
            if row["tech"]:
                technologies.add(row["tech"])
            if row["body"]:
                bodies.add(row["body"])
            if row["passengers"]:
                passengers.add(row["passengers"])
            if row["cycle"] and row["band"]:
                cycles.setdefault(row["cycle"], set()).add(row["band"])
        needs = {}
        for option_id, category in need_options.items():
            if not category.name:
                continue
            descendants = need_descendants.get(option_id, {option_id})
            if any(row["category_ids"] & descendants for row in rows):
                needs[option_id] = category.name
        ordered_cycles = {}
        for cycle in meta["cycle_labels"]:
            if cycle in cycles:
                ordered_cycles[cycle] = [
                    band_key
                    for band_key, _label in VANTERAS_CATALOG_RANGE_BANDS
                    if band_key in cycles[cycle]
                ]
        return {
            "brands": dict(
                sorted(
                    brands.items(),
                    key=lambda item: (item[1].casefold(), item[0]),
                )
            ),
            "years": sorted(years, reverse=True),
            "technologies": [
                key
                for key in VANTERAS_CATALOG_TECHNOLOGY_ORDER
                if key in technologies
            ],
            "bodies": [
                key for key in meta["body_labels"] if key in bodies
            ],
            "passengers": sorted(passengers),
            "cycles": ordered_cycles,
            "needs": needs,
        }

    def _vanteras_catalog_filter_options_from_templates(self, templates):
        """Build visible filter options from an already-filtered template set.

        ``templates`` must come from the request environment (no sudo) with the
        native website, publication and saleability domain already applied.
        Unknown values are omitted and ranges only use templates whose range
        is known for the same cycle.
        """
        self.ensure_one()
        rows, meta = self._vanteras_catalog_filter_template_rows(templates)
        need_options, need_descendants = self._vanteras_catalog_need_tree()
        return self._vanteras_catalog_options_from_rows(
            rows, need_options, need_descendants, meta
        )

    @api.model
    def _vanteras_catalog_parse_filter_params(self, raw_params):
        """Parse raw vf_* values into typed keys without validating options."""
        def single(value):
            if isinstance(value, (list, tuple)):
                value = value[-1] if value else ""
            return value

        def as_int(value):
            value = single(value)
            if value in (None, False, ""):
                return False
            try:
                text = str(value).strip()
                if not text:
                    return False
                return int(text)
            except (TypeError, ValueError):
                return False

        def as_key(value):
            value = single(value)
            if value in (None, False, ""):
                return False
            return str(value).strip().lower()

        parsed = {}
        need = as_int(raw_params.get("vf_need"))
        if need:
            parsed["vf_need"] = need
        brand = as_int(raw_params.get("vf_brand"))
        if brand:
            parsed["vf_brand"] = brand
        year = as_int(raw_params.get("vf_year"))
        if year:
            parsed["vf_year"] = year
        technology = as_key(raw_params.get("vf_tech"))
        if technology:
            parsed["vf_tech"] = technology
        body = as_key(raw_params.get("vf_body"))
        if body:
            parsed["vf_body"] = body
        passengers = as_int(raw_params.get("vf_passengers"))
        if passengers:
            parsed["vf_passengers"] = passengers
        cycle = as_key(raw_params.get("vf_cycle"))
        if cycle:
            parsed["vf_cycle"] = cycle
        band = as_key(raw_params.get("vf_range"))
        if band:
            parsed["vf_range"] = band
        return parsed

    def _vanteras_catalog_filter_state_from_templates(
        self, templates, raw_params, category=None
    ):
        """Return dependent options and active params for visible templates.

        Options for each family come from the visible versions matching every
        other active selection (search, category, attributes, tags and native
        filters are already part of ``templates``). Active values that stop
        matching the other selections are dropped so ``keep()``, pagination
        and the active UI state stay consistent. No query is issued per option
        value: rows are fetched once and filtered in memory.
        """
        self.ensure_one()
        rows, meta = self._vanteras_catalog_filter_template_rows(templates)
        need_options, need_descendants = self._vanteras_catalog_need_tree()
        imposes_need = self._vanteras_catalog_category_imposes_need(
            category, need_options
        )
        candidate = self._vanteras_catalog_parse_filter_params(raw_params)
        if candidate.get("vf_range") and not candidate.get("vf_cycle"):
            candidate.pop("vf_range", None)
        if imposes_need:
            candidate.pop("vf_need", None)

        families = (
            "vf_need",
            "vf_brand",
            "vf_year",
            "vf_tech",
            "vf_body",
            "vf_passengers",
            "vf_cycle",
            "vf_range",
        )

        def row_matches(row, active, excluded=None):
            excluded = excluded or ()
            if "vf_need" not in excluded and active.get("vf_need"):
                descendants = need_descendants.get(
                    active["vf_need"], {active["vf_need"]}
                )
                if not (row["category_ids"] & descendants):
                    return False
            if (
                "vf_brand" not in excluded
                and active.get("vf_brand")
                and row["brand"] != active["vf_brand"]
            ):
                return False
            if (
                "vf_year" not in excluded
                and active.get("vf_year")
                and row["year"] != active["vf_year"]
            ):
                return False
            if (
                "vf_tech" not in excluded
                and active.get("vf_tech")
                and row["tech"] != active["vf_tech"]
            ):
                return False
            if (
                "vf_body" not in excluded
                and active.get("vf_body")
                and row["body"] != active["vf_body"]
            ):
                return False
            if (
                "vf_passengers" not in excluded
                and active.get("vf_passengers")
                and row["passengers"] != active["vf_passengers"]
            ):
                return False
            if "vf_cycle" not in excluded and active.get("vf_cycle"):
                if row["cycle"] != active["vf_cycle"]:
                    return False
            if "vf_range" not in excluded and active.get("vf_range"):
                if not active.get("vf_cycle"):
                    return False
                if (
                    row["cycle"] != active["vf_cycle"]
                    or row["band"] != active["vf_range"]
                ):
                    return False
            return True

        def excluded_for(param):
            if param == "vf_cycle":
                return {"vf_cycle", "vf_range"}
            return {param}

        def options_for(active_state, param):
            excluded = excluded_for(param)
            subset = [
                row
                for row in rows
                if row_matches(row, active_state, excluded)
            ]
            options = self._vanteras_catalog_options_from_rows(
                subset, need_options, need_descendants, meta
            )
            if imposes_need:
                options["needs"] = {}
            return options

        def value_is_valid(param, value, active_state, options):
            if param == "vf_need":
                return value in options["needs"]
            if param == "vf_brand":
                return value in options["brands"]
            if param == "vf_year":
                return value in options["years"]
            if param == "vf_tech":
                return value in options["technologies"]
            if param == "vf_body":
                return value in options["bodies"]
            if param == "vf_passengers":
                return value in options["passengers"]
            if param == "vf_cycle":
                return value in options["cycles"]
            if param == "vf_range":
                cycle = active_state.get("vf_cycle")
                return bool(
                    cycle and value in options["cycles"].get(cycle, [])
                )
            return False

        # Validate in family order against the already-accepted selections and
        # the request context (search/category/attributes/tags/native filters).
        # Later incompatible manual values are ignored without discarding valid
        # earlier selections; cycle is validated before its linked range.
        active = {}
        for param in families:
            if param == "vf_need" and imposes_need:
                continue
            value = candidate.get(param)
            if not value:
                continue
            options = options_for(active, param)
            if value_is_valid(param, value, active, options):
                active[param] = value

        final_options = {}
        for param in families:
            if param == "vf_range":
                continue
            options = options_for(active, param)
            key = {
                "vf_need": "needs",
                "vf_brand": "brands",
                "vf_year": "years",
                "vf_tech": "technologies",
                "vf_body": "bodies",
                "vf_passengers": "passengers",
                "vf_cycle": "cycles",
            }[param]
            final_options[key] = options[key]
        return final_options, active

    @api.model
    def _vanteras_catalog_validate_filter_params(self, raw_params, options):
        """Validate raw vf_* values against options visible to the request.

        Missing, malformed, unknown or non-visible values are ignored. The
        electric range band is only accepted for a valid cycle present in the
        same request.
        """
        parsed = self._vanteras_catalog_parse_filter_params(raw_params)
        active = {}
        need = parsed.get("vf_need")
        if need and need in options["needs"]:
            active["vf_need"] = need
        brand = parsed.get("vf_brand")
        if brand and brand in options["brands"]:
            active["vf_brand"] = brand
        year = parsed.get("vf_year")
        if year and year in options["years"]:
            active["vf_year"] = year
        technology = parsed.get("vf_tech")
        if technology and technology in options["technologies"]:
            active["vf_tech"] = technology
        body = parsed.get("vf_body")
        if body and body in options["bodies"]:
            active["vf_body"] = body
        passengers = parsed.get("vf_passengers")
        if passengers and passengers in options["passengers"]:
            active["vf_passengers"] = passengers
        cycle = parsed.get("vf_cycle")
        if cycle and cycle in options["cycles"]:
            active["vf_cycle"] = cycle
            band = parsed.get("vf_range")
            if band and band in options["cycles"][cycle]:
                active["vf_range"] = band
        return active

    def _vanteras_catalog_filter_domain(self, active_params):
        """Return the AND domain for validated filter parameters."""
        domains = []
        if active_params.get("vf_need"):
            need_id = active_params["vf_need"]
            _need_options, need_descendants = self._vanteras_catalog_need_tree()
            need_ids = sorted(need_descendants.get(need_id, {need_id}))
            domains.append(Domain("public_categ_ids", "in", need_ids))
        if active_params.get("vf_brand"):
            domains.append(
                Domain("vehicle_brand_id", "=", active_params["vf_brand"])
            )
        if active_params.get("vf_year"):
            domains.append(Domain("vehicle_year", "=", active_params["vf_year"]))
        if active_params.get("vf_tech"):
            domains.append(
                Domain("vehicle_technology", "=", active_params["vf_tech"])
            )
        if active_params.get("vf_body"):
            domains.append(
                Domain("vehicle_body_style", "=", active_params["vf_body"])
            )
        if active_params.get("vf_passengers"):
            domains.append(Domain("vehicle_passengers_known", "=", True))
            domains.append(
                Domain(
                    "vehicle_passengers",
                    "=",
                    active_params["vf_passengers"],
                )
            )
        if active_params.get("vf_cycle"):
            domains.append(
                Domain(
                    "vehicle_range_cycle",
                    "=",
                    active_params["vf_cycle"],
                )
            )
            domains.append(Domain("vehicle_range_known", "=", True))
            band = active_params.get("vf_range")
            if band == "lt200":
                domains.append(Domain("vehicle_range_km", ">=", 0))
                domains.append(Domain("vehicle_range_km", "<", 200))
            elif band == "200-299":
                domains.append(Domain("vehicle_range_km", ">=", 200))
                domains.append(Domain("vehicle_range_km", "<", 300))
            elif band == "300-399":
                domains.append(Domain("vehicle_range_km", ">=", 300))
                domains.append(Domain("vehicle_range_km", "<", 400))
            elif band == "400-499":
                domains.append(Domain("vehicle_range_km", ">=", 400))
                domains.append(Domain("vehicle_range_km", "<", 500))
            elif band == "gte500":
                domains.append(Domain("vehicle_range_km", ">=", 500))
        return Domain.AND(domains) if domains else Domain.TRUE

    @api.model
    def _vanteras_catalog_filter_sections(self, options, active_params):
        """Return the section/option contract consumed by the QWeb views.

        Empty sections are omitted so the interface never renders a filter
        without visible options. Labels are presented in Spanish while the
        option values keep the ``vf_*`` contract keys.
        """
        technology_labels = VANTERAS_CATALOG_TECHNOLOGY_LABELS
        body_labels = {
            "sedan": "Sedán",
            "hatchback": "Hatchback",
            "suv": "SUV",
            "pickup": "Pickup",
            "van": "Van",
            "coupe": "Coupé",
            "convertible": "Convertible",
            "wagon": "Familiar",
            "other": "Otro",
        }
        cycle_labels = {
            "wltp": "WLTP",
            "nedc": "NEDC",
            "cltc": "CLTC",
            "epa": "EPA",
            "other": "Otro",
        }
        range_labels = dict(VANTERAS_CATALOG_RANGE_BANDS)

        def build_options(pairs, param):
            return [
                {
                    "value": value,
                    "label": label,
                    "active": active_params.get(param) == value,
                }
                for value, label in pairs
            ]

        def build_section(key, param, label, all_label, pairs, **extra):
            options_list = build_options(pairs, param)
            if not options_list:
                return None
            section = {
                "key": key,
                "param": param,
                "label": label,
                "all_label": all_label,
                "has_active": any(
                    option["active"] for option in options_list
                ),
                "options": options_list,
            }
            section.update(extra)
            return section

        def add_section(section):
            if section:
                sections.append(section)

        sections = []
        add_section(build_section(
            "need",
            "vf_need",
            "Necesidad",
            "Todas las necesidades",
            list(options["needs"].items()),
        ))
        add_section(build_section(
            "brand",
            "vf_brand",
            "Marca",
            "Todas las marcas",
            list(options["brands"].items()),
        ))
        add_section(build_section(
            "year",
            "vf_year",
            "Año",
            "Todos los años",
            [(year, str(year)) for year in options["years"]],
        ))
        add_section(build_section(
            "technology",
            "vf_tech",
            "Tecnología",
            "Todas las tecnologías",
            [
                (key, technology_labels.get(key, key))
                for key in options["technologies"]
            ],
        ))
        add_section(build_section(
            "body",
            "vf_body",
            "Carrocería",
            "Todas las carrocerías",
            [(key, body_labels.get(key, key)) for key in options["bodies"]],
        ))
        add_section(build_section(
            "passengers",
            "vf_passengers",
            "Pasajeros",
            "Todos los pasajeros",
            [
                (
                    value,
                    f"{value} pasajero" if value == 1 else f"{value} pasajeros",
                )
                for value in options["passengers"]
            ],
        ))
        add_section(build_section(
            "cycle",
            "vf_cycle",
            "Ciclo de autonomía",
            "Todos los ciclos",
            [(key, cycle_labels.get(key, key)) for key in options["cycles"]],
        ))
        active_cycle = active_params.get("vf_cycle")
        if active_cycle and active_cycle in options["cycles"]:
            add_section(build_section(
                "range",
                "vf_range",
                "Autonomía eléctrica",
                "Cualquier autonomía",
                [
                    (band, range_labels.get(band, band))
                    for band in options["cycles"][active_cycle]
                ],
                cycle=active_cycle,
            ))
        return {
            "enabled": True,
            "active": dict(active_params),
            "has_active": bool(active_params),
            "has_visible_sections": bool(sections),
            "sections": sections,
        }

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
