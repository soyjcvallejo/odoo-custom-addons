# Part of website_vanteras_crm. See LICENSE file for full copyright and licensing details.

from odoo import fields, models
from odoo.fields import Domain

VANTERAS_CRM_FORM_POLICY_NATIVE = "native"
VANTERAS_CRM_FORM_POLICY_BLOCKED = "blocked"
VANTERAS_CRM_FORM_POLICY_PUBLISHED = "published"
VANTERAS_ASESORIA_URL = "/asesoria"


class Website(models.Model):
    _inherit = "website"

    vanteras_crm_form_policy = fields.Selection(
        selection=[
            (
                VANTERAS_CRM_FORM_POLICY_NATIVE,
                "Nativo (sin restricción adicional)",
            ),
            (
                VANTERAS_CRM_FORM_POLICY_BLOCKED,
                "Bloquear formularios web de CRM",
            ),
            (
                VANTERAS_CRM_FORM_POLICY_PUBLISHED,
                "Solo con /asesoria publicada",
            ),
        ],
        string="Política de formularios web de CRM",
        default=VANTERAS_CRM_FORM_POLICY_NATIVE,
        required=True,
        help="Controla la recepción pública de crm.lead por /website/form en "
        "este sitio, sin modificar ir.model.website_form_access (global). "
        "«Nativo» conserva el comportamiento original de Odoo y no afecta a "
        "otros sitios. «Bloquear formularios web de CRM» rechaza todo envío "
        "web de crm.lead en este sitio, aunque /asesoria esté publicada. "
        "«Solo con /asesoria publicada» admite el envío únicamente si la "
        "página /asesoria es pública y está publicada en este sitio; la copia "
        "específica del sitio prevalece sobre la genérica aunque esté en "
        "borrador, inactiva, restringida por contraseña o grupos, solo para "
        "conectados o programada para el futuro, y nunca se acepta la página "
        "de otro sitio. No restringe el alta manual de leads en el backend, "
        "ni otros modelos, ni las rutas de autenticación.",
    )

    def _vanteras_asesoria_page_published(self):
        """Return whether /asesoria is publicly published for this website.

        The site-specific copy wins explicitly over the generic (website-less)
        page, even when that site copy is a draft, inactive, restricted or
        scheduled. Only a public, active and currently published page qualifies.
        The helper only returns a boolean.
        """
        self.ensure_one()
        page_model = self.env["website.page"].sudo().with_context(active_test=False)
        site_domain = (
            Domain("url", "=", VANTERAS_ASESORIA_URL)
            & Domain("website_id", "=", self.id)
        )
        generic_domain = (
            Domain("url", "=", VANTERAS_ASESORIA_URL)
            & Domain("website_id", "=", False)
        )
        page = (
            page_model.search(site_domain, order="id asc", limit=1)
            or page_model.search(generic_domain, order="id asc", limit=1)
        )
        if not page:
            return False
        return bool(
            page.active
            and page.is_published
            and page.visibility == "public"
            and not page.group_ids
            and not (page.publish_on and page.publish_on > fields.Datetime.now())
        )

    def _vanteras_crm_form_allowed(self):
        """Return whether web crm.lead submissions are allowed for this site."""
        self.ensure_one()
        policy = self.vanteras_crm_form_policy or VANTERAS_CRM_FORM_POLICY_NATIVE
        if policy == VANTERAS_CRM_FORM_POLICY_BLOCKED:
            return False
        if policy == VANTERAS_CRM_FORM_POLICY_PUBLISHED:
            return self._vanteras_asesoria_page_published()
        return True
