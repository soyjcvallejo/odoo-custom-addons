# Part of website_vanteras_catalog. See LICENSE file for full copyright and licensing details.

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

from .website import (
    VANTERAS_CATALOG_TECHNOLOGY_LABELS,
    VANTERAS_CATALOG_TECHNOLOGY_ORDER,
)

VANTERAS_CATALOG_TECHNOLOGY_FIELDS = tuple(
    (key, f"vanteras_catalog_tech_{key}")
    for key in VANTERAS_CATALOG_TECHNOLOGY_ORDER
)


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    # Website-dependent fields. They are writable related fields, so the
    # native Website selector (``website_id``) decides which website is read
    # and written; no global ir.config_parameter or ir.default is involved.
    vanteras_catalog_group_by_model = fields.Boolean(
        string="Agrupar /shop por modelo de vehículo",
        related="website_id.vanteras_catalog_group_by_model",
        readonly=False,
    )
    vanteras_catalog_filters = fields.Boolean(
        string="Filtros estructurados del catálogo",
        related="website_id.vanteras_catalog_filters",
        readonly=False,
    )
    vanteras_catalog_technology_visibility = fields.Boolean(
        string="Restringir visibilidad por tecnología",
        related="website_id.vanteras_catalog_technology_visibility",
        readonly=False,
    )
    vanteras_catalog_need_root_id = fields.Many2one(
        string="Categoría raíz de necesidades",
        related="website_id.vanteras_catalog_need_root_id",
        readonly=False,
        domain=[("parent_id", "=", False), ("not_in_shop", "=", False)],
    )

    # One checkbox per allowed technology instead of exposing the CSV Char.
    # The inverse always writes the existing website Char in canonical order,
    # so the website/filter contract does not change.
    #
    # Every checkbox has its own compute method on purpose: in a partial
    # write (only the toggled checkbox in vals), Odoo protects every field
    # computed by the same method. A shared compute would make the other
    # checkboxes read as False while the inverse rebuilds the CSV, silently
    # dropping the current selection. They share one inverse so that, when
    # several checkboxes are written at once, Odoo caches all written values
    # before the inverse runs; non-written checkboxes are computed from the
    # selected website.
    vanteras_catalog_tech_bev = fields.Boolean(
        string="BEV",
        compute="_compute_vanteras_catalog_tech_bev",
        inverse="_inverse_vanteras_catalog_visible_technologies",
    )
    vanteras_catalog_tech_hev = fields.Boolean(
        string="HEV",
        compute="_compute_vanteras_catalog_tech_hev",
        inverse="_inverse_vanteras_catalog_visible_technologies",
    )
    vanteras_catalog_tech_phev = fields.Boolean(
        string="PHEV",
        compute="_compute_vanteras_catalog_tech_phev",
        inverse="_inverse_vanteras_catalog_visible_technologies",
    )
    vanteras_catalog_tech_erev = fields.Boolean(
        string="EREV",
        compute="_compute_vanteras_catalog_tech_erev",
        inverse="_inverse_vanteras_catalog_visible_technologies",
    )
    vanteras_catalog_tech_mhev = fields.Boolean(
        string="MHEV",
        compute="_compute_vanteras_catalog_tech_mhev",
        inverse="_inverse_vanteras_catalog_visible_technologies",
    )
    vanteras_catalog_tech_gasoline = fields.Boolean(
        string="Gasolina",
        compute="_compute_vanteras_catalog_tech_gasoline",
        inverse="_inverse_vanteras_catalog_visible_technologies",
    )
    vanteras_catalog_tech_diesel = fields.Boolean(
        string="Diésel",
        compute="_compute_vanteras_catalog_tech_diesel",
        inverse="_inverse_vanteras_catalog_visible_technologies",
    )
    vanteras_catalog_tech_hydrogen = fields.Boolean(
        string="Hidrógeno",
        compute="_compute_vanteras_catalog_tech_hydrogen",
        inverse="_inverse_vanteras_catalog_visible_technologies",
    )

    def _vanteras_catalog_tech_is_allowed(self, key):
        self.ensure_one()
        website = self.website_id
        return bool(
            website and key in website._vanteras_catalog_allowed_technologies()
        )

    @api.depends("website_id.vanteras_catalog_visible_technologies")
    def _compute_vanteras_catalog_tech_bev(self):
        for config in self:
            config.vanteras_catalog_tech_bev = (
                config._vanteras_catalog_tech_is_allowed("bev")
            )

    @api.depends("website_id.vanteras_catalog_visible_technologies")
    def _compute_vanteras_catalog_tech_hev(self):
        for config in self:
            config.vanteras_catalog_tech_hev = (
                config._vanteras_catalog_tech_is_allowed("hev")
            )

    @api.depends("website_id.vanteras_catalog_visible_technologies")
    def _compute_vanteras_catalog_tech_phev(self):
        for config in self:
            config.vanteras_catalog_tech_phev = (
                config._vanteras_catalog_tech_is_allowed("phev")
            )

    @api.depends("website_id.vanteras_catalog_visible_technologies")
    def _compute_vanteras_catalog_tech_erev(self):
        for config in self:
            config.vanteras_catalog_tech_erev = (
                config._vanteras_catalog_tech_is_allowed("erev")
            )

    @api.depends("website_id.vanteras_catalog_visible_technologies")
    def _compute_vanteras_catalog_tech_mhev(self):
        for config in self:
            config.vanteras_catalog_tech_mhev = (
                config._vanteras_catalog_tech_is_allowed("mhev")
            )

    @api.depends("website_id.vanteras_catalog_visible_technologies")
    def _compute_vanteras_catalog_tech_gasoline(self):
        for config in self:
            config.vanteras_catalog_tech_gasoline = (
                config._vanteras_catalog_tech_is_allowed("gasoline")
            )

    @api.depends("website_id.vanteras_catalog_visible_technologies")
    def _compute_vanteras_catalog_tech_diesel(self):
        for config in self:
            config.vanteras_catalog_tech_diesel = (
                config._vanteras_catalog_tech_is_allowed("diesel")
            )

    @api.depends("website_id.vanteras_catalog_visible_technologies")
    def _compute_vanteras_catalog_tech_hydrogen(self):
        for config in self:
            config.vanteras_catalog_tech_hydrogen = (
                config._vanteras_catalog_tech_is_allowed("hydrogen")
            )

    def _inverse_vanteras_catalog_visible_technologies(self):
        for config in self:
            website = config.website_id
            if not website:
                continue
            selected = {
                key
                for key, field_name in VANTERAS_CATALOG_TECHNOLOGY_FIELDS
                if config[field_name]
            }
            current = set(website._vanteras_catalog_allowed_technologies())
            if selected == current:
                # Keep the stored representation untouched when the effective
                # selection does not change (including the empty default).
                continue
            if not selected:
                raise ValidationError(_(
                    "Seleccione al menos una tecnología visible. Si no se "
                    "selecciona ninguna, el catálogo aplica el valor "
                    "predeterminado (BEV, HEV, PHEV, EREV)."
                ))
            website.vanteras_catalog_visible_technologies = ",".join(
                key
                for key, _field_name in VANTERAS_CATALOG_TECHNOLOGY_FIELDS
                if key in selected
            )
