# Part of website_vanteras. See LICENSE file for full copyright and licensing details.
"""Pruebas del vídeo de fondo opcional de la portada (4.2 / 4.3).

El clip reproducible es sintético y mínimo (embebido en la prueba, sin ffmpeg
ni archivos de vídeo persistentes). La validación de formatos, permisos, ruta
propia y migraciones se cubre sin depender del reproductor; las pruebas de
navegador se limitan a reproducir el clip mínimo.
"""

import base64
import contextlib
import importlib.util
import json
import os
import struct
from unittest import mock
from urllib.parse import urljoin

from lxml import html as lxml_html

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import HttpCase, TransactionCase, tagged
from odoo.tests.common import (
    ChromeBrowser,
    ChromeBrowserException,
    flushing_cursor,
    new_test_user,
)
from odoo.tools.binary import BinaryBytes, BinaryValue

from .test_website_vanteras import _JS_HARNESS, _JS_EDIT_SAVE

# Ruta propia del sitio actual: sin id de sitio ni parámetro de adjunto.
VIDEO_PATH = "/vanteras/hero-video"
# Ruta genérica que existía en 20.0.1.6.0; debe quedar bloqueada.
LEGACY_VIDEO_PATH = "/web/content/website/%s/vanteras_hero_video"
VIDEO_URL_MARKER = "/vanteras/hero-video"

