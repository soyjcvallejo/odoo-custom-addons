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

Configuración previa recomendada
================================

En el sitio (``website``), definir el equipo y el responsable por defecto antes
de usar la página. El módulo no modifica esa configuración global ni permisos.
El aviso de privacidad debe aprobarse antes de publicar o enlazar la página.

Límites conocidos (no prometer más)
===================================

- La página en borrador no es control de acceso: ``/website/form/crm.lead`` es
  público mientras exista ``website_crm``. Un POST directo puede crear leads.
- No hay deduplicación global. Un envío válido crea un lead; dos pestañas, un
  POST directo o un reintento tras un corte pueden crear más de uno.
- El bloqueo de doble clic es del navegador; no es idempotencia de servidor.
- Los campos personalizados enviados por POST se acumulan en la descripción
  según el comportamiento nativo; no hay límite de tasa ni antispam propio.
- La página no publica datos personales predefinidos ni añade analítica o
  píxeles. Si se configura reCAPTCHA en el sitio, su script externo es el
  comportamiento nativo de Odoo.

Licencia
========

GPL-3. Ver ``LICENSE``. Autor: Open Support.
