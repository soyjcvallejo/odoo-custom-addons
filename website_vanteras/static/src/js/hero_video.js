// Part of website_vanteras. See LICENSE file for full copyright and licensing details.
import { Interaction } from "@web/public/interaction";
import { registry } from "@web/core/registry";

/**
 * Vídeo de fondo opcional de la portada.
 *
 * - La imagen actual queda siempre debajo como respaldo.
 * - El recurso (data-src) no se descarga hasta decidir si corresponde:
 *   con prefers-reduced-motion o ahorro de datos no se carga automáticamente;
 *   la persona puede iniciarlo con el botón accesible.
 * - Un único <video> con una sola URL evita descargas duplicadas entre
 *   escritorio y móvil.
 * - Pausa y reanudación con un <button> nativo (teclado y lectores de pantalla).
 * - Si la carga o reproducción falla, se oculta el vídeo y se conserva la
 *   imagen de respaldo.
 */
export class VanterasHeroVideo extends Interaction {
    static selector = ".vnt-hero__media";

    dynamicContent = {
        ".vnt-hero__video-toggle": {
            "t-on-click": this.onToggleClick,
        },
    };

    setup() {
        this.video = this.el.querySelector(".vnt-hero__video");
        this.button = this.el.querySelector(".vnt-hero__video-toggle");
        this.source = this.video?.dataset.src || "";
        this.failed = false;
    }

    start() {
        if (!this.video || !this.button || !this.source) {
            return;
        }
        this.video.muted = true;
        this.video.loop = true;
        this.video.playsInline = true;
        this.addListener(this.video, "playing", () => this.markActive());
        this.addListener(this.video, "pause", () => this.updateButton());
        this.addListener(this.video, "ended", () => this.updateButton());
        this.addListener(this.video, "error", () => this.handleFailure());
        this.button.hidden = false;
        this.updateButton();
        if (this.shouldAutoload()) {
            this.loadAndPlay();
        }
    }

    shouldAutoload() {
        if (window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) {
            return false;
        }
        const connection =
            navigator.connection ||
            navigator.mozConnection ||
            navigator.webkitConnection;
        if (!connection) {
            return true;
        }
        if (connection.saveData) {
            return false;
        }
        return !/^(slow-2g|2g)$/.test(connection.effectiveType || "");
    }

    loadSource() {
        if (!this.video.getAttribute("src")) {
            this.video.src = this.source;
            this.video.load();
        }
    }

    loadAndPlay() {
        if (this.failed) {
            return;
        }
        this.loadSource();
        const promise = this.video.play();
        if (promise?.catch) {
            promise.catch(() => this.updateButton());
        }
    }

    onToggleClick() {
        if (this.failed) {
            return;
        }
        if (this.video.paused) {
            this.loadAndPlay();
        } else {
            this.video.pause();
        }
        this.updateButton();
    }

    markActive() {
        if (this.failed) {
            return;
        }
        this.el.classList.remove("video-failed");
        this.el.classList.add("has-video");
        this.updateButton();
    }

    handleFailure() {
        this.failed = true;
        this.el.classList.remove("has-video");
        this.el.classList.add("video-failed");
        this.video.pause();
        this.video.removeAttribute("src");
        this.video.hidden = true;
        this.button.hidden = true;
    }

    updateButton() {
        if (this.failed) {
            return;
        }
        const playing =
            Boolean(this.video.currentSrc) &&
            !this.video.paused &&
            !this.video.ended;
        // La etiqueta dinámica describe la acción; no se añade aria-pressed
        // redundante (el botón no es un interruptor de estado fijo).
        this.button.setAttribute(
            "aria-label",
            playing ? "Pausar vídeo de fondo" : "Reproducir vídeo de fondo"
        );
        this.button.textContent = playing ? "Pausar vídeo" : "Reproducir vídeo";
    }
}

registry.category("public.interactions").add(
    "website_vanteras.hero_video",
    VanterasHeroVideo
);
