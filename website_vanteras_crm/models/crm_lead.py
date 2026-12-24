# Part of website_vanteras_crm. See LICENSE file for full copyright and licensing details.
import re

from odoo import _, models
from odoo.exceptions import UserError
from odoo.tools import email_normalize, html2plaintext

ASESORIA_SUBJECT = "Solicitud de asesoría web"


class CrmLead(models.Model):
    _inherit = "crm.lead"

    def website_form_input_filter(self, request, values):
        """Valida solo el formulario de /asesoria, identificado por su asunto fijo.

        No se crea una ruta nueva: se reutiliza el flujo nativo de website_crm.
        El equipo y el responsable se dejan a los valores por defecto del sitio
        (website.crm_default_team_id / crm_default_user_id) descartando lo que
        llegue por POST, y website_crm aplica después las reglas nativas de
        tipo, medio y origen.
        """
        if values.get("name") == ASESORIA_SUBJECT:
            contact_name = (values.get("contact_name") or "").strip()
            email = (values.get("email_from") or "").strip()
            phone = (values.get("phone") or "").strip()
            description = html2plaintext(values.get("description") or "").strip()

            if not contact_name:
                raise UserError(_("Indica tu nombre para que podamos contactarte."))
            if len(contact_name) > 120:
                raise UserError(_("El nombre es demasiado largo (máximo 120 caracteres)."))
            if not email and not phone:
                raise UserError(_("Indica un correo electrónico o un teléfono; con uno de los dos podemos contactarte."))
            if email:
                if len(email) > 120 or not email_normalize(email):
                    raise UserError(_("Revisa el correo electrónico: no parece una dirección válida."))
            if phone:
                digits = re.sub(r"\D", "", phone)
                if not 7 <= len(digits) <= 15:
                    raise UserError(_("Revisa el teléfono: incluye el código de país y entre 7 y 15 dígitos."))
            if not description:
                raise UserError(_("Cuéntanos el uso y el recorrido que necesitas."))
            if len(description) > 1200:
                raise UserError(_("El uso y recorrido es demasiado largo (máximo 1200 caracteres)."))

            # La asignación sale de la configuración del sitio, no del POST.
            values.pop("team_id", None)
            values.pop("user_id", None)
        return super().website_form_input_filter(request, values)
