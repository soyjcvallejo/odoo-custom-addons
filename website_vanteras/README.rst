=========================
Vanteras Motors · Portada
=========================

Módulo de sitio web de **Open Support** para VANTERAS Motors. Crea la página
nativa editable ``/vanteras`` con la portada cinematográfica (propuesta B),
las páginas interiores editables ``/electrico-o-hibrido`` (guía de tecnologías)
y ``/como-importamos`` (proceso de importación), las páginas editables
``/nosotros`` y ``/contacto`` y sus estilos propios, sin tocar el núcleo de
Odoo.

.. contents::
   :local:

Uso
===

Tras instalar el módulo queda disponible la página ``/vanteras``:

- Es un ``website.page`` nativo: se publica, se edita desde el editor web
  (botón *Editar*) y se comporta como cualquier página del sitio.
- Se crea dentro de ``<data noupdate="1">``, por lo que las ediciones del
  cliente y los cambios de contenido se conservan al actualizar el módulo.
- La página no muestra la cabecera ni el pie predeterminados del sitio
  (``header_visible`` y ``footer_visible`` en ``False``); la cabecera y el pie
  visibles forman parte del contenido editable de la propia página.
- Para usarla como página de inicio: *Sitio web → Configuración → Página de
  inicio* y escribir ``/vanteras`` (campo ``website.homepage_url``).

Páginas interiores (bloque C1–C5)
=================================

``/electrico-o-hibrido`` y ``/como-importamos`` son también ``website.page``
nativos, editables desde el editor web y creados dentro de ``<data noupdate="1">``:

- **Guía** (``/electrico-o-hibrido``): compara eléctrico, híbrido convencional e
  híbrido enchufable en ciudad, carga y viajes, con ejemplos de uso y una lista
  de preguntas previas. No recomienda marcas ni modelos.
- **Proceso** (``/como-importamos``): pasos de la importación bajo pedido desde
  China a Santa Cruz de la Sierra, qué preguntar antes de pagar (costos,
  exclusiones, vigencia y responsabilidades), preguntas frecuentes y bloque
  «Quiénes somos» con el contacto leído de la compañía.

Ambas se enlazan entre sí, a ``/`` y a ``/#vnt-contacto``. Se publican por URL
pero **no se indexan** (``website_indexed = False``) y no están vinculadas desde
la portada ni desde menús. Tampoco muestran la cabecera ni el pie estándar del
sitio: usan una cabecera grafito y un pie propios, con el logo del sitio y el
contacto de la compañía.

Páginas de empresa y contacto (bloque 12)
=========================================

``/nosotros`` y ``/contacto`` son ``website.page`` nativos, editables desde el
editor web y creados dentro de ``<data noupdate="1">``:

- **Nosotros** (``/nosotros``): importación bajo pedido de vehículos de origen
  chino a Santa Cruz de la Sierra, oferta inicial de city cars, sedanes y SUV,
  asesoramiento según uso y recorridos y gestión integral, con el alcance, los
  costos y la vigencia por escrito en la cotización. Sin testimonios, plazos,
  garantías, taller, stock ni afiliaciones no documentadas.
- **Contacto** (``/contacto``): canales dinámicos de la compañía (WhatsApp,
  teléfono, correo y dirección), con WhatsApp contextual prellenado que el
  visitante revisa antes de enviar, sin envío automático. No incluye formulario,
  trackers ni enlace a mapas mientras no haya una ubicación verificada.

Ambas se publican por URL, **no se indexan** y no se enlazan desde menús. Usan
la misma cabecera y pie interiores que la guía y el proceso. El contacto se lee
de ``website.company_id``; la dirección solo se muestra si hay calle, calle 2 o
ciudad, y se limpian puntos y comas finales sin alterar ``res.company``. La
sección de contacto y el pie se ocultan cuando falta el dato correspondiente.

Navegación integrada (bloque 12)
================================

Las cinco páginas editables comparten una navegación propia dentro de su
contenido QWeb (sin JavaScript ni menús nativos):

- **Inicio** mediante el logo de cabecera (``href="/"``) con nombre accesible
  ``Inicio · <nombre del sitio>``.
- **Guía de compra** a ``/electrico-o-hibrido``, **Cómo importamos** a
  ``/como-importamos``, **Nosotros** a ``/nosotros`` y **Contacto** a
  ``/contacto``. La sección activa lleva ``aria-current="page"``.
- **WhatsApp destacado** con el teléfono de la compañía y un mensaje
  contextual prellenado distinto por página (``quote_plus``), abierto en otra
  pestaña; el visitante revisa el texto antes de enviar. Si falta el teléfono,
  el botón no se renderiza.
