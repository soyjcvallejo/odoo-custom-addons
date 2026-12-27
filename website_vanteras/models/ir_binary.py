# Part of website_vanteras. See LICENSE file for full copyright and licensing details.

from odoo import models
from odoo.exceptions import UserError


class IrBinary(models.AbstractModel):
    _inherit = "ir.binary"

    def _record_to_stream(self, record, field_name):
        """Bloquea el servicio del vídeo por la ruta genérica de adjuntos.

        El campo solo se sirve por la ruta propia del sitio actual, que
        comprueba el Host y acota el adjunto exacto del campo. La URL genérica
        /web/content o /web/image no debe exponerlo ni siquiera a un
        administrador.
        """
        if record._name == "website" and field_name == "vanteras_hero_video":
            raise UserError(
                "El vídeo de portada se sirve solo por /vanteras/hero-video."
            )
        return super()._record_to_stream(record, field_name)
