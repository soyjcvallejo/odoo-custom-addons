# Part of product_vehicle. See LICENSE file for full copyright and licensing details.

from odoo import fields, models

VEHICLE_BODY_STYLES = [
    ("sedan", "Sedan"),
    ("hatchback", "Hatchback"),
    ("suv", "SUV"),
    ("pickup", "Pickup"),
    ("van", "Van"),
    ("coupe", "Coupe"),
    ("convertible", "Convertible"),
    ("wagon", "Wagon"),
    ("other", "Other"),
]


class ProductTemplate(models.Model):
    _inherit = "product.template"

    vehicle_model_id = fields.Many2one(
        comodel_name="product.vehicle.model",
        string="Vehicle Model",
        ondelete="restrict",
        index=True,
    )
    vehicle_brand_id = fields.Many2one(
        comodel_name="product.vehicle.brand",
        string="Vehicle Brand",
        related="vehicle_model_id.brand_id",
        store=True,
        index=True,
        readonly=True,
    )
    vehicle_brand_name = fields.Char(
        string="Commercial Brand Name",
        related="vehicle_model_id.brand_id.name",
        store=True,
        readonly=True,
        help="Public commercial brand label stored from the vehicle model. "
        "It can be read without access to the brand taxonomy.",
    )
    vehicle_year = fields.Integer(string="Vehicle Year")
    vehicle_version = fields.Char(string="Commercial Version")
    vehicle_technology = fields.Selection(
        selection=[
            ("bev", "BEV"),
            ("hev", "HEV"),
            ("phev", "PHEV"),
            ("erev", "EREV"),
            ("mhev", "MHEV"),
            ("gasoline", "Gasoline"),
            ("diesel", "Diesel"),
            ("hydrogen", "Hydrogen"),
        ],
        string="Technology",
    )
    vehicle_body_type = fields.Char(
        string="Body Type",
        help="Original body type label as received from the source.",
    )
    vehicle_body_style = fields.Selection(
        selection=VEHICLE_BODY_STYLES,
        string="Normalized Body Style",
        help="Normalized body style for filtering; keep the original label in Body Type.",
    )
    vehicle_battery_kwh = fields.Float(
        string="Battery Capacity (kWh)",
        digits=(16, 2),
    )
    vehicle_battery_known = fields.Boolean(
        string="Battery Capacity Known",
    )
    vehicle_power_kw = fields.Float(
        string="Power (kW)",
        digits=(16, 2),
    )
    vehicle_power_known = fields.Boolean(
        string="Power Known",
    )
    vehicle_range_km = fields.Float(
        string="Electric Range (km)",
        digits=(16, 1),
    )
    vehicle_range_known = fields.Boolean(
        string="Electric Range Known",
    )
    vehicle_range_cycle = fields.Selection(
        selection=[
            ("wltp", "WLTP"),
            ("nedc", "NEDC"),
            ("cltc", "CLTC"),
            ("epa", "EPA"),
            ("other", "Other"),
        ],
        string="Range Cycle",
    )
    vehicle_range_source = fields.Char(
        string="Range Technical Source",
        groups="base.group_user",
    )
    vehicle_passengers = fields.Integer(
        string="Passengers",
        help="Declared passenger capacity. Unknown values stay empty and "
        "are never inferred.",
    )
    vehicle_passengers_known = fields.Boolean(
        string="Passengers Known",
        help="Set only when the passenger capacity is confirmed by the "
        "source as a positive integer. Leave it unset when the capacity is "
        "unknown.",
    )

    _vehicle_passengers_positive = models.Constraint(
        "CHECK(NOT vehicle_passengers_known OR "
        "(vehicle_passengers IS NOT NULL AND vehicle_passengers > 0))",
        "When the passenger capacity is marked as known, it must be a "
        "positive integer.",
    )
