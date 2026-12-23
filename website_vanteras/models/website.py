# Part of website_vanteras. See LICENSE file for full copyright and licensing details.

from odoo import fields, models


class Website(models.Model):
    _inherit = "website"

    vanteras_hero_image = fields.Binary(
        string="Vanteras hero image",
        attachment=True,
        help="Fotografía de fondo de la portada /vanteras. Se sirve por /web/image "
        "y se muestra en lugar del marcador de posición cuando está definida.",
    )
    vanteras_hero_image_alt = fields.Char(
        string="Vanteras hero image alt text",
        translate=True,
        help="Texto alternativo de la fotografía de portada. Si está vacío se usa "
        "una etiqueta genérica editable en la página.",
    )
