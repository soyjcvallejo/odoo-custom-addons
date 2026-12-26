/** @odoo-module **/
// Vanteras Motors · /asesoria (C7)
// Mejoras progresivas sobre el snippet nativo s_website_form:
// - valida que exista al menos un canal de contacto (correo o teléfono);
// - mueve el foco al primer campo inválido y limpia aria-invalid al corregir;
// - evita el doble envío accidental en la misma página;
// - observa solo el resultado que el snippet nativo pinta en el DOM del
//   formulario (sin envolver window.fetch ni sustituir relojes globales): si
//   el POST no responde a tiempo muestra un estado incierto accesible, no
//   reenvía, impide reintentos mientras el estado sea incierto y pide recargar
//   la página para intentar de nuevo; si la respuesta nativa llega más tarde,
//   respeta su éxito o su error;
// - anuncia errores, estado incierto y confirmación a tecnologías de asistencia.
// No sustituye la validación del servidor ni ofrece deduplicación global.

(function () {
    "use strict";

    const FORM_SELECTOR = '.vnt-asesoria form[data-model_name="crm.lead"]';
    const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
    const POLL_INTERVAL_MS = 150;
    // Tiempo máximo de espera de la respuesta del POST.
    const SUBMIT_TIMEOUT_MS = 20000;

    const UNCERTAIN_MESSAGE =
        "No recibimos respuesta del servidor a tiempo. Tu consulta pudo " +
        "haberse enviado o no; no la reenviamos automáticamente. Recarga " +
        "la página para intentar de nuevo.";

    function setAttrIfNeeded(el, name, value) {
        if (el && el.getAttribute(name) !== value) {
            el.setAttribute(name, value);
        }
    }

    function setLive(el, isError) {
        if (!el) {
            return;
        }
        setAttrIfNeeded(el, "aria-live", isError ? "assertive" : "polite");
        setAttrIfNeeded(el, "role", isError ? "alert" : "status");
        setAttrIfNeeded(el, "tabindex", "-1");
    }

    function validateContact(form) {
        const emailEl = form.querySelector('[name="email_from"]');
        const phoneEl = form.querySelector('[name="phone"]');
        const email = emailEl ? emailEl.value.trim() : "";
        const phone = phoneEl ? phoneEl.value.trim() : "";

        if (!email && !phone) {
            return {
                message:
                    "Indica un correo electrónico o un teléfono. Con uno de " +
                    "los dos podemos contactarte.",
                focusEl: emailEl,
            };
        }
        if (email && !EMAIL_RE.test(email)) {
            return {
                message: "Revisa el correo electrónico: no parece una dirección válida.",
                focusEl: emailEl,
            };
        }
        if (phone) {
            const digits = phone.replace(/\D/g, "");
            if (digits.length < 7 || digits.length > 15) {
                return {
                    message:
                        "Revisa el teléfono: incluye el código de país y " +
                        "entre 7 y 15 dígitos.",
                    focusEl: phoneEl,
                };
            }
        }
        return null;
    }

    function firstInvalidField(form) {
        const field = form.querySelector('[aria-invalid="true"]');
        if (field && !field.disabled) {
            return field;
        }
        return null;
    }

    function showClientError(form, problem) {
        const resultEl = form.querySelector("#s_website_form_result");
        if (resultEl) {
            resultEl.textContent = problem.message;
            resultEl.classList.remove("text-success");
            resultEl.classList.add("text-danger");
            setLive(resultEl, true);
        }
        if (problem.focusEl) {
            setAttrIfNeeded(problem.focusEl, "aria-invalid", "true");
            // El foco va al primer campo inválido; el mensaje sigue siendo
            // anunciado por role="alert"/aria-live del resultado.
            problem.focusEl.focus({ preventScroll: false });
        } else if (resultEl) {
            resultEl.focus({ preventScroll: false });
        }
    }

    function enhance(form) {
        if (form.dataset.vntAsesoriaReady === "1") {
            return;
        }
        form.dataset.vntAsesoriaReady = "1";
        const sendBtn = form.querySelector(".s_website_form_send");
        const scope = form.parentNode || form;
        let sending = false;
        let uncertain = false;
        let pollTimer = null;
        let lateTimer = null;
        let pollStartedAt = 0;
        let lastClientError = null;

        function setSending(value) {
            sending = value;
            form.dataset.vntSending = value ? "1" : "";
            if (!sendBtn) {
                return;
            }
            if (value) {
                setAttrIfNeeded(sendBtn, "aria-disabled", "true");
                sendBtn.classList.add("vnt-is-sending");
            } else {
                sendBtn.removeAttribute("aria-disabled");
                sendBtn.classList.remove("vnt-is-sending");
            }
        }

        function endMessageEl() {
            return scope.querySelector(".s_website_form_end_message");
        }

        function isSuccessVisible() {
            const endEl = endMessageEl();
            return Boolean(endEl && !endEl.classList.contains("d-none"));
        }

        function stopPolling() {
            if (pollTimer) {
                clearInterval(pollTimer);
                pollTimer = null;
            }
        }

        function stopLateWatch() {
            if (lateTimer) {
                clearInterval(lateTimer);
                lateTimer = null;
            }
        }

        function clearClientErrorIfResolved() {
            if (!lastClientError) {
                return;
            }
            const resultEl = form.querySelector("#s_website_form_result");
            if (!resultEl) {
                lastClientError = null;
                return;
            }
            if (validateContact(form)) {
                return;
            }
            if (resultEl.textContent.trim() === lastClientError) {
                resultEl.textContent = "";
                resultEl.classList.remove("text-danger");
            }
            lastClientError = null;
        }

        function onFormInput(event) {
            const target = event.target;
            if (!target || !target.matches ||
                !target.matches("input, textarea, select")) {
                return;
            }
            const contactProblem = validateContact(form);
            if (target.getAttribute("aria-invalid") === "true") {
                const isChannel = target.name === "email_from" ||
                    target.name === "phone";
                if (target.checkValidity() && (!isChannel || !contactProblem)) {
                    target.removeAttribute("aria-invalid");
                }
            }
            if (!contactProblem) {
                const emailEl = form.querySelector('[name="email_from"]');
                const phoneEl = form.querySelector('[name="phone"]');
                for (const el of [emailEl, phoneEl]) {
                    if (el) {
                        el.removeAttribute("aria-invalid");
                    }
                }
            }
            clearClientErrorIfResolved();
        }

        function showUncertain() {
            const resultEl = form.querySelector("#s_website_form_result");
            if (!resultEl) {
                return;
            }
            if (resultEl.textContent.trim() !== UNCERTAIN_MESSAGE) {
                resultEl.textContent = UNCERTAIN_MESSAGE;
            }
            resultEl.classList.remove("text-success");
            resultEl.classList.add("text-danger");
            setLive(resultEl, true);
            form.dataset.vntUncertain = "1";
            if (document.activeElement !== resultEl) {
                resultEl.focus({ preventScroll: false });
            }
        }

        function finishUncertain() {
            uncertain = false;
            form.dataset.vntUncertain = "";
            stopLateWatch();
            setSending(false);
        }

        // Comprueba el resultado que el snippet nativo pinta en el DOM. Se usa
        // un sondeo ligero (no MutationObserver) para no realimentar cambios de
        // atributos/clases durante la confirmación o el error.
        function checkOutcome() {
            if (!sending) {
                stopPolling();
                return false;
            }
            const endEl = endMessageEl();
            if (isSuccessVisible()) {
                stopPolling();
                finishUncertain();
                setLive(endEl, false);
                if (endEl && document.activeElement !== endEl) {
                    endEl.focus({ preventScroll: false });
                }
                return true;
            }
            const resultEl = form.querySelector("#s_website_form_result");
            const resultText = resultEl ? resultEl.textContent.trim() : "";
            const inlineErrors = form.querySelectorAll(".s_website_form_custom_error").length;
            const invalidFields = form.querySelectorAll('[aria-invalid="true"]').length;
            if (resultText || inlineErrors || invalidFields) {
                stopPolling();
                setSending(false);
                if (resultText) {
                    setLive(resultEl, true);
                    const invalidEl = firstInvalidField(form);
                    if (invalidEl &&
                        (!form.contains(document.activeElement) ||
                            document.activeElement === sendBtn ||
                            document.activeElement === resultEl)) {
                        invalidEl.focus({ preventScroll: false });
                    } else if (!resultEl.contains(document.activeElement) &&
                        (!form.contains(document.activeElement) ||
                            document.activeElement === sendBtn)) {
                        resultEl.focus({ preventScroll: false });
                    }
                }
                return true;
            }
            if (Date.now() - pollStartedAt >= SUBMIT_TIMEOUT_MS) {
                handleTimeout();
                return true;
            }
            return false;
        }

        // Tras agotar la espera, el snippet nativo sigue esperando su propia
        // respuesta. Se vigila solo el DOM del formulario para respetar un
        // éxito o error nativo que llegue más tarde, sin reenviar ni abortar.
        function checkLateOutcome() {
            if (!uncertain) {
                stopLateWatch();
                return;
            }
            const endEl = endMessageEl();
            if (isSuccessVisible()) {
                finishUncertain();
                setLive(endEl, false);
                if (endEl && document.activeElement !== endEl) {
                    endEl.focus({ preventScroll: false });
                }
                return;
            }
            const resultEl = form.querySelector("#s_website_form_result");
            const text = resultEl ? resultEl.textContent.trim() : "";
            if (!text || text === UNCERTAIN_MESSAGE) {
                return;
            }
            // El snippet nativo respondió (p. ej. error del servidor): su
            // mensaje prevalece y el formulario vuelve a quedar disponible.
            finishUncertain();
            setLive(resultEl, true);
            const invalidEl = firstInvalidField(form);
            if (invalidEl) {
                invalidEl.focus({ preventScroll: false });
            } else {
                resultEl.focus({ preventScroll: false });
            }
        }

        function startLateWatch() {
            stopLateWatch();
            lateTimer = setInterval(checkLateOutcome, POLL_INTERVAL_MS);
        }

        function handleTimeout() {
            stopPolling();
            lastClientError = null;
            // Se libera el estado de envío propio, pero se mantiene el aviso
            // de estado incierto: el botón queda marcado aria-disabled y todo
            // intento de clic se intercepta sin provocar un nuevo POST.
            setSending(false);
            uncertain = true;
            if (sendBtn) {
                setAttrIfNeeded(sendBtn, "aria-disabled", "true");
            }
            showUncertain();
            startLateWatch();
        }

        function startPolling() {
            if (pollTimer) {
                return;
            }
            pollTimer = setInterval(checkOutcome, POLL_INTERVAL_MS);
        }

        function beforeSend(event) {
            if (event.type === "click" && !event.target.closest(".s_website_form_send")) {
                return;
            }
            if (uncertain) {
                // Estado incierto: no se reenvía ni se deja pasar al snippet
                // nativo; se repite el aviso y se devuelve el foco al mensaje.
                event.preventDefault();
                event.stopImmediatePropagation();
                showUncertain();
                return;
            }
            if (sending) {
                event.preventDefault();
                event.stopImmediatePropagation();
                return;
            }
            const problem = validateContact(form);
            if (problem) {
                event.preventDefault();
                event.stopImmediatePropagation();
                lastClientError = problem.message;
                showClientError(form, problem);
                return;
            }
            form.dataset.vntUncertain = "";
            lastClientError = null;
            setSending(true);
            pollStartedAt = Date.now();
            startPolling();
        }

        form.addEventListener("click", beforeSend, true);
        form.addEventListener("submit", beforeSend, true);
        form.addEventListener("input", onFormInput, true);
        form.addEventListener("change", onFormInput, true);
    }

    function start() {
        document.querySelectorAll(FORM_SELECTOR).forEach(enhance);
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", start, { once: true });
    } else {
        start();
    }
    document.addEventListener("odoo:website:loaded", start);
})();