# Clip MP4 H.264 de 0,6 s, 96x64, sin audio y con faststart (2.813 bytes).
# Se generó una sola vez con ffmpeg y se embebe como fixture reproducible; no
# se escribe ningún archivo de vídeo ni se requiere ffmpeg en la suite.
_TINY_MP4_B64 = """
AAAAIGZ0eXBpc29tAAACAGlzb21pc28yYXZjMW1wNDEAAAOCbW9vdgAAAGxtdmhkAAAAAAAAAAAAAAAAAAAD6AAAAlgAAQAAAQAA
AAAAAAAAAAAAAAEAAAAAAAAAAAAAAAAAAAABAAAAAAAAAAAAAAAAAABAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAgAA
Aqx0cmFrAAAAXHRraGQAAAADAAAAAAAAAAAAAAABAAAAAAAAAlgAAAAAAAAAAAAAAAAAAAAAAAEAAAAAAAAAAAAAAAAAAAABAAAA
AAAAAAAAAAAAAABAAAAAAGAAAABAAAAAAAAkZWR0cwAAABxlbHN0AAAAAAAAAAEAAAJYAAAIAAABAAAAAAIkbWRpYQAAACBtZGhk
AAAAAAAAAAAAAAAAAAAoAAAAGABVxAAAAAAALWhkbHIAAAAAAAAAAHZpZGUAAAAAAAAAAAAAAABWaWRlb0hhbmRsZXIAAAABz21p
bmYAAAAUdm1oZAAAAAEAAAAAAAAAAAAAACRkaW5mAAAAHGRyZWYAAAAAAAAAAQAAAAx1cmwgAAAAAQAAAY9zdGJsAAAAv3N0c2QA
AAAAAAAAAQAAAK9hdmMxAAAAAAAAAAEAAAAAAAAAAAAAAAAAAAAAAGAAQABIAAAASAAAAAAAAAABFUxhdmM2MC4zMS4xMDIgbGli
eDI2NAAAAAAAAAAAAAAAGP//AAAANWF2Y0MBZAAK/+EAGGdkAAqs2UYmwEQAAAMABAAAAwBQPEiWWAEABmjr48siwP34+AAAAAAQ
cGFzcAAAAAEAAAABAAAAFGJ0cnQAAAAAAABhPQAAYT0AAAAYc3R0cwAAAAAAAAABAAAABgAABAAAAAAUc3RzcwAAAAAAAAABAAAA
AQAAAEBjdHRzAAAAAAAAAAYAAAABAAAIAAAAAAEAABQAAAAAAQAACAAAAAABAAAAAAAAAAEAAAQAAAAAAQAACAAAAAAcc3RzYwAA
AAAAAAABAAAAAQAAAAYAAAABAAAALHN0c3oAAAAAAAAAAAAAAAYAAAZwAAAAaAAAACUAAAARAAAADQAAADAAAAAUc3RjbwAAAAAA
AAABAAADsgAAAGJ1ZHRhAAAAWm1ldGEAAAAAAAAAIWhkbHIAAAAAAAAAAG1kaXJhcHBsAAAAAAAAAAAAAAAALWlsc3QAAAAlqXRv
bwAAAB1kYXRhAAAAAQAAAABMYXZmNjAuMTYuMTAwAAAACGZyZWUAAAdTbWRhdAAAAq4GBf//qtxF6b3m2Ui3lizYINkj7u94MjY0
IC0gY29yZSAxNjQgcjMxMDggMzFlMTlmOSAtIEguMjY0L01QRUctNCBBVkMgY29kZWMgLSBDb3B5bGVmdCAyMDAzLTIwMjMgLSBo
dHRwOi8vd3d3LnZpZGVvbGFuLm9yZy94MjY0Lmh0bWwgLSBvcHRpb25zOiBjYWJhYz0xIHJlZj0zIGRlYmxvY2s9MTowOjAgYW5h
bHlzZT0weDM6MHgxMTMgbWU9aGV4IHN1Ym1lPTcgcHN5PTEgcHN5X3JkPTEuMDA6MC4wMCBtaXhlZF9yZWY9MSBtZV9yYW5nZT0x
NiBjaHJvbWFfbWU9MSB0cmVsbGlzPTEgOHg4ZGN0PTEgY3FtPTAgZGVhZHpvbmU9MjEsMTEgZmFzdF9wc2tpcD0xIGNocm9tYV9x
cF9vZmZzZXQ9LTIgdGhyZWFkcz0yIGxvb2thaGVhZF90aHJlYWRzPTEgc2xpY2VkX3RocmVhZHM9MCBucj0wIGRlY2ltYXRlPTEg
aW50ZXJsYWNlZD0wIGJsdXJheV9jb21wYXQ9MCBjb25zdHJhaW5lZF9pbnRyYT0wIGJmcmFtZXM9MyBiX3B5cmFtaWQ9MiBiX2Fk
YXB0PTEgYl9iaWFzPTAgZGlyZWN0PTEgd2VpZ2h0Yj0xIG9wZW5fZ29wPTAgd2VpZ2h0cD0yIGtleWludD0yNTAga2V5aW50X21p
bj0xMCBzY2VuZWN1dD00MCBpbnRyYV9yZWZyZXNoPTAgcmNfbG9va2FoZWFkPTQwIHJjPWNyZiBtYnRyZWU9MSBjcmY9MjMuMCBx
Y29tcD0wLjYwIHFwbWluPTAgcXBtYXg9NjkgcXBzdGVwPTQgaXBfcmF0aW89MS40MCBhcT0xOjEuMDAAgAAAA7pliIQAn+z+rVJR
/gtZ3ZvgTJYPPgaPT6jit6LkRk/QTRm8kHaTUzatg1BvtEkvn7ghs5r0tTiv9yJ5Ugf0AVp0U7Vt35N8tn3pzk8TpAPze4E2bJ6C
9u/rDPqH8VPRAC/txsS1jtVe5IwDqxwiHZLzR0AaAIjJtrOl3m/t5IIMuLiaxwQwtO1hy0myjm1zKnKOpn138hmDQR25fxFSx1My
fk6/C5HvSXPB/FKG5oB7PlCcf+4cJ+92t9c6AJWdbhCJ8ople73sE1U2TY6Y4CvR6x/Wl/R4NegH0rX2sf4OCn4Hdtb5xxh3zyUv
VC6wNY8XW89xnsIbGUYDjHFf1ARnogNfClgR6BzgPIAPFnyGi/KbqAztq+4EOnL4OlG7A3KicbBvJdWt/oilx58/R/ijh0lM0pH/
wUURN4zuyglnF8TyIIX/5CF7XGU8+MeR5eB7kc2mBXCK3jnSe5EoDEa6wJBUrJQUiOquW+lEEFXBRwZJmlr4hJG1wwMY6HWMkj8v
c3OSQEyGnEMcFbD3U+60j4kIKE2AWF1IDa6ojXT3ZDmbmvDooKdhVtsHbpgclG/IXAf6EW2lU73CKDWel6MozqmJkeEHCSfoHbMs
NHfHahdnHvFzBaFK6O6SzXupAJAIyxbgu/mzj63RuRQ7Nb2B6q3TKqB6YgA3nvnKufRSvJxGdpxdVnpUdvoEvQbaLGKfhnoZRJPG
a9jj6ktDhFcyaV4oyleYHRZDxFXkb9ZuGRc4nsoO7Wu5dA0ifau6X4qxAbXmpIWGdwn1F28rwlzCJjE2QUJuUsGh4IIqYFVGDkO0
a+j52BsI213lyo3DOJOzFqtzPqFYipNTkds6+Fu4w8axj6gqZV8rYCOcOHISubhUnY7RerNdpqPzeR/W0a+WHzamQAYFl91Mrdi2
LESmKa9exrQ99jxOdEqrbofYAVFhgbAht1RXW8xjR3dn6Dkh6frOnNvbUwIk2aG9vAY6wTCyV0NRA7G7SXSjU0pJjKI2tQDJzknd
1z9dp7RxLqOlopGBAO8HsP8VgVHaCLAYs2789E43KD+V9kfIwMq00nhnsJ2e+/zADC5k1KG0D2UGa0fm7Hj6ynA+wZ720mCUmYWD
YjD2VWScWWtz+RriwsPbKuehCWYdBTPw++wtzXIWTWcNFF8ELQI0fd8LjYdFFGyz0M3B05bdYshEb1eEauGSWJE7+xpA2/aw/wFz
EGxHPGoPnHc9Jvl8HaAmwvC3o6knUglsNx2g60wqcDdKE5aVkbtFzyUuGfEAAABkQZokbEV/A1AKWEnUToT5d8Lp/Qo4GEn7mYre
pAbeZ67fQKoGm1bLsJ7jL1Z8cKZO8p5eYZ7BS/FnFau1rDa8RobJGjfwzM+VwSGCRm2sa47/v/Q39PeD61oui2qJW6GtMKw8+AAA
ACFBnkJ4iv9JYYubvtn+fGNMjDadw6Po18br11k4jjgsH0EAAAANAZ5hdEd/TtF6mhnKgAAAAAkBnmNqR39Qab0AAAAsQZplSahB
aJlMCO8F8dPiXouvUX7hAjFoBNGSZq67uNRwYkbgIc36ied58WE=
"""


def _synthetic_mp4():
    """Devuelve el clip MP4 mínimo reproducible, sin ffmpeg ni archivos."""
    data = base64.b64decode(_TINY_MP4_B64)
    if not data or data[4:8] != b"ftyp":
        raise AssertionError("El fixture MP4 embebido no es válido")
    return data


def _box(kind, payload):
    return struct.pack(">I4s", len(payload) + 8, kind) + payload


def _ftyp(major=b"isom", compat=None):
    compat = compat if compat is not None else (major,)
    return _box(
        b"ftyp",
        major + struct.pack(">I", 0) + b"".join(compat),
    )


