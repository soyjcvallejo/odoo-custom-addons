# Part of website_vanteras_crm. See LICENSE file for full copyright and licensing details.

from odoo import _
from odoo.exceptions import UserError
from odoo.http import request

from odoo.addons.website_crm.controllers.website_form import (
    WebsiteForm as WebsiteCrmForm,
)

CRM_FORM_BLOCKED_MESSAGE = (
    "La recepción de consultas por formulario web no está disponible. "
    "Escríbenos por WhatsApp."
)


class WebsiteForm(WebsiteCrmForm):
    def _handle_website_form(self, model_name, **kwargs):
        website = request.env.website
        if (
            model_name == "crm.lead"
            and website
            and not website._vanteras_crm_form_allowed()
        ):
            raise UserError(_(CRM_FORM_BLOCKED_MESSAGE))
        return super()._handle_website_form(model_name, **kwargs)
