# Part of website_vanteras. See LICENSE file for full copyright and licensing details.

from odoo import http
from odoo.http import request


class VanterasHeroVideo(http.Controller):
    """Sirve únicamente el vídeo de portada del sitio actual (Host)."""

    def _vanteras_current_website(self):
        website = request.env.website
        if website:
            return website
        website_id = (
            request.env.context.get("host_id")
            or request.env.context.get("website_id")
        )
        if website_id:
            return request.env["website"].browse(website_id)
        return request.env["website"].search([], limit=1)

    @http.route(
        "/vanteras/hero-video",
        type="http",
        auth="public",
        readonly=True,
        website=True,
        sitemap=False,
    )
    def vanteras_hero_video(self, **kwargs):
        website = self._vanteras_current_website()
        if not website:
            raise request.not_found()
        attachment = website._vanteras_hero_video_attachment()
        if not attachment:
            raise request.not_found()
        # Stream del adjunto exacto (filestore/Range) sin leer el campo
        # binario ni materializar los bytes completos en cada petición.
        stream = request.env["ir.binary"]._get_stream_from(
            attachment,
            "raw",
            filename="vanteras-hero-video.mp4",
            mimetype="video/mp4",
        )
        return stream.get_response(as_attachment=False)
