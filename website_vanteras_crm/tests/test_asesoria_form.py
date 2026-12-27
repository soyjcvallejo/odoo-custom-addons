# Part of website_vanteras_crm. See LICENSE file for full copyright and licensing details.
from unittest.mock import patch

from odoo.tests import HttpCase, tagged
from odoo.tools import html2plaintext

from odoo.addons.website_vanteras_crm.models.crm_lead import ASESORIA_SUBJECT

# Expresión JS que confirma que el formulario está en el DOM y que la mejora
# progresiva propia terminó de inicializarse.
READY_JS = (
    "document.body.getAttribute('is-ready') === 'true' && "
    "document.querySelector('.vnt-asesoria form[data-model_name=\"crm.lead\"]') && "
    "document.querySelector('.vnt-asesoria form[data-model_name=\"crm.lead\"]')"
    ".dataset.vntAsesoriaReady === '1'"
)

BROWSER_OPEN = "(async function () {\n"
BROWSER_CLOSE = "\n})();"

BROWSER_PRELUDE = """
    const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
    const waitFor = async (fn, timeout = 15000) => {
        // Reloj propio del robot de prueba: performance.now() no se ve
        // afectado cuando una prueba sustituye Date.now para simular tiempo.
        const t0 = performance.now();
        while (performance.now() - t0 < timeout) {
            if (fn()) { return true; }
            await sleep(100);
        }
        return false;
    };
    const form = document.querySelector('.vnt-asesoria form[data-model_name="crm.lead"]');
    if (!form) { console.error('C7: no se encontró el formulario de asesoría'); return; }
    if (form.dataset.vntAsesoriaReady !== '1') {
        console.error('C7: la mejora JS del formulario no se inicializó');
        return;
    }
    const setField = (name, value) => {
        const el = form.querySelector('[name="' + name + '"]');
        if (!el) { throw new Error('C7: campo ausente ' + name); }
        el.value = value;
        el.dispatchEvent(new Event('input', { bubbles: true }));
        el.dispatchEvent(new Event('change', { bubbles: true }));
    };
    const btn = form.querySelector('.s_website_form_send');
    const endEl = form.parentNode.querySelector('.s_website_form_end_message');
    const resultText = () => {
        const el = form.querySelector('#s_website_form_result');
        return el ? el.textContent.trim() : '';
    };
    const endVisible = () => Boolean(endEl && !endEl.classList.contains('d-none'));
"""