def _hdlr(handler):
    # FullBox: version/flags (4) + pre_defined (4) + handler_type (4).
    return _box(b"hdlr", b"\0" * 8 + handler + b"\0" * 12)


def _minimal_mp4(handlers=(b"vide",), major=b"isom", compat=None):
    traks = b"".join(
        _box(b"trak", _box(b"mdia", _hdlr(handler))) for handler in handlers
    )
    return _ftyp(major, compat) + _box(b"moov", traks)


_JS_VIDEO_BEHAVIOR = """
    (async () => {
        %(harness)s
        const media = await waitFor(".vnt-hero__media", () =>
            document.querySelector(".vnt-hero__media"));
        const video = media.querySelector("video.vnt-hero__video");
        const button = media.querySelector(".vnt-hero__video-toggle");
        const img = media.querySelector("img");
        if (!video || !button || !img) {
            throw new Error("Falta vídeo, botón o imagen en la portada");
        }
        if (!video.muted || !video.loop || !video.playsInline) {
            throw new Error("El vídeo debe ser muted, loop y playsinline");
        }
        if (video.preload !== "none") {
            throw new Error("preload inesperado: " + video.preload);
        }
        if (video.querySelectorAll("source").length) {
            throw new Error("No debe haber múltiples <source> (descarga doble)");
        }
        if (video.getAttribute("src")) {
            throw new Error("El src no debe ir en el HTML inicial");
        }
        const src = video.dataset.src;
        const url = new URL(src, location.href);
        if (url.origin !== location.origin ||
                url.pathname !== "/vanteras/hero-video") {
            throw new Error("Recurso de vídeo no propio del sitio: " + src);
        }
        if (media.dataset.vntVideoSrc !== src) {
            throw new Error("Fuente de vídeo duplicada o divergente");
        }
        await waitFor("vídeo cargado y reproduciendo", () =>
            video.readyState >= 2 && !video.paused, 30000);
        if (!media.classList.contains("has-video")) {
            throw new Error("La media no marca has-video al reproducir");
        }
        if (!img.complete || img.naturalWidth === 0) {
            throw new Error("La imagen de respaldo no cargó");
        }
        button.focus();
        if (document.activeElement !== button) {
            throw new Error("El botón de pausa no recibe foco");
        }
        button.click();
        await waitFor("pausa del vídeo y su etiqueta", () =>
            video.paused &&
            button.getAttribute("aria-label") === "Reproducir vídeo de fondo",
        10000);
        if (button.hasAttribute("aria-pressed")) {
            throw new Error("aria-pressed redundante en la etiqueta dinámica");
        }
        button.click();
        await waitFor("reanudación del vídeo y su etiqueta", () =>
            !video.paused &&
            button.getAttribute("aria-label") === "Pausar vídeo de fondo",
        10000);
        if (button.hasAttribute("aria-pressed")) {
            throw new Error("aria-pressed redundante en la etiqueta dinámica");
        }
        // La reproducción puede emitir varias peticiones Range de la misma
        // fuente; se verifica una única URL/ fuente, no una sola petición.
        const entries = performance.getEntriesByType("resource")
            .map((entry) => {
                try { return new URL(entry.name); } catch (error) { return null; }
            })
            .filter((entry) => entry !== null &&
                entry.origin === location.origin &&
                entry.pathname === "/vanteras/hero-video");
        const urls = new Set(entries.map((entry) => entry.pathname));
        if (urls.size !== 1) {
            throw new Error(
                "Se pidieron varias fuentes de vídeo: " +
                [...urls].join(", ")
            );
        }
        if (video.querySelectorAll("source").length !== 0 ||
                video.dataset.src !== "/vanteras/hero-video") {
            throw new Error("Fuente de vídeo no única");
        }
        video.pause();
        await sleep(600);
        console.log("test successful");
    })()
"""

_JS_VIDEO_NO_AUTOLOAD = """
    (async () => {
        const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
        const waitFor = async (label, fn, timeout = 30000) => {
            const start = Date.now();
            while (Date.now() - start < timeout) {
                const value = fn();
                if (value) {
                    return value;
                }
                await sleep(100);
            }
            throw new Error("Timeout esperando " + label);
        };
        const media = await waitFor(".vnt-hero__media", () =>
            document.querySelector(".vnt-hero__media"));
        const video = media.querySelector("video.vnt-hero__video");
        const button = media.querySelector(".vnt-hero__video-toggle");
        if (!video || !button) {
            throw new Error("Falta vídeo o botón en la portada");
        }
        await waitFor("interacción del vídeo inicializada", () =>
            !button.hidden && button.getAttribute("aria-label") === "Reproducir vídeo de fondo");
        await sleep(1200);
        if (video.getAttribute("src") || video.readyState !== 0) {
            throw new Error("El vídeo se descargó automáticamente: " + video.getAttribute("src"));
        }
        const loaded = performance.getEntriesByType("resource")
            .filter((entry) => {
                try {
                    const url = new URL(entry.name);
                    return url.origin === location.origin &&
                        url.pathname === "/vanteras/hero-video";
                } catch (error) {
                    return false;
                }
            });
        if (loaded.length) {
            throw new Error("Hubo peticiones automáticas de vídeo: " + loaded.length);
        }
        if (button.hidden || button.getAttribute("aria-label") !== "Reproducir vídeo de fondo") {
            throw new Error(
                "El botón debe ofrecer reproducción manual: hidden=" + button.hidden +
                " label=" + button.getAttribute("aria-label") +
                " paused=" + video.paused + " src=" + video.getAttribute("src")
            );
        }
        if (button.hasAttribute("aria-pressed")) {
            throw new Error("aria-pressed redundante en la etiqueta dinámica");
        }
        button.click();
        await waitFor("reproducción iniciada por la persona", () =>
            video.readyState >= 2 && !video.paused);
        video.pause();
        await sleep(600);
        console.log("test successful");
    })()
"""


