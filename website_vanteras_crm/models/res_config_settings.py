# Part of website_vanteras_crm. See LICENSE file for full copyright and licensing details.

from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    # Website-dependent field: the native Website selector (website_id)
    # decides which site is read and written. No global ir.config_parameter
    # or ir.default is involved.
    vanteras_crm_form_policy = fields.Selection(
        string="Política de formularios web de CRM",
        related="website_id.vanteras_crm_form_policy",
        readonly=False,
    )
