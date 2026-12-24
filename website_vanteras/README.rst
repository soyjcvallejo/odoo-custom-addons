=========================
Vanteras Motors · Portada
=========================

Módulo de sitio web de **Open Support** para VANTERAS Motors. Crea la página
nativa editable ``/vanteras`` con la portada cinematográfica (propuesta B),
las páginas interiores editables ``/electrico-o-hibrido`` (guía de tecnologías)
y ``/como-importamos`` (proceso de importación) y sus estilos propios, sin
tocar el núcleo de Odoo.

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
foto servida desde el campo del sitio y el uso de ``/vanteras`` como inicio.
Las páginas interiores se cubren en ``tests/test_guia_importacion.py``: URL y
publicación sin indexación, contenido comparativo, enlaces internos y a
``/#vnt-contacto``, ausencia de enlaces desde ``/``, contacto desde la compañía,
render sin datos de contacto y ciclo real del editor web (editar, guardar y
recargar) sobre la guía.

Mantenimiento
=============

- Estilos: ``static/src/scss/website_vanteras.scss``, acotados bajo
  ``.vnt-page`` (portada) y ``.vnt-page--doc`` (páginas interiores) para no
  afectar otras páginas.
- Plantilla y páginas: ``views/website_vanteras_templates.xml``.
- Campos de imagen: ``models/website.py``.
- Sin controladores ni JavaScript propios.

Licencia
========

GPL-3, según la licencia del repositorio. Ver ``LICENSE``.