_JS_VIDEO_FAILURE = """
    (async () => {
        const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
        const waitFor = async (label, fn, timeout = 20000) => {
            const start = Date.now();
            while (Date.now() - start < timeout) {
                const value = fn();
                if (value) {
                    return value;
                }
                await sleep(100);
            }
            throw new Error("Timeout esperando " + label);
        };
        const media = await waitFor(".vnt-hero__media", () =>
            document.querySelector(".vnt-hero__media"));
        const video = media.querySelector("video.vnt-hero__video");
        const button = media.querySelector(".vnt-hero__video-toggle");
        const img = media.querySelector("img");
        if (!video || !button || !img) {
            throw new Error("Falta vídeo, botón o imagen en la portada");
        }
        await waitFor("fallo de reproducción controlado", () =>
            media.classList.contains("video-failed"), 20000);
        if (!video.hidden || !button.hidden) {
            throw new Error("El vídeo o el botón deben ocultarse al fallar");
        }
        if (video.getAttribute("src")) {
            throw new Error("El vídeo fallido debe soltar su src");
        }
        if (!img.complete || img.naturalWidth === 0 ||
                getComputedStyle(img).display === "none") {
            throw new Error("La imagen de respaldo debe quedar visible");
        }
        console.log("test successful");
    })()
"""


class _HugeBinary(BinaryValue):
    """Valor binario falso que nunca debe materializarse ni abrirse."""

    opened = False

    @property
    def size(self):
        from odoo.addons.website_vanteras.models import website as website_model
        return website_model.HERO_VIDEO_MAX_SIZE + 1

    @property
    def content(self):
        raise AssertionError("No debe materializarse el contenido binario grande")

    def open(self):
        type(self).opened = True
        raise AssertionError("No debe abrirse el contenido binario grande")


