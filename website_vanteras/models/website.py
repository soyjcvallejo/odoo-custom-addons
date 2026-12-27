# Part of website_vanteras. See LICENSE file for full copyright and licensing details.

import base64
import io
import struct

from odoo import api, fields, models
from odoo.exceptions import ValidationError
from odoo.tools.binary import BinaryValue

# Límite de tamaño del vídeo de portada. Se comprueba antes de materializar
# bytes desde base64 o desde un valor binario grande.
HERO_VIDEO_MAX_SIZE = 25 * 1024 * 1024

_ALLOWED_MP4_BRANDS = {
    b"isom", b"iso2", b"mp41", b"mp42", b"avc1", b"dash",
    b"M4V ", b"MSNV", b"ndas", b"f4v ",
}
_FORBIDDEN_MP4_BRANDS = {
    b"avif", b"avis", b"heic", b"heix", b"mif1", b"msf1",
    b"M4A ", b"M4B ", b"M4P ", b"qt  ",
}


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
    vanteras_hero_video = fields.Binary(
        string="Vanteras hero video",
        attachment=True,
        groups="base.group_system",
        help="Vídeo de fondo opcional de la portada /vanteras, por sitio. Solo "
        "el administrador puede leerlo o modificarlo; se sirve únicamente por "
        "la ruta propia del sitio actual /vanteras/hero-video. Formato MP4 "
        "con pista de vídeo, sin audio, en bucle y con faststart. Si falta o "
        "falla, la fotografía de portada queda como respaldo.",
    )
    vanteras_hero_video_available = fields.Boolean(
        string="Vanteras hero video available",
        compute="_compute_vanteras_hero_video_available",
        help="Indica si el sitio actual tiene vídeo de portada configurado.",
    )

    @api.depends("write_date")
    def _compute_vanteras_hero_video_available(self):
        for website in self:
            website.vanteras_hero_video_available = bool(
                website._vanteras_hero_video_attachment()
            )

    def _vanteras_hero_video_attachment(self):
        """Adjunto del campo del sitio actual, solo para lectura acotada.

        La búsqueda se hace con privilegios de lectura para que la portada
        pública pueda saber si hay vídeo sin exponer el campo binario a otros
        usuarios. Solo se devuelve el adjunto exacto del campo de este sitio;
        no se usa para escrituras.
        """
        self.ensure_one()
        return self.env["ir.attachment"].sudo().search(
            [
                ("res_model", "=", "website"),
                ("res_id", "=", self.id),
                ("res_field", "=", "vanteras_hero_video"),
                ("type", "=", "binary"),
            ],
            order="id desc",
            limit=1,
        )

    # ------------------------------------------------------------------
    # Validación de formato MP4 y límite de tamaño
    # ------------------------------------------------------------------
    @api.model
    def _vanteras_hero_video_value_size(self, value):
        """Tamaño estimado sin materializar bytes de valores grandes."""
        if isinstance(value, BinaryValue):
            return value.size
        if isinstance(value, str):
            # Cota superior del tamaño decodificado, sin llamar a b64decode.
            return ((len(value) + 3) // 4) * 3
        if isinstance(value, (bytes, bytearray, memoryview)):
            return len(value)
        raise ValidationError("El vídeo de portada debe ser un archivo MP4.")

    @api.model
    def _vanteras_read_mp4_box_header(self, stream, pos, end):
        stream.seek(pos)
        header = stream.read(8)
        if len(header) != 8:
            raise ValidationError("El vídeo de portada no es un MP4 válido.")
        box_size, box_type = struct.unpack(">I4s", header)
        header_len = 8
        if box_size == 1:
            extended = stream.read(8)
            if len(extended) != 8:
                raise ValidationError("El vídeo de portada no es un MP4 válido.")
            box_size = struct.unpack(">Q", extended)[0]
            header_len = 16
        elif box_size == 0:
            box_size = end - pos
        if box_size < header_len or pos + box_size > end:
            raise ValidationError("El vídeo de portada no es un MP4 válido.")
        return box_type, pos + header_len, pos + box_size

    @api.model
    def _vanteras_validate_mp4_ftyp(self, stream, start, end):
        length = end - start
        if length < 8 or length > 4096:
            raise ValidationError("La cabecera ftyp del vídeo no es válida.")
        stream.seek(start)
        payload = stream.read(length)
        if len(payload) != length:
            raise ValidationError("La cabecera ftyp del vídeo no es válida.")
        major = payload[:4]
        brands = [major]
        brands.extend(
            payload[pos:pos + 4]
            for pos in range(8, length - 3, 4)
        )
        if any(brand in _FORBIDDEN_MP4_BRANDS for brand in brands):
            raise ValidationError(
                "El vídeo debe ser MP4 de vídeo; no se admiten AVIF/HEIF ni audio."
            )
        if major not in _ALLOWED_MP4_BRANDS:
            raise ValidationError(
                "Formato de vídeo no admitido: solo MP4 con pista de vídeo."
            )

    @api.model
    def _vanteras_mp4_track_has_video(self, stream, start, end):
        pos = start
        boxes = 0
        while pos + 8 <= end:
            boxes += 1
            if boxes > 64:
                raise ValidationError("El vídeo de portada tiene demasiadas cajas.")
            box_type, payload_start, box_end = self._vanteras_read_mp4_box_header(
                stream, pos, end
            )
            if box_type == b"mdia":
                media_pos = payload_start
                media_boxes = 0
                while media_pos + 8 <= box_end:
                    media_boxes += 1
                    if media_boxes > 64:
                        raise ValidationError(
                            "El vídeo de portada tiene demasiadas cajas."
                        )
                    media_type, media_start, media_end = (
                        self._vanteras_read_mp4_box_header(
                            stream, media_pos, box_end
                        )
                    )
                    if media_type == b"hdlr":
                        length = media_end - media_start
                        if length < 12:
                            raise ValidationError(
                                "La pista de vídeo del MP4 no es válida."
                            )
                        stream.seek(media_start)
                        payload = stream.read(12)
                        if len(payload) == 12 and payload[8:12] == b"vide":
                            return True
                    media_pos = media_end
            pos = box_end
        return False

    @api.model
    def _vanteras_validate_mp4(self, stream, size):
        if size <= 0:
            raise ValidationError("El vídeo de portada está vacío.")
        pos = 0
        boxes = 0
        found_ftyp = False
        found_moov = False
        has_video = False
        while pos + 8 <= size:
            boxes += 1
            if boxes > 32:
                raise ValidationError("El vídeo de portada tiene demasiadas cajas.")
            box_type, payload_start, box_end = self._vanteras_read_mp4_box_header(
                stream, pos, size
            )
            if box_type == b"ftyp":
                if found_ftyp:
                    raise ValidationError("El vídeo de portada repite la cabecera ftyp.")
                self._vanteras_validate_mp4_ftyp(stream, payload_start, box_end)
                found_ftyp = True
            elif box_type == b"moov":
                if found_moov:
                    raise ValidationError("El vídeo de portada repite la caja moov.")
                found_moov = True
                track_pos = payload_start
                tracks = 0
                while track_pos + 8 <= box_end:
                    tracks += 1
                    if tracks > 64:
                        raise ValidationError(
                            "El vídeo de portada tiene demasiadas pistas."
                        )
                    track_type, track_start, track_end = (
                        self._vanteras_read_mp4_box_header(
                            stream, track_pos, box_end
                        )
                    )
                    if track_type == b"trak" and self._vanteras_mp4_track_has_video(
                        stream, track_start, track_end
                    ):
                        has_video = True
                    track_pos = track_end
            pos = box_end
        if pos != size:
            raise ValidationError("El vídeo de portada no es un MP4 válido.")
        if not (found_ftyp and found_moov and has_video):
            raise ValidationError(
                "El vídeo de portada debe ser MP4 con cabecera ftyp y pista de vídeo."
            )

    @api.model
    def _vanteras_validate_hero_video(self, value):
        if not value:
            return
        if isinstance(value, dict):
            if "content" not in value:
                # Cambio solo de nombre: no hay contenido binario nuevo.
                return
            value = value["content"]
        size = self._vanteras_hero_video_value_size(value)
        if size > HERO_VIDEO_MAX_SIZE:
            raise ValidationError(
                "El vídeo de portada supera el tamaño máximo permitido (%s MB)."
                % (HERO_VIDEO_MAX_SIZE // (1024 * 1024))
            )
        if isinstance(value, str):
            try:
                data = base64.b64decode(value, validate=True)
            except Exception as exc:
                raise ValidationError(
                    "El contenido del vídeo de portada no es base64 válido."
                ) from exc
            if len(data) > HERO_VIDEO_MAX_SIZE:
                raise ValidationError("El vídeo de portada supera el tamaño máximo.")
            self._vanteras_validate_mp4(io.BytesIO(data), len(data))
            return
        if isinstance(value, BinaryValue):
            stream = value.open()
            size = value.size
        else:
            data = bytes(value)
            stream = io.BytesIO(data)
            size = len(data)
        try:
            self._vanteras_validate_mp4(stream, size)
        finally:
            stream.close()

    def _vanteras_sync_hero_video_mimetype(self):
        """Fija el Content-Type del adjunto del campo sin elevar permisos.

        Solo el administrador puede escribir el campo, así que la búsqueda y
        la escritura del mimetype se hacen con el entorno actual, sin sudo.
        """
        Attachment = self.env["ir.attachment"]
        for website in self:
            attachment = Attachment.search(
                [
                    ("res_model", "=", "website"),
                    ("res_id", "=", website.id),
                    ("res_field", "=", "vanteras_hero_video"),
                ],
                order="id desc",
                limit=1,
            )
            if not attachment:
                continue
            if attachment.mimetype != "video/mp4":
                attachment.write({"mimetype": "video/mp4"})

    def write(self, vals):
        if "vanteras_hero_video" in vals:
            self.check_field_access(self._fields["vanteras_hero_video"], "write")
            self._vanteras_validate_hero_video(vals["vanteras_hero_video"])
        res = super().write(vals)
        if "vanteras_hero_video" in vals:
            self._vanteras_sync_hero_video_mimetype()
            self.invalidate_model(["vanteras_hero_video_available"])
        return res

    @api.model_create_multi
    def create(self, vals_list):
        field = self._fields["vanteras_hero_video"]
        for vals in vals_list:
            if "vanteras_hero_video" in vals:
                self.check_field_access(field, "write")
                self._vanteras_validate_hero_video(vals["vanteras_hero_video"])
        records = super().create(vals_list)
        if any("vanteras_hero_video" in vals for vals in vals_list):
            records._vanteras_sync_hero_video_mimetype()
            records.invalidate_model(["vanteras_hero_video_available"])
        return records
