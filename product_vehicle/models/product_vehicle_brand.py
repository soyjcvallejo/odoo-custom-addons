# Part of product_vehicle. See LICENSE file for full copyright and licensing details.

from odoo import fields, models


class ProductVehicleBrand(models.Model):
    _name = "product.vehicle.brand"
    _description = "Vehicle Brand"
    _order = "name, id"

    name = fields.Char(required=True, index=True)
    active = fields.Boolean(default=True)
    model_ids = fields.One2many(
        comodel_name="product.vehicle.model",
        inverse_name="brand_id",
        string="Models",
    )

    _name_uniq = models.Constraint(
        "unique(name)",
        "The vehicle brand name must be unique.",
    )
