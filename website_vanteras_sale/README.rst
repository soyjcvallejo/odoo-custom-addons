====================================
Vanteras Motors · Lista de deseos
====================================

Addon puente **opcional** de **Open Support** para Odoo/OCB 20 que hace que la
página ``/shop/wishlist`` respete el mismo acceso de tienda que ``/shop``:

- Sitio con ``website.ecommerce_access = 'logged_in'`` y visitante anónimo:
  ``GET /shop/wishlist`` responde **303** a ``/web/login?redirect=/shop/wishlist``
  (mismo patrón que ``/shop``).
- Sitio en ``everyone`` o con cualquier usuario conectado (interno, portal o
  cliente): la página responde **200** con el comportamiento nativo.

.. contents::
   :local:

Por qué existe
==============

En OCB 20, ``website.ecommerce_access`` y ``website.has_ecommerce_access()`` se
aplican a ``/shop``, productos y carrito, pero
``website_sale/controllers/wishlist.py`` no consulta esa opción: el enlace y el
menú se ocultan de forma nativa, pero la ruta directa ``/shop/wishlist`` sigue
en 200 para anónimos. No se localizó una opción nativa más simple que cubra el
acceso directo sin ``website.rewrite`` (global, también bloquearía a empleados y
clientes) ni tocar OCB.

Alcance mínimo y límites
========================

- Solo hereda el controlador ``ProductWishlist`` y sobreescribe
  ``shop_wishlist`` con ``@route()`` sin redefinir parámetros; la decisión usa
  únicamente ``self.env.website.has_ecommerce_access()``.
- La ruta heredada del método ``shop_wishlist`` reutiliza su tipo y dirección
  originales; el addon no redefine rutas ni añade endpoints. Las rutas JSON de
  deseos (``/shop/wishlist/add``, ``/shop/wishlist/remove/<id>``,
  ``/shop/wishlist/get_product_ids``) y ``/shop/add/stock_notification``
  conservan su comportamiento nativo, igual que las plantillas, menús, sitemap,
  datos, ajustes de sitio y ``website.rewrite``.
- Sin ``sudo`` y sin leer valores del cliente para construir la redirección.
- ``website_vanteras`` conserva su dependencia única de ``website``. Este addon
  es independiente, no se instala por defecto (``auto_install = False``) y
  declara ``depends = ["website_sale", "website_vanteras"]``.
- No modifica OCB ni requiere cambios en ``addons.yaml``, ``repos.yaml`` ni
  ``website_vanteras``.
- Reversible: desinstalar el addon antes de retirar su código devuelve el
  comportamiento nativo (200 anónimo). No hay datos ni ajustes que revertir.

Pruebas del módulo
==================

.. code-block:: bash

    odoo-bin -d <base_de_pruebas> -i website_vanteras_sale --test-tags /website_vanteras_sale --stop-after-init

El comando anterior es solo de desarrollo; en producción el módulo se instala
desde *Aplicaciones*. Las pruebas ``HttpCase`` transaccionales
(``@tagged("post_install", "-at_install")``) se ejecutaron con resultado
satisfactorio y verifican:

- anónimo + ``logged_in`` → 303 a login;
- anónimo + ``everyone`` → 200;
- usuario interno ficticio (creado en la transacción con ``new_test_user``) +
  ``logged_in`` → 200.

No usan usuarios reales ni persisten cambios en el sitio.

Licencia
========

GPL-3, según la licencia del repositorio. Ver ``LICENSE``.