@tagged("post_install", "-at_install")
class TestVanterasAsesoriaForm(HttpCase):
    """Pruebas HttpCase transaccionales y sintéticas de C7–C9.

    No usan datos reales, no envían correo (se bloquea cualquier intento de
    envío) y se ejecutan en el cursor de prueba transaccional: todo lo que se
    crea o publica aquí se revierte al terminar cada método.
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # Guardia: cualquier intento de salida de correo durante estas pruebas
        # debe fallar de forma visible en lugar de contactar con un buzón.
        cls.enterClassContext(patch(
            "odoo.addons.base.models.ir_mail_server.IrMail_Server.send_email",
            side_effect=RuntimeError("Envío de correo prohibido en las pruebas C7-C9"),
        ))
        cls.page = cls.env.ref("website_vanteras_crm.vanteras_asesoria_page_record")
        cls.website = cls.env["website"].search([], limit=1)
        if not cls.website:
            raise AssertionError("Debe existir un sitio web en la base de pruebas.")
        cls.team = cls.env["crm.team"].create({
            "name": "Ventas Asesoría C7 (sintético)",
            "company_id": cls.env.company.id,
        })
        cls.other_team = cls.env["crm.team"].create({
            "name": "Equipo ajeno C7 (sintético)",
            "company_id": cls.env.company.id,
        })
        # Usuarios sintéticos de la transacción: no se referencia ningún
        # usuario real de la base.
        user_vals = {
            "name": "Asesora C7 Sintética",
            "login": "c7_asesoria_sintetica",
            "email": "asesoria.c7@example.com",
            # Contraseña sintética solo de la transacción: evita el correo de
            # bienvenida/restablecimiento de auth_signup al crear el usuario.
            "password": "C7-sintetica-123!",
            "company_id": cls.env.company.id,
            "company_ids": [(6, 0, [cls.env.company.id])],
        }
        cls.default_user = cls.env["res.users"].with_context(no_reset_password=True).create(dict(user_vals))
        cls.other_user = cls.env["res.users"].with_context(no_reset_password=True).create(dict(
            user_vals,
            name="Otro usuario C7 sintético",
            login="c7_otro_sintetico",
            email="otro.c7@example.com",
        ))
        cls.website.write({
            "crm_default_team_id": cls.team.id,
            "crm_default_user_id": cls.default_user.id,
            # Esta suite comprueba el comportamiento nativo de validación y
            # envío de /asesoria; la política por sitio se prueba aparte y se
            # revierte al terminar la clase (cursor transaccional).
            "vanteras_crm_form_policy": "native",
        })
        cls.lead_model = cls.env["crm.lead"].sudo()
        cls.medium_website = cls.env.ref("utm.utm_medium_website")

    def _valid_payload(self):
        return {
            "name": ASESORIA_SUBJECT,
            "contact_name": "Prueba Sintética C7",
            "email_from": "prueba.c7@example.com",
            "phone": "+591 70000000",
            "description": "Uso urbano entre semana; recorridos diarios.",
            "Carga": "En casa por las noches",
        }

    def _post_public(self, payload):
        self.authenticate(None, None)
        return self.url_open("/website/form/crm.lead", data=payload)

    def _lead_count(self):
        self.env.invalidate_all()
        return self.lead_model.search_count([])

    def _publish_page_in_transaction(self):
        """Habilita /asesoria solo dentro del cursor de prueba (se revierte)."""
        self.page.is_published = True
        self.env.flush_all()

    def test_page_is_draft_unindexed_and_not_public(self):
        self.assertFalse(self.page.is_published, "La página /asesoria debe permanecer en borrador.")
        self.assertFalse(self.page.website_indexed, "La página /asesoria no debe indexarse.")
        self.assertFalse(
            self.env["website.menu"].search([("url", "=", "/asesoria")]),
            "La página /asesoria no debe estar en ningún menú.",
        )

        self.authenticate(None, None)
        response = self.url_open("/asesoria")
        self.assertEqual(
            response.status_code, 404,
            "Un visitante público no debe poder acceder al borrador /asesoria.",
        )

    def test_valid_submission_creates_exactly_one_lead(self):
        before = self._lead_count()
        payload = self._valid_payload()
        # Intento de manipular la asignación por POST: debe ignorarse en /asesoria.
        payload["team_id"] = str(self.other_team.id)
        payload["user_id"] = str(self.other_user.id)

        response = self._post_public(payload)
        self.assertEqual(response.status_code, 200)
        result = response.json()
        self.assertIn("id", result, "El envío válido debe devolver solo el id del registro creado.")
        self.assertNotIn("error", result)

        self.env.invalidate_all()
        lead = self.lead_model.browse(result["id"])
        self.assertTrue(lead.exists())
        after = self._lead_count()
        self.assertEqual(after - before, 1, "Un envío válido debe crear exactamente un crm.lead.")

        self.assertEqual(lead.name, ASESORIA_SUBJECT)
        self.assertEqual(lead.contact_name, "Prueba Sintética C7")
        self.assertEqual(lead.email_from, "prueba.c7@example.com")
        self.assertTrue(lead.phone)
        self.assertIn("Uso urbano entre semana", html2plaintext(lead.description or ""))
        self.assertIn("En casa por las noches", html2plaintext(lead.description or ""))
        self.assertEqual(lead.team_id, self.team, "El equipo debe salir del sitio, no del POST.")
        self.assertEqual(lead.user_id, self.default_user, "El responsable debe salir del sitio, no del POST.")
        self.assertEqual(lead.medium_id, self.medium_website, "El medio nativo esperado es Website.")
        expected_type = "lead" if self.team.use_leads else "opportunity"
        self.assertEqual(lead.type, expected_type, "El tipo debe seguir la regla nativa del equipo.")

    def test_missing_contact_channel_is_rejected(self):
        before = self._lead_count()
        payload = self._valid_payload()
        payload.pop("email_from")
        payload.pop("phone")

        response = self._post_public(payload)
        result = response.json()
        self.assertNotIn("id", result, "Sin canal de contacto no debe crearse un lead.")
        self.assertIn("error", result)
        self.assertIn("correo electrónico o un teléfono", result["error"])

        self.assertEqual(self._lead_count(), before)

    def test_invalid_email_is_rejected(self):
        before = self._lead_count()
        payload = self._valid_payload()
        payload["email_from"] = "correo-invalido"
        payload.pop("phone")

        response = self._post_public(payload)
        result = response.json()
        self.assertNotIn("id", result)
        self.assertIn("error", result)
        self.assertIn("correo electrónico", result["error"])

        self.assertEqual(self._lead_count(), before)

    def test_invalid_phone_without_email_is_rejected(self):
        before = self._lead_count()
        payload = self._valid_payload()
        payload.pop("email_from")
        payload["phone"] = "123"

        response = self._post_public(payload)
        result = response.json()
        self.assertNotIn("id", result)
        self.assertIn("error", result)
        self.assertIn("teléfono", result["error"])

        self.assertEqual(self._lead_count(), before)

    def test_browser_error_shows_message_without_false_success(self):
        before = self._lead_count()
        self._publish_page_in_transaction()
        code = BROWSER_OPEN + BROWSER_PRELUDE + """
        setField('contact_name', 'Prueba Error C7');
        setField('description', 'Uso urbano de prueba sin canal.');
        btn.click();
        const clientOk = await waitFor(() => resultText().length > 0, 8000);
        if (!clientOk) {
            console.error('C7: no apareció el error de canal en cliente');
            return;
        }
        if (endVisible()) {
            console.error('C7: mensaje de éxito visible con error de canal');
            return;
        }
        if (resultText().indexOf('correo electrónico o un teléfono') === -1) {
            console.error('C7: mensaje cliente inesperado: ' + resultText());
            return;
        }
        // Error real del servidor: canal válido pero nombre por encima del máximo.
        setField('contact_name', 'X'.repeat(121));
        setField('email_from', 'error.c7@example.com');
        setField('phone', '+591 70000000');
        btn.click();
        const serverOk = await waitFor(() => resultText().indexOf('demasiado largo') !== -1, 12000);
        if (!serverOk) {
            console.error('C7: no apareció el error del servidor; texto=' + resultText());
            return;
        }
        if (endVisible()) {
            console.error('C7: mensaje de éxito visible con error del servidor');
            return;
        }
        console.log('test successful');
        """ + BROWSER_CLOSE
        self.browser_js("/asesoria", code, ready=READY_JS, login=None, timeout=120)
        self.assertEqual(self._lead_count(), before, "Los errores no deben crear leads.")

    def test_browser_success_message_and_lead(self):
        before = self._lead_count()
        self._publish_page_in_transaction()
        code = BROWSER_OPEN + BROWSER_PRELUDE + """
        setField('contact_name', 'Prueba Navegador C7');
        setField('email_from', 'navegador.c7@example.com');
        setField('phone', '+591 70000000');
        setField('description', 'Uso urbano entre semana y viajes cortos.');
        setField('Carga', 'Garaje de casa');
        btn.click();
        const ok = await waitFor(() => endVisible(), 15000);
        if (!ok) {
            console.error('C7: no apareció el mensaje final; texto=' + resultText());
            return;
        }
        if (!form.classList.contains('d-none')) {
            console.error('C7: el formulario no se ocultó tras el éxito');
            return;
        }
        if (endEl.textContent.indexOf('Recibimos tu consulta') === -1) {
            console.error('C7: texto de confirmación inesperado: ' + endEl.textContent);
            return;
        }
        if (endEl.textContent.toLowerCase().indexOf('successfully') !== -1) {
            console.error('C7: mensaje nativo en inglés visible');
            return;
        }
        console.log('test successful');
        """ + BROWSER_CLOSE
        self.browser_js("/asesoria", code, ready=READY_JS, login=None, timeout=120)
        self.env.invalidate_all()
        leads = self.lead_model.search([("email_from", "=", "navegador.c7@example.com")])
        self.assertEqual(len(leads), 1, "El envío en navegador debe crear exactamente un lead.")
        self.assertEqual(self._lead_count() - before, 1)
        self.assertEqual(leads.name, ASESORIA_SUBJECT)
        self.assertEqual(leads.contact_name, "Prueba Navegador C7")
        self.assertIn("Uso urbano entre semana", html2plaintext(leads.description or ""))
        self.assertIn("Garaje de casa", html2plaintext(leads.description or ""))
        self.assertEqual(leads.team_id, self.team)
        self.assertEqual(leads.user_id, self.default_user)
        self.assertEqual(leads.medium_id, self.medium_website)

    def test_browser_focus_first_invalid_and_clear_on_correction(self):
        before = self._lead_count()
        self._publish_page_in_transaction()
        code = BROWSER_OPEN + BROWSER_PRELUDE + """
        setField('contact_name', 'Prueba Foco C7');
        setField('description', 'Uso urbano de prueba para foco y corrección.');
        setField('email_from', '');
        setField('phone', '');
        btn.click();
        const errOk = await waitFor(
            () => resultText().indexOf('correo electrónico o un teléfono') !== -1,
            8000
        );
        if (!errOk) {
            console.error('C7: no apareció el error de canal; texto=' + resultText());
            return;
        }
        if (endVisible()) {
            console.error('C7: mensaje de éxito visible con error de canal');
            return;
        }
        const emailEl = form.querySelector('[name="email_from"]');
        if (document.activeElement !== emailEl) {
            console.error('C7: el foco no está en el primer campo inválido; activo=' +
                (document.activeElement && (document.activeElement.id || document.activeElement.tagName)));
            return;
        }
        if (emailEl.getAttribute('aria-invalid') !== 'true') {
            console.error('C7: el campo inválido no tiene aria-invalid=true');
            return;
        }
        // Corrección: al escribir un correo válido se limpia aria-invalid y el aviso cliente.
        setField('email_from', 'foco.correccion.c7@example.com');
        const cleared = await waitFor(
            () => emailEl.getAttribute('aria-invalid') !== 'true' && resultText() === '',
            4000
        );
        if (!cleared) {
            console.error('C7: aria-invalid o error cliente no se limpiaron; aria-invalid=' +
                emailEl.getAttribute('aria-invalid') + '; texto=' + resultText());
            return;
        }
        btn.click();
        const ok = await waitFor(() => endVisible(), 15000);
        if (!ok) {
            console.error('C7: no apareció el mensaje final tras corregir; texto=' + resultText());
            return;
        }
        console.log('test successful');
        """ + BROWSER_CLOSE
        self.browser_js("/asesoria", code, ready=READY_JS, login=None, timeout=120)
        self.env.invalidate_all()
        leads = self.lead_model.search([
            ("email_from", "=", "foco.correccion.c7@example.com")
        ])
        self.assertEqual(len(leads), 1, "La corrección y envío manual debe crear un solo lead.")
        self.assertEqual(self._lead_count() - before, 1)

    def test_browser_timeout_keeps_fetch_accessible_and_respects_late_success(self):
        before = self._lead_count()
        self._publish_page_in_transaction()
        code = BROWSER_OPEN + BROWSER_PRELUDE + """
        // Tiempo simulado solo en la prueba: se sustituye Date.now para agotar
        // el plazo del sondeo sin esperar los 20 s reales. El código de
        // producción no lee ningún override de reloj.
        const realDateNow = Date.now.bind(Date);
        let fakeNow = realDateNow();
        Date.now = () => fakeNow;

        // Interceptación propia de la prueba para simular un POST colgado y
        // contar envíos. El JS del formulario no debe tocar window.fetch.
        const realFetch = window.fetch.bind(window);
        let postCount = 0;
        let resolvePending = null;
        window.fetch = (input, init) => {
            const url = typeof input === 'string' ? input : (input && input.url) || '';
            if (url.indexOf('/website/form/') !== -1) {
                postCount += 1;
                if (postCount === 1) {
                    return new Promise((resolve, reject) => {
                        resolvePending = () => {
                            realFetch(input, init).then(resolve, reject);
                        };
                    });
                }
            }
            return realFetch(input, init);
        };
        const stuckFetch = window.fetch;

        setField('contact_name', 'Prueba Timeout C7');
        setField('email_from', 'timeout.tardio.c7@example.com');
        setField('phone', '+591 70000000');
        setField('description', 'Uso urbano con POST colgado simulado.');
        btn.click();
        const posted = await waitFor(() => postCount === 1, 6000);
        if (!posted) {
            console.error('C7: no se disparó el POST inicial');
            return;
        }
        if (window.fetch !== stuckFetch) {
            console.error('C7: el JS del formulario modificó window.fetch antes del timeout');
            return;
        }
        // Se agota el plazo de espera: el sondeo debe rendirse sin tocar fetch.
        fakeNow += 25000;
        const uncertainOk = await waitFor(
            () => resultText().indexOf('No recibimos respuesta del servidor') !== -1,
            6000
        );
        if (!uncertainOk) {
            console.error('C7: no apareció el aviso de estado incierto; texto=' + resultText());
            return;
        }
        if (window.fetch !== stuckFetch) {
            console.error('C7: el JS del formulario modificó window.fetch tras el timeout');
            return;
        }
        const resultEl = form.querySelector('#s_website_form_result');
        if (resultEl.getAttribute('role') !== 'alert' ||
            resultEl.getAttribute('aria-live') !== 'assertive') {
            console.error('C7: aviso de estado incierto sin role=alert/aria-live=assertive');
            return;
        }
        if (document.activeElement !== resultEl) {
            console.error('C7: el foco no quedó en el aviso de estado incierto');
            return;
        }
        if (resultEl.textContent.indexOf('Recarga la página') === -1) {
            console.error('C7: el aviso no indica la recuperación manual: ' + resultEl.textContent);
            return;
        }
        if (endVisible() || form.classList.contains('d-none')) {
            console.error('C7: se mostró éxito o se ocultó el formulario tras el timeout');
            return;
        }
        if (form.dataset.vntUncertain !== '1') {
            console.error('C7: falta marca de estado incierto');
            return;
        }
        // Margen para detectar un reenvío automático que no debe ocurrir.
        await sleep(700);
        if (postCount !== 1) {
            console.error('C7: hubo reenvío automático tras el timeout; POST=' + postCount);
            return;
        }
        // Clic manual durante el estado incierto: no debe forzar otro POST.
        btn.click();
        await sleep(500);
        if (postCount !== 1) {
            console.error('C7: el clic en estado incierto forzó otro POST; POST=' + postCount);
            return;
        }
        if (resultText().indexOf('No recibimos respuesta del servidor') === -1) {
            console.error('C7: se perdió el aviso de estado incierto tras el clic');
            return;
        }
        // Éxito nativo tardío: la respuesta pendiente se resuelve ahora y debe
        // respetarse sin otro POST.
        if (!resolvePending) {
            console.error('C7: no quedó una petición pendiente por resolver');
            return;
        }
        resolvePending();
        const ok = await waitFor(() => endVisible(), 15000);
        if (!ok) {
            console.error('C7: no se respetó el éxito nativo tardío; texto=' + resultText());
            return;
        }
        if (endEl.textContent.indexOf('Recibimos tu consulta') === -1) {
            console.error('C7: confirmación inesperada tras éxito tardío: ' + endEl.textContent);
            return;
        }
        if (!form.classList.contains('d-none')) {
            console.error('C7: el formulario no se ocultó con el éxito nativo tardío');
            return;
        }
        // El vigía tardío del JS limpia el estado incierto en su siguiente
        // tick (150 ms): se espera la limpieza con un límite breve y explícito.
        const successCleared = await waitFor(
            () => form.dataset.vntUncertain !== '1',
            2000
        );
        if (!successCleared) {
            console.error('C7: la marca de estado incierto no se limpió tras el éxito tardío');
            return;
        }
        if (form.dataset.vntUncertain === '1') {
            console.error('C7: la marca de estado incierto permaneció tras el éxito');
            return;
        }
        if (window.fetch !== stuckFetch) {
            console.error('C7: el JS del formulario modificó window.fetch al recuperarse');
            return;
        }
        if (postCount !== 1) {
            console.error('C7: el éxito tardío provocó otro POST; POST=' + postCount);
            return;
        }
        console.log('test successful');
        """ + BROWSER_CLOSE
        self.browser_js("/asesoria", code, ready=READY_JS, login=None, timeout=120)
        self.env.invalidate_all()
        leads = self.lead_model.search([
            ("email_from", "=", "timeout.tardio.c7@example.com")
        ])
        self.assertEqual(len(leads), 1, "El éxito nativo tardío debe crear un solo lead.")
        self.assertEqual(self._lead_count() - before, 1)

    def test_browser_timeout_manual_reload_is_explicit_recovery(self):
        before = self._lead_count()
        self._publish_page_in_transaction()
        code = BROWSER_OPEN + BROWSER_PRELUDE + """
        // Tiempo simulado solo en la prueba (el código de producción no lee
        // ningún override de reloj).
        const realDateNow = Date.now.bind(Date);
        let fakeNow = realDateNow();
        Date.now = () => fakeNow;
        const realFetch = window.fetch.bind(window);
        let postCount = 0;
        let rejectPending = null;
        window.fetch = (input, init) => {
            const url = typeof input === 'string' ? input : (input && input.url) || '';
            if (url.indexOf('/website/form/') !== -1) {
                postCount += 1;
                if (postCount === 1) {
                    // POST que no responde mientras dura la espera; luego se
                    // rechaza para simular la caída de la conexión.
                    return new Promise((resolve, reject) => {
                        rejectPending = () => reject(new TypeError('conexión perdida simulada'));
                    });
                }
            }
            return realFetch(input, init);
        };
        const stuckFetch = window.fetch;

        setField('contact_name', 'Prueba Recarga C7');
        setField('email_from', 'recarga.manual.c7@example.com');
        setField('phone', '+591 70000000');
        setField('description', 'Uso urbano con POST colgado y recarga manual.');
        btn.click();
        const posted = await waitFor(() => postCount === 1, 6000);
        if (!posted) {
            console.error('C7: no se disparó el POST inicial');
            return;
        }
        if (window.fetch !== stuckFetch) {
            console.error('C7: el JS del formulario modificó window.fetch');
            return;
        }
        fakeNow += 25000;
        const uncertainOk = await waitFor(
            () => resultText().indexOf('No recibimos respuesta del servidor') !== -1,
            6000
        );
        if (!uncertainOk) {
            console.error('C7: no apareció el aviso de estado incierto; texto=' + resultText());
            return;
        }
        if (window.fetch !== stuckFetch) {
            console.error('C7: el JS del formulario modificó window.fetch tras el timeout');
            return;
        }
        btn.click();
        await sleep(500);
        if (postCount !== 1) {
            console.error('C7: se forzó un POST tras el timeout; POST=' + postCount);
            return;
        }
        if (endVisible()) {
            console.error('C7: se mostró éxito falso tras el timeout');
            return;
        }
        // La conexión cae más tarde: el error nativo prevalece, se limpia el
        // estado incierto y no se muestra éxito ni se reenvía.
        if (!rejectPending) {
            console.error('C7: no quedó una petición pendiente por resolver');
            return;
        }
        rejectPending();
        const nativeErrOk = await waitFor(
            () => resultText().length > 0 &&
                resultText().indexOf('No recibimos respuesta del servidor') === -1,
            6000
        );
        if (!nativeErrOk) {
            console.error('C7: el error nativo tardío no se reflejó; texto=' + resultText());
            return;
        }
        if (endVisible()) {
            console.error('C7: se mostró éxito falso tras el error nativo tardío');
            return;
        }
        // Igual que en el éxito tardío: la limpieza la hace el vigía en su
        // siguiente tick; se aguarda de forma acotada antes de comprobarla.
        const errorCleared = await waitFor(
            () => form.dataset.vntUncertain !== '1',
            2000
        );
        if (!errorCleared) {
            console.error('C7: la marca de estado incierto no se limpió tras el error tardío');
            return;
        }
        if (form.dataset.vntUncertain === '1') {
            console.error('C7: la marca de estado incierto permaneció tras el error tardío');
            return;
        }
        if (window.fetch !== stuckFetch) {
            console.error('C7: el JS del formulario modificó window.fetch al recibir el error tardío');
            return;
        }
        if (postCount !== 1) {
            console.error('C7: el error tardío provocó otro POST; POST=' + postCount);
            return;
        }
        console.log('test successful');
        """ + BROWSER_CLOSE
        self.browser_js("/asesoria", code, ready=READY_JS, login=None, timeout=120)

        # Recuperación explícita: recargar manualmente /asesoria y enviar de nuevo.
        reload_code = BROWSER_OPEN + BROWSER_PRELUDE + """
        setField('contact_name', 'Prueba Recarga C7');
        setField('email_from', 'recarga.manual.c7@example.com');
        setField('phone', '+591 70000000');
        setField('description', 'Uso urbano tras recargar manualmente.');
        btn.click();
        const ok = await waitFor(() => endVisible(), 15000);
        if (!ok) {
            console.error('C7: no se pudo enviar tras la recarga manual; texto=' + resultText());
            return;
        }
        if (endEl.textContent.indexOf('Recibimos tu consulta') === -1) {
            console.error('C7: confirmación inesperada tras recarga manual: ' + endEl.textContent);
            return;
        }
        console.log('test successful');
        """ + BROWSER_CLOSE
        self.browser_js("/asesoria", reload_code, ready=READY_JS, login=None, timeout=120)
        self.env.invalidate_all()
        leads = self.lead_model.search([
            ("email_from", "=", "recarga.manual.c7@example.com")
        ])
        self.assertEqual(len(leads), 1, "La recarga manual debe permitir un único envío nuevo.")
        self.assertEqual(self._lead_count() - before, 1)

    def test_browser_double_click_creates_single_lead(self):
        before = self._lead_count()
        self._publish_page_in_transaction()
        code = BROWSER_OPEN + BROWSER_PRELUDE + """
        setField('contact_name', 'Prueba Doble Clic C7');
        setField('email_from', 'dobleclic.c7@example.com');
        setField('phone', '+591 70000000');
        setField('description', 'Prueba sintética de doble clic en el envío.');
        btn.click();
        await sleep(30);
        btn.click();
        await sleep(30);
        btn.click();
        const ok = await waitFor(() => endVisible(), 15000);
        if (!ok) {
            console.error('C7: no apareció el mensaje final tras doble clic; texto=' + resultText());
            return;
        }
        if (endEl.textContent.indexOf('Recibimos tu consulta') === -1) {
            console.error('C7: texto de confirmación inesperado tras doble clic');
            return;
        }
        console.log('test successful');
        """ + BROWSER_CLOSE
        self.browser_js("/asesoria", code, ready=READY_JS, login=None, timeout=120)
        self.env.invalidate_all()
        leads = self.lead_model.search([("email_from", "=", "dobleclic.c7@example.com")])
        self.assertEqual(len(leads), 1, "El doble clic en la misma página debe crear un solo lead.")
        self.assertEqual(self._lead_count() - before, 1)