@tagged("post_install", "-at_install")
class TestHeroVideoValidation(TransactionCase):
    """Permisos de administrador, validación de MP4 y límite previo de tamaño."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.page = cls.env.ref("website_vanteras.vanteras_page_record")
        cls.website = cls.page.website_id or cls.env["website"].search([], limit=1)
        cls.clip = _synthetic_mp4()

    def _without_video(self):
        self.website.write({"vanteras_hero_video": False})
        self.env.invalidate_all()

    def test_field_admin_only_optional_binary_and_form(self):
        field = self.env["website"]._fields.get("vanteras_hero_video")
        self.assertTrue(field, "Falta el campo vanteras_hero_video en website")
        self.assertEqual(field.type, "binary")
        self.assertTrue(field.attachment)
        self.assertFalse(field.required)
        self.assertEqual(field.groups, "base.group_system")
        view = self.env.ref("website_vanteras.view_website_form_vanteras")
        self.assertIn('name="vanteras_hero_video"', view.arch)
        # Independiente de si el sitio de desarrollo ya tiene vídeo persistente:
        # un sitio nuevo nace sin vídeo y sin disponibilidad pública.
        fresh = self.env["website"].create(
            {
                "name": "Sitio nuevo prueba vídeo",
                "domain": "nuevo-video.example.test",
                "company_id": (self.website.company_id or self.env.company).id,
            }
        )
        self.assertFalse(fresh.vanteras_hero_video)
        self.assertFalse(fresh.vanteras_hero_video_available)

    def test_admin_can_write_and_designer_public_cannot_read_or_write(self):
        self._without_video()
        admin = new_test_user(
            self.env,
            login="vnt_hero_admin",
            groups="base.group_user,base.group_system",
        )
        designer = new_test_user(
            self.env,
            login="vnt_hero_designer",
            groups="base.group_user,website.group_website_designer",
        )
        self.website.with_user(admin).write(
            {"vanteras_hero_video": BinaryBytes(self.clip)}
        )
        self.assertTrue(self.website.with_user(admin).vanteras_hero_video)
        self.assertTrue(self.website.with_user(admin).vanteras_hero_video_available)
        for user in (designer, self.env.ref("base.public_user")):
            with self.subTest(user=user.login):
                with self.assertRaises(AccessError):
                    self.website.with_user(user).write(
                        {"vanteras_hero_video": BinaryBytes(self.clip)}
                    )
                with self.assertRaises(AccessError):
                    self.website.with_user(user).vanteras_hero_video

    def test_generic_binary_field_stream_blocked_even_for_admin(self):
        self.website.write({"vanteras_hero_video": BinaryBytes(self.clip)})
        admin = new_test_user(
            self.env,
            login="vnt_hero_admin_stream",
            groups="base.group_user,base.group_system",
        )
        for user in (self.env.ref("base.public_user"), admin):
            with self.subTest(user=user.login):
                with self.assertRaises(UserError):
                    self.env["ir.binary"]._get_stream_from(
                        self.website.with_user(user), "vanteras_hero_video"
                    )

    def test_validation_accepts_mp4_with_video_track(self):
        self._without_video()
        self.website.write(
            {"vanteras_hero_video": BinaryBytes(_minimal_mp4((b"vide",)))}
        )
        self.assertTrue(self.website.vanteras_hero_video_available)
        self.website.write({"vanteras_hero_video": BinaryBytes(self.clip)})
        self.assertTrue(self.website.vanteras_hero_video_available)

    def test_validation_rejects_html_pdf_audio_avif_and_fake_ftyp(self):
        self._without_video()
        html_bytes = b"<html><body>no es un video</body></html>"
        pdf_bytes = b"%PDF-1.7\n1 0 obj\n<<>>\nendobj\n"
        audio_m4a = _minimal_mp4((b"soun",), major=b"M4A ", compat=(b"M4A ", b"isom"))
        audio_mp4 = _minimal_mp4((b"soun",), major=b"isom")
        avif = _minimal_mp4((b"vide",), major=b"avif", compat=(b"avif", b"mif1"))
        # ftyp válido seguido de basura: no hay moov ni pista de vídeo.
        fake_ftyp = _ftyp() + b"\x00\x00\x00\x08mdat" + b"basura"
        empty_moov = _ftyp() + _box(b"moov", b"")
        for name, payload in (
            ("html", html_bytes),
            ("pdf", pdf_bytes),
            ("audio-m4a", audio_m4a),
            ("audio-mp4", audio_mp4),
            ("avif", avif),
            ("fake-ftyp", fake_ftyp),
            ("sin-pista", empty_moov),
        ):
            with self.subTest(format=name):
                with self.assertRaises(ValidationError):
                    self.website.write(
                        {"vanteras_hero_video": BinaryBytes(payload)}
                    )
        self.assertFalse(self.website.vanteras_hero_video_available)

    def test_validation_limits_size_before_materializing(self):
        self._without_video()
        _HugeBinary.opened = False
        with self.assertRaises(ValidationError):
            self.website.write({"vanteras_hero_video": _HugeBinary()})
        self.assertFalse(_HugeBinary.opened)
        from odoo.addons.website_vanteras.models import website as website_model
        with mock.patch.object(website_model, "HERO_VIDEO_MAX_SIZE", 64), \
                mock.patch("base64.b64decode", side_effect=AssertionError("decodificó")):
            with self.assertRaises(ValidationError):
                self.website.write({"vanteras_hero_video": "A" * 200})


@tagged("post_install", "-at_install")
class TestHeroVideo(HttpCase):
    """Vídeo opcional por sitio, servido por la ruta propia del sitio actual."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.page = cls.env.ref("website_vanteras.vanteras_page_record")
        cls.website = cls.page.website_id or cls.env["website"].search([], limit=1)
        cls.clip = _synthetic_mp4()

    def _with_video(self, data=None):
        self.website.write({"vanteras_hero_video": BinaryBytes(data or self.clip)})
        self.env.invalidate_all()

    def _without_video(self):
        self.website.write({"vanteras_hero_video": False})
        self.env.invalidate_all()

    def _render_doc(self, headers=None):
        response = self.url_open("/vanteras", headers=headers or {})
        self.assertEqual(response.status_code, 200)
        return lxml_html.fromstring(response.text)

    @staticmethod
    def _media(doc):
        nodes = doc.xpath(
            "//div[contains(concat(' ', normalize-space(@class), ' '), ' vnt-hero__media ')]"
        )
        return nodes[0] if nodes else None

    def test_no_video_by_default_keeps_current_image_and_no_controls(self):
        self._without_video()
        self.website.write(
            {
                "vanteras_hero_image": BinaryBytes(b"fake-image-bytes"),
            }
        )
        doc = self._render_doc()
        media = self._media(doc)
        self.assertIsNotNone(media)
        imgs = media.xpath(".//img")
        self.assertEqual(len(imgs), 1)
        self.assertIn(
            "/web/image/website/%s/vanteras_hero_image" % self.website.id,
            imgs[0].get("src"),
        )
        self.assertFalse(media.xpath(".//video"))
        self.assertFalse(media.xpath(".//button"))
        self.assertIsNone(media.get("data-vnt-video-src"))
        response = self.url_open(VIDEO_PATH)
        self.assertEqual(response.status_code, 404)

    def test_configured_video_is_silent_loop_inline_autoplay_and_local(self):
        self.website.write(
            {
                "vanteras_hero_video": BinaryBytes(self.clip),
                "vanteras_hero_image": BinaryBytes(b"fake-image-bytes"),
            }
        )
        self.env.invalidate_all()
        doc = self._render_doc()
        media = self._media(doc)
        self.assertIsNotNone(media)
        imgs = media.xpath(".//img")
        self.assertEqual(len(imgs), 1)
        self.assertIn(
            "/web/image/website/%s/vanteras_hero_image" % self.website.id,
            imgs[0].get("src"),
        )
        videos = media.xpath(".//video")
        self.assertEqual(len(videos), 1)
        video = videos[0]
        for attr in ("autoplay", "muted", "loop", "playsinline"):
            self.assertIsNotNone(video.get(attr), "Falta el atributo %s" % attr)
        self.assertEqual(video.get("preload"), "none")
        self.assertIsNone(video.get("src"), "El src no debe cargarse de inicio")
        self.assertFalse(video.xpath("./source"), "Un solo recurso, sin <source>")
        self.assertEqual(video.get("data-src"), VIDEO_PATH)
        self.assertEqual(media.get("data-vnt-video-src"), VIDEO_PATH)
        self.assertNotIn("://", VIDEO_PATH, "El vídeo no puede usar dominios externos")
        self.assertNotIn(str(self.website.id), VIDEO_PATH)
        buttons = media.xpath(".//button")
        self.assertEqual(len(buttons), 1)
        button = buttons[0]
        self.assertEqual(button.get("type"), "button")
        self.assertTrue(button.get("aria-label"))
        self.assertIsNone(button.get("aria-pressed"))
        self.assertEqual(button.get("aria-controls"), video.get("id"))
        self.assertTrue(button.text_content().strip())

    def test_public_http_response_content_type_range_and_scope(self):
        self._with_video()
        response = self.url_open(VIDEO_PATH)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers.get("Content-Type"), "video/mp4")
        self.assertEqual(response.content, self.clip)

        partial = self.url_open(VIDEO_PATH, headers={"Range": "bytes=0-9"})
        self.assertEqual(partial.status_code, 206)
        self.assertEqual(partial.content, self.clip[:10])
        self.assertTrue(partial.headers.get("Content-Range", "").startswith("bytes 0-9/"))
        middle = self.url_open(VIDEO_PATH, headers={"Range": "bytes=10-19"})
        self.assertEqual(middle.status_code, 206)
        self.assertEqual(middle.content, self.clip[10:20])
        self.assertTrue(middle.headers.get("Content-Range", "").startswith("bytes 10-19/"))
        tail = self.url_open(VIDEO_PATH, headers={"Range": "bytes=2800-"})
        self.assertEqual(tail.status_code, 206)
        self.assertEqual(tail.content, self.clip[2800:])

        # La ruta genérica anterior ya no sirve el campo del sitio.
        legacy = self.url_open(LEGACY_VIDEO_PATH % self.website.id)
        self.assertNotIn(legacy.status_code, (200, 206))
        self.assertNotIn(self.clip, legacy.content)

        # Solo se sirve el campo seleccionado del sitio, no adjuntos arbitrarios.
        missing = self.url_open(
            "/web/content/website/%s/does_not_exist" % self.website.id
        )
        self.assertNotIn(missing.status_code, (200, 206))
        private = self.env["ir.attachment"].create(
            {"name": "privado-hero.bin", "raw": b"SECRETO", "public": False}
        )
        leaked = self.url_open("/web/content/%s" % private.id)
        self.assertNotIn(b"SECRETO", leaked.content)
        self.assertNotEqual(leaked.status_code, 200)
        # La ruta propia no acepta parámetros libres de adjunto.
        injected = self.url_open(
            VIDEO_PATH + "?model=ir.attachment&id=%s&field=raw" % private.id
        )
        self.assertEqual(injected.status_code, 200)
        self.assertEqual(injected.content, self.clip)
        self.assertNotIn(b"SECRETO", injected.content)
        not_route = self.url_open("/vanteras/hero-video/%s" % private.id)
        self.assertNotIn(not_route.status_code, (200, 206))

    def test_route_does_not_materialize_full_bytes_per_range_visit(self):
        self._with_video()
        from odoo.addons.base.models import ir_attachment
        # El stream debe servirse desde filestore y resolver el Range sin
        # leer el contenido completo del adjunto en cada visita.
        with mock.patch.object(
            ir_attachment.LocalBinaryFile,
            "content",
            new_callable=mock.PropertyMock,
            side_effect=AssertionError("materializó bytes completos"),
        ):
            partial = self.url_open(VIDEO_PATH, headers={"Range": "bytes=0-9"})
        self.assertEqual(partial.status_code, 206)
        self.assertEqual(partial.content, self.clip[:10])

    def test_site_isolation_video_field_and_public_url(self):
        self._with_video()
        website_b = self.env["website"].create(
            {
                "name": "Sitio B prueba vídeo",
                "domain": "sitio-b.example.test",
                "company_id": (self.website.company_id or self.env.company).id,
            }
        )
        self.assertFalse(website_b.vanteras_hero_video)
        self.assertFalse(website_b.vanteras_hero_video_available)
        # Host B no recibe el vídeo del sitio A en la ruta propia ni por la
        # URL genérica original del sitio A.
        response_b = self.url_open(
            VIDEO_PATH, headers={"Host": "sitio-b.example.test"}
        )
        self.assertNotIn(response_b.status_code, (200, 206))
        self.assertNotIn(self.clip, response_b.content)
        legacy_a = self.url_open(
            LEGACY_VIDEO_PATH % self.website.id,
            headers={"Host": "sitio-b.example.test"},
        )
        self.assertNotIn(legacy_a.status_code, (200, 206))
        self.assertNotIn(self.clip, legacy_a.content)
        # El sitio A conserva el suyo por su Host.
        response_a = self.url_open(VIDEO_PATH)
        self.assertEqual(response_a.status_code, 200)
        self.assertEqual(response_a.content, self.clip)
        # La portada del sitio B no anuncia ni sirve el vídeo del sitio A.
        page_b = self._render_doc(headers={"Host": "sitio-b.example.test"})
        media_b = self._media(page_b)
        self.assertIsNotNone(media_b)
        self.assertFalse(media_b.xpath(".//video"))
        self.assertIsNone(media_b.get("data-vnt-video-src"))
        page_a = self._render_doc()
        self.assertEqual(
            self._media(page_a).xpath(".//video")[0].get("data-src"),
            VIDEO_PATH,
        )

    def test_browser_desktop_and_mobile_autoload_pause_resume_single_source(self):
        self._with_video()
        original_size = self.browser_size
        original_touch = self.touch_enabled
        try:
            for size in ("1440x900", "390x844"):
                width = int(size.split("x")[0])
                with self.subTest(width=width):
                    self.browser_size = size
                    self.touch_enabled = width <= 390
                    ready = (
                        "document.readyState === 'complete' && "
                        "!!document.querySelector('.vnt-hero__media video')"
                    )
                    self.browser_js(
                        "/vanteras",
                        _JS_VIDEO_BEHAVIOR % {"harness": _JS_HARNESS},
                        ready=ready,
                        login=None,
                        timeout=120,
                    )
        finally:
            self.browser_size = original_size
            self.touch_enabled = original_touch

    def test_browser_reduced_motion_and_data_saver_do_not_autoload(self):
        self._with_video()
        ready = (
            "document.readyState === 'complete' && "
            "!!document.querySelector('.vnt-hero__media video')"
        )
        for label, kwargs in (
            ("reduced-motion", {"reduced_motion": True}),
            ("save-data", {"save_data": True}),
            ("slow-2g", {"effective_type": "slow-2g"}),
            ("2g", {"effective_type": "2g"}),
        ):
            with self.subTest(preference=label):
                self._browser_js_emulated(
                    "/vanteras",
                    _JS_VIDEO_NO_AUTOLOAD,
                    ready=ready,
                    **kwargs,
                )

    def _browser_js_emulated(
        self, url_path, code, *, reduced_motion=False, save_data=False,
        effective_type=None, ready="",
    ):
        browser = ChromeBrowser(self)
        with self.allow_requests(browser=browser), contextlib.ExitStack() as stack:
            stack.enter_context(flushing_cursor(self.cr))
            stack.callback(self._wait_remaining_requests)
            stack.enter_context(browser.cleanup)
            self.authenticate(None, None, browser=browser)
            if reduced_motion:
                browser._websocket_request(
                    "Emulation.setEmulatedMedia",
                    params={
                        "features": [
                            {"name": "prefers-reduced-motion", "value": "reduce"}
                        ]
                    },
                )
            if save_data or effective_type:
                connection = "Object.freeze({saveData: %s, effectiveType: '%s'})" % (
                    "true" if save_data else "false",
                    effective_type or "4g",
                )
                browser._websocket_request(
                    "Page.addScriptToEvaluateOnNewDocument",
                    params={
                        "source": (
                            "Object.defineProperty(navigator, 'connection', {"
                            "value: %s, configurable: true});" % connection
                        )
                    },
                )
            browser.navigate_to(urljoin(self.base_url(), url_path))
            self.assertTrue(browser._wait_ready(ready), "ready no se cumplió")
            error = None
            try:
                browser._wait_code_ok(code, 120)
            except ChromeBrowserException as exc:
                error = exc
            if error:
                self.fail(str(error))

    def test_browser_failed_video_falls_back_to_image(self):
        # Contenedor MP4 con pista de vídeo válida para el servidor pero sin
        # muestras decodificables: el reproductor falla y debe quedar la imagen.
        self._with_video(data=_minimal_mp4((b"vide",)))
        ready = (
            "document.readyState === 'complete' && "
            "!!document.querySelector('.vnt-hero__media video')"
        )
        self.browser_js(
            "/vanteras",
            _JS_VIDEO_FAILURE,
            ready=ready,
            login=None,
            timeout=120,
        )

    def test_browser_page_edit_keeps_configured_video(self):
        self._with_video()
        designer = new_test_user(
            self.env,
            login="vnt_hero_editor",
            groups="base.group_user,website.group_website_designer",
        )
        current_title = self._render_doc().xpath(
            "string(//h1[@id='vnt-titulo'])"
        ).strip()
        self.assertTrue(current_title)
        edited_title = "Titular de prueba con vídeo de fondo"
        self.website.homepage_url = "/vanteras"
        url = self.env["website"].get_client_action_url("/")
        js = _JS_EDIT_SAVE % {
            "harness": _JS_HARNESS,
            "expected": json.dumps(current_title),
            "edited": json.dumps(edited_title),
        }
        js = js.replace(
            'console.log("test successful");',
            'for (const f of document.querySelectorAll("iframe")) { '
            "try { f.contentDocument.querySelectorAll(\"video\").forEach((v) => v.pause()); } "
            "catch (e) {} } await sleep(800); "
            'console.log("test successful");',
        )
        self.browser_js(url, js, login=designer.login, timeout=180)
        self.env.invalidate_all()
        doc = self._render_doc()
        self.assertEqual(
            doc.xpath("string(//h1[@id='vnt-titulo'])").strip(), edited_title
        )
        media = self._media(doc)
        self.assertEqual(
            media.xpath(".//video")[0].get("data-src"), VIDEO_PATH
        )


