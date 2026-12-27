# Part of product_vehicle. See LICENSE file for full copyright and licensing details.

from odoo import api, fields, models


class ProductVehicleModel(models.Model):
    _name = "product.vehicle.model"
    _description = "Vehicle Model"
    _order = "brand_id, name, id"
    _rec_names_search = ["name", "brand_id.name"]

    name = fields.Char(required=True, index=True)
    brand_id = fields.Many2one(
        comodel_name="product.vehicle.brand",
        string="Brand",
        required=True,
        ondelete="restrict",
        index=True,
    )
    active = fields.Boolean(default=True)

    _brand_name_uniq = models.Constraint(
        "unique(brand_id, name)",
        "The vehicle model name must be unique per brand.",
    )

    @api.depends("name", "brand_id", "brand_id.name")
    def _compute_display_name(self):
        for model in self:
            if model.brand_id:
                model.display_name = f"{model.brand_id.name} {model.name}"
            else:
                model.display_name = model.name
