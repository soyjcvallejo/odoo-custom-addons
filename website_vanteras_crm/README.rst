===============
Vanteras CRM
===============

Módulo puente opcional de Open Support para VANTERAS Motors. Depende de
``website_vanteras`` y ``website_crm``; no se instala automáticamente.

C7–C9 (propuesta local)
=======================

- Añade la página editable ``/asesoria`` como borrador (``is_published=False``),
  no indexada (``website_indexed=False``) y sin enlaces desde la portada ni los
  menús.
- Usa el snippet nativo ``s_website_form`` contra ``/website/form/crm.lead``
  (mecanismo de ``website_crm``), sin endpoint propio.
- Campos: nombre, correo y/o teléfono (al menos uno), uso y recorrido
  obligatorios; carga opcional. El asunto fijo ``Solicitud de asesoría web``
  viaja en un campo oculto del modelo.
- Valida en el servidor el formulario identificado por ese asunto. Si se envía
  desde ``/asesoria``, descarta ``team_id`` y ``user_id`` recibidos por POST
  para que la asignación salga de ``website.crm_default_team_id`` y
  ``website.crm_default_user_id``. El origen UTM y el medio «Website» siguen el
  flujo nativo.
- Mejora progresiva en JavaScript: canal de contacto mínimo, bloqueo del doble
  clic accidental y anuncio accesible de errores y confirmación.

Política de formularios web de CRM por sitio
=============================================

- Campo ``website.vanteras_crm_form_policy`` con tres opciones, configurable
  por sitio en Ajustes de Website:
- ``native`` (predeterminado): conserva el comportamiento nativo de Odoo y no
  afecta a otros sitios.
- ``blocked``: rechaza todo POST web a ``crm.lead`` en el sitio seleccionado
  antes de extraer datos o crear registros, incluso si ``/asesoria`` está
  publicada.
- ``published``: admite el POST web a ``crm.lead`` solo si ``/asesoria`` es
  pública y está publicada para ese sitio. La copia específica del sitio
  prevalece explícitamente sobre la página genérica (sin sitio), aunque la
  copia del sitio esté en borrador, inactiva, con contraseña, restringida por
  grupos, solo para conectados o programada para una fecha futura. Nunca se
  acepta la página de otro sitio. El control solo devuelve un booleano y no
  eleva permisos fuera de esa comprobación.
- El control vive en el controlador de ``website_vanteras_crm`` y se aplica
  únicamente al modelo ``crm.lead`` del sitio actual. No modifica el booleano
  global ``ir.model.website_form_access``, ni el alta manual de leads en el
  backend, ni otros formularios (``mail.mail``, ``res.partner``, etc.), ni las
  rutas de autenticación. El rechazo devuelve un JSON de error en español sin
  crear lead, visitante, adjunto ni correo.
- El sitio VANTERAS de ``devel`` queda en ``blocked``; el resto de sitios
  nuevos permanece en ``native``. La activación en producción es manual y la
  hace JC tras respaldar el valor previo.

Configuración previa recomendada
================================

En el sitio (``website``), definir el equipo y el responsable por defecto antes
de usar la página. El módulo no modifica esa configuración global ni permisos.
El aviso de privacidad debe aprobarse antes de publicar o enlazar la página.

Límites conocidos (no prometer más)
===================================

- La página en borrador por sí sola no es control de acceso; el control
  efectivo es la política por sitio (``blocked`` o ``published``). Sin ella,
  ``/website/form/crm.lead`` es público mientras exista ``website_crm``.
- En modo ``published``, una copia del sitio en borrador, inactiva, protegida
  por contraseña, restringida por grupos, solo para conectados o programada
  para el futuro impide la recepción aunque exista una página genérica
  publicada; la copia del sitio siempre prevalece.
- La política es por sitio: si se añaden otros sitios, cada uno debe decidir su
  propio valor; un sitio en ``native`` conserva la recepción nativa.
- No hay deduplicación global. Un envío válido crea un lead; dos pestañas, un
  POST directo o un reintento tras un corte pueden crear más de uno cuando la
  política lo permite.
- El bloqueo de doble clic es del navegador; no es idempotencia de servidor.
- Los campos personalizados enviados por POST se acumulan en la descripción
  según el comportamiento nativo; no hay límite de tasa ni antispam propio.
- La página no publica datos personales predefinidos ni añade analítica o
  píxeles. Si se configura reCAPTCHA en el sitio, su script externo es el
  comportamiento nativo de Odoo.

Licencia
========

GPL-3. Ver ``LICENSE``. Autor: Open Support.