- No se enlazan Vehículos, ``/asesoria``, la tienda ni páginas sin contenido.
  Se conservan las anclas heredadas (``#vnt-contacto``, ``#vnt-importacion``,
  ``#vnt-costos``, etc.). El redirect de ``/contactus`` es configuración del
  sitio, no del módulo; las pruebas lo crean en la transacción si no existe.

La migración ``migrations/20.0.1.5.0/post-nav-pages.py`` actualiza las bases ya
instaladas: sustituye solo el bloque ``<header>`` de las cinco plantillas (y sus
copias de sitio), idioma por idioma, con verificación reversible e idempotencia;
las ediciones ajenas a la cabecera se conservan y los idiomas personalizados,
ambiguos o no textuales se omiten y registran. La migración no escribe
respaldos; antes de aplicarla en una base existente conviene guardar fuera de
Git las vistas afectadas. La versión del módulo es ``20.0.1.5.0``.


Contacto y marca
================

El módulo no incluye imágenes, fuentes ni datos de contacto reales:

- **Logo**: se sirve dinámicamente el logo del sitio
  (``/web/image/website/<ID>/logo``) en cabecera y pie. Se configura en
  *Sitio web → Configuración → Logo*.
- **Teléfono, WhatsApp, correo y dirección**: se leen en QWeb de la compañía
  del sitio (``website.company_id``). Se configuran en *Ajustes → Compañías*.
  El enlace de WhatsApp se arma concatenando ``https://wa.me/`` con los dígitos
  ASCII del teléfono y el enlace telefónico usa ``tel:`` con el número en
  formato internacional (``+`` y dígitos). Si falta un dato, el bloque
  correspondiente no se muestra (no se generan enlaces vacíos).
- **Foto de portada**: campo binario ``vanteras_hero_image`` del modelo
  ``website`` (y texto alternativo opcional ``vanteras_hero_image_alt``), ambos
  editables en el formulario del sitio (*Sitio web → Configuración*). Se sirve
  por ``/web/image/website/<ID>/vanteras_hero_image``; si no está definida se
  muestra el marcador de posición de Odoo (``/web/static/img/placeholder.png``).

Configurar logo y foto por ORM (entorno local/pruebas)
------------------------------------------------------

.. code-block:: python

    from odoo.tools.binary import BinaryBytes

    website = env["website"].search([], limit=1)
    website.write({
        "logo": BinaryBytes(open("/ruta/logo-motors.png", "rb").read()),
        "vanteras_hero_image": BinaryBytes(open("/ruta/foto-b.jpg", "rb").read()),
        "vanteras_hero_image_alt": "Imagen conceptual de un vehículo eléctrico e híbrido",
    })
    env.cr.commit()

También puede hacerse con ``odoo-bin shell`` sobre la base de pruebas. No se
configuran desde *Ajustes → Técnico → Parámetros del sistema*; lo recomendable
es hacerlo con la API ORM o desde el formulario del sitio.

Tipografía
==========

Los estilos usan ``"IBM Plex Sans"`` si está instalada en el equipo del
visitante y caen a ``"Helvetica Neue", Arial, sans-serif``. No se carga ninguna
fuente externa ni se versionan archivos de fuente en el repositorio.

Pruebas del módulo
==================

.. code-block:: bash

    odoo-bin -d <base_de_pruebas> -i website_vanteras --test-tags /website_vanteras --stop-after-init

Las pruebas verifican la configuración de la página, ``noupdate``, el render
con datos de compañía ficticios, el comportamiento sin datos de contacto, la
foto servida desde el campo del sitio y la disponibilidad de ``/vanteras``
como página nativa (y como inicio si el sitio lo configura).
Las páginas interiores se cubren en ``tests/test_guia_importacion.py``: URL y
publicación sin indexación, contenido comparativo, enlaces internos y a
``/#vnt-contacto``, ausencia de enlaces desde ``/``, contacto desde la compañía,
render sin datos de contacto y ciclo real del editor web (editar, guardar y
recargar) sobre la guía. Las páginas ``/nosotros`` y ``/contacto`` se cubren en
``tests/test_paginas_contacto.py``: configuración y ``noupdate``, render
anónimo sin indexar, contenido editorial, contacto dinámico, WhatsApp contextual
prellenado, ausencia de formulario/trackers/DEMO, dirección limpia, edición web
real y lectura móvil a 390 px sin desbordamiento. La navegación integrada se
cubre en ``tests/test_navegacion_cinco_paginas.py``: cabecera común y accesible
en las cinco páginas, destinos aprobados, WhatsApp dinámico y contextual,
anclas preservadas, rewrite de ``/contactus`` creado en transacción y aislado
de la página de muestra, ``noindex`` en las páginas interiores, tienda
restringida solo si ``website_sale`` está instalado, ``/vanteras`` real y ``/``
con ``homepage_url`` configurado en transacción; idempotencia y preservación de
ediciones de la migración 20.0.1.5.0 (``already_migrated`` en nivel INFO); y
lectura real en navegador a 360, 390, 768 y 1440 px sin desbordes ni
superposiciones, con enlaces enfocables por teclado y reglas
``:focus-visible``. Las pruebas simulan y restauran dentro de la transacción la
configuración nativa del sitio (homepage, dominio, logo, teléfono, dirección,
idioma, rewrite y acceso a tienda) sin alterar la configuración persistente.

Mantenimiento
=============

- Estilos: ``static/src/scss/website_vanteras.scss``, acotados bajo
  ``.vnt-page`` (portada) y ``.vnt-page--doc`` (páginas interiores) para no
  afectar otras páginas.
- Plantilla y páginas: ``views/website_vanteras_templates.xml``.
- Migraciones de vistas editables: ``migrations/<versión>/post-*.py``; la
  navegación integrada corresponde a ``20.0.1.5.0/post-nav-pages.py``.
- Campos de imagen: ``models/website.py``.
- Sin controladores ni JavaScript propios.

Licencia
========

GPL-3, según la licencia del repositorio. Ver ``LICENSE``.