# ---------------------------------------------------------------------------
# Migraciones 20.0.1.6.0 y 20.0.1.7.0: SQL real transaccional y JSONB
# ---------------------------------------------------------------------------
_MIGRATIONS = {}


def _load_migration(version, filename, module_name):
    key = (version, filename)
    if key in _MIGRATIONS:
        return _MIGRATIONS[key]
    path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "migrations",
        version,
        filename,
    )
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    _MIGRATIONS[key] = module
    return module


migration = _load_migration(
    "20.0.1.6.0", "post-hero-video.py", "website_vanteras_post_hero_video"
)
migration_17 = _load_migration(
    "20.0.1.7.0",
    "post-hero-video-route.py",
    "website_vanteras_post_hero_video_route",
)


@tagged("post_install", "-at_install")
class TestHeroVideoMigration(TransactionCase):
    """Inserción selectiva, idempotente y reversible del bloque de vídeo."""

    def _create_test_view(self, key, arch_db):
        """Crea una vista temporal en la transacción y fija arch_db JSONB."""
        view = self.env["ir.ui.view"].create(
            {
                "name": "vnt migración vídeo prueba",
                "type": "qweb",
                "key": key,
                "mode": "primary",
                "priority": 99,
                "arch": "<div>temporal</div>",
            }
        )
        self.env.flush_all()
        self.cr.execute(
            "UPDATE ir_ui_view SET arch_db = %s::jsonb WHERE id = %s",
            (json.dumps(arch_db), view.id),
        )
        return view

    def _fetch_view_state(self, view_id):
        self.cr.execute(
            "SELECT xmin::text, jsonb_typeof(arch_db), arch_db, write_date "
            "FROM ir_ui_view WHERE id = %s",
            (view_id,),
        )
        return self.cr.fetchone()

    def test_new_template_contains_latest_migrated_media_block(self):
        with open(
            os.path.join(
                os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                "views",
                "website_vanteras_templates.xml",
            ),
            encoding="utf-8",
        ) as handle:
            template = handle.read()
        self.assertIn(migration_17.NEW_MEDIA, template)
        self.assertNotIn(migration_17.OLD_MEDIA, template)
        self.assertNotIn(migration.OLD_MEDIA, template)
        self.assertIn(VIDEO_PATH, migration_17.NEW_MEDIA)
        self.assertNotIn("/web/content/website/", migration_17.NEW_MEDIA)

    def test_migrates_preserving_client_edit_and_is_idempotent(self):
        client_edit = '<h1 id="vnt-titulo" class="">Título editado</h1>'
        for module in (migration, migration_17):
            with self.subTest(migration=module.__name__):
                arch = (
                    "<div>\n"
                    + client_edit
                    + "\n"
                    + module.OLD_MEDIA
                    + "\n<p>Otra edición</p>\n</div>"
                )
                migrated, status = module.migrate_arch(arch)
                self.assertEqual(status, "migrated")
                self.assertIn(module.NEW_MEDIA, migrated)
                self.assertIn(client_edit, migrated)
                self.assertIn("<p>Otra edición</p>", migrated)
                self.assertEqual(
                    migrated.replace(module.NEW_MEDIA, module.OLD_MEDIA), arch
                )
                again, status = module.migrate_arch(migrated)
                self.assertEqual(status, "already_migrated")
                self.assertEqual(again, migrated)

    def test_skips_custom_or_ambiguous_and_non_text(self):
        for module in (migration, migration_17):
            for arch in (
                "<div>sin bloque</div>",
                module.OLD_MEDIA + module.OLD_MEDIA,
                None,
            ):
                with self.subTest(migration=module.__name__, arch=bool(arch)):
                    migrated, status = module.migrate_arch(arch)
                    self.assertEqual(migrated, arch)
                    self.assertNotEqual(status, "migrated")

    def test_real_sql_jsonb_per_language_skips_scalar_and_is_idempotent(self):
        """Ejecuta migrate() contra PostgreSQL real dentro de la transacción.

        Verifica JSONB por idioma, omisión de escalares, preservación de
        idiomas ajenos/ambiguos/no textuales y que la segunda ejecución no
        escribe (xmin intacto).
        """
        key = "website_vanteras.vanteras_page"
        for module, old_version in (
            (migration, "20.0.1.5.0"),
            (migration_17, "20.0.1.6.0"),
        ):
            with self.subTest(migration=module.__name__):
                original_es = (
                    "<div><p>edición es</p>\n" + module.OLD_MEDIA + "\n</div>"
                )
                original_en = (
                    "<div><p>edition en</p>\n" + module.OLD_MEDIA + "\n</div>"
                )
                already = module.NEW_MEDIA + "<p>ya migrada</p>"
                ambiguous = module.OLD_MEDIA + module.OLD_MEDIA
                custom = "<div>personalizada por el cliente</div>"
                paises = {
                    "es_419": original_es,
                    "en_US": original_en,
                    "fr_FR": already,
                    "de_DE": ambiguous,
                    "pt_BR": custom,
                    "it_IT": 42,
                }
                view = self._create_test_view(key, paises)
                scalar_arch = "<div>" + module.OLD_MEDIA + "</div>"
                scalar_view = self._create_test_view(key, scalar_arch)
                # arch_db = '...' (texto JSONB escalar, no objeto).
                self.cr.execute(
                    "UPDATE ir_ui_view SET arch_db = to_jsonb(%s::text) "
                    "WHERE id = %s",
                    (scalar_arch, scalar_view.id),
                )
                before_scalar = self._fetch_view_state(scalar_view.id)
                self.assertEqual(before_scalar[1], "string")
                before = self._fetch_view_state(view.id)
                self.assertEqual(before[1], "object")

                with self.assertLogs(module._logger, level="INFO") as logs:
                    module.migrate(self.cr, old_version)

                state = self._fetch_view_state(view.id)
                self.assertEqual(state[1], "object")
                arch = state[2]
                self.assertEqual(set(arch), set(paises))
                self.assertIn(module.NEW_MEDIA, arch["es_419"])
                self.assertIn(module.NEW_MEDIA, arch["en_US"])
                self.assertEqual(
                    arch["es_419"].replace(module.NEW_MEDIA, module.OLD_MEDIA),
                    original_es,
                )
                self.assertIn("<p>edition en</p>", arch["en_US"])
                self.assertEqual(
                    arch["en_US"].replace(module.NEW_MEDIA, module.OLD_MEDIA),
                    original_en,
                )
                self.assertEqual(arch["fr_FR"], already)
                self.assertEqual(arch["de_DE"], ambiguous)
                self.assertEqual(arch["pt_BR"], custom)
                self.assertEqual(arch["it_IT"], 42)
                scalar_after = self._fetch_view_state(scalar_view.id)
                self.assertEqual(scalar_after[1], "string")
                self.assertEqual(scalar_after[2], scalar_arch)
                self.assertEqual(
                    scalar_after[0], before_scalar[0],
                    "La migración no debe escribir arch_db escalar",
                )

                # Segunda ejecución: no debe escribir nada (xmin no cambia).
                with self.assertLogs(module._logger, level="INFO"):
                    module.migrate(self.cr, old_version)
                second = self._fetch_view_state(view.id)
                self.assertEqual(second[0], state[0])
                self.assertEqual(second[2], arch)

    def test_new_install_without_version_does_nothing(self):
        for module in (migration, migration_17):
            with self.subTest(migration=module.__name__):
                view = self._create_test_view(
                    "website_vanteras.vanteras_page",
                    {"es_419": "<div>" + module.OLD_MEDIA + "</div>"},
                )
                before = self._fetch_view_state(view.id)
                module.migrate(self.cr, None)
                after = self._fetch_view_state(view.id)
                self.assertEqual(after[0], before[0])
                self.assertEqual(after[2], before[2])
