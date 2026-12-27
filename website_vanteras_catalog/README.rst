=====================================
Vanteras Motors · Catálogo por modelo
=====================================

Propuesta privada integrada como addon **opcional** de **Open Support** para
Odoo/OCB 20. Agrupa el listado de ``/shop`` por modelo de vehículo antes de
paginar y, en la ficha nativa del vehículo, ofrece un selector de versiones y
las especificaciones de la versión actual. Todo se controla con un interruptor
por sitio desactivado de forma predeterminada.

.. contents::
   :local:

Alcance
========

- Hereda el controlador ``WebsiteSale`` y sobrescribe
  ``_shop_lookup_products``, ``_prepare_product_values``,
  ``_get_search_order``, ``_get_search_options`` y
  ``_shop_get_query_url_kwargs``. No redefine rutas ni añade endpoints.
- En el listado llama primero a ``super()`` para conservar sin cambios el
  dominio nativo del sitio y del usuario, el texto de búsqueda, la categoría,
  los atributos y las etiquetas. En el sitio con opt-in neutraliza los
  parámetros de precio (``min_price``/``max_price``), el control de rango y la
  ordenación por ``list_price``, incluidos los parámetros explícitos; conserva
  las órdenes no monetarias y el resto de filtros. El sitio sin opt-in mantiene
  el filtro de precio, el rango y el orden nativos.
- Con ``website.vanteras_catalog_group_by_model`` activo, devuelve un
  representante por ``vehicle_model_id``: el primer ``product.template`` de cada
  modelo en el orden nativo. Los productos sin modelo de vehículo se conservan
  como tarjetas independientes.
- Ajusta ``product_count`` al número de elementos agrupados, de modo que el
  paginador, los recortes por página, el recuento de la tienda y el resto del
  flujo de ``shop()`` trabajan ya sobre la lista agrupada. La paginación nunca
  separa versiones de un mismo modelo entre páginas.
- No modifica ``website.ecommerce_access`` ni los permisos; no usa ``sudo``; no
  introduce campos de aprobación, estados ni roles.
- No oculta precios con CSS. Con el opt-in activo, extiende el cálculo web del
  precio y ``_prevent_product_sale`` para que los vehículos del sitio funcionen
  como catálogo solo cotización. El precio web de esos vehículos pasa a cero
  únicamente en la petición frontend del sitio con opt-in, de modo que las
  plantillas nativas de OCB oculten importes y compra. Además, la tarjeta del
  listado hereda ``website_sale.products_item`` con un cambio QWeb mínimo para
  tratar ``hide_price`` como verdadero en vehículos solo cotización incluso con
  ``website.prevent_sale=False``; conserva el CTA nativo y no afecta a productos
  sin modelo, sitios sin opt-in ni a la ficha. Conserva el generador
  JSON-LD nativo de OCB y solo aplica la excepción puntual autorizada en 9.3 B:
  ``product.product._prepare_jsonld_vals`` retira la clave ``offers`` de las
  variantes de vehículos sujetos a solo cotización en el sitio habilitado;
  véase «SEO nativo y excepción 9.3 B». No se alteran las tarifas persistentes,
  los precios internos de Ventas ni el cálculo global de producto. Los
  productos sin ``vehicle_model_id`` y los sitios sin opt-in mantienen el
  comportamiento nativo. La analítica se trata por separado.

Catálogo solo cotización
========================

Con ``website.vanteras_catalog_group_by_model`` activo, cualquier plantilla de
vehículo (``vehicle_model_id``) aplicable al sitio se considera solo cotización,
aunque el cliente tenga una tarifa propia de sitio o la variante sume un
``price_extra`` de color. La regla se implementa en:

- ``website._vanteras_catalog_is_quote_only_product``: opt-in por sitio,
  limitado a vehículos aplicables a ese sitio.
- ``website._prevent_product_sale``: devuelve ``True`` para esos vehículos
  aunque su precio no sea cero.
- ``product.template._get_sales_prices`` y
  ``_get_additional_combination_info``: en la petición frontend del sitio con
  opt-in devuelven precio web ``0.0``, ``hide_price`` y ``prevent_sale`` para
  esos vehículos, sin modificar las tarifas persistentes. ``_website_show_quick_add``
  y ``product.product._is_add_to_cart_allowed`` bloquean la compra rápida y el
  carrito; ``sale.order.line._check_validity`` rechaza líneas heredadas en
  pedidos web. Fuera de la presentación web, el cálculo nativo de tarifas y
  ventas no se altera.
- ``views/product_templates.xml`` hereda ``website_sale.products_item`` para
  que la tarjeta de un vehículo solo cotización no muestre importe ni un
  «0,00»/«Gratis» ficticio aunque ``website.prevent_sale`` esté desactivado,
  sin CSS y conservando el botón de contacto nativo. Los productos que no son
  vehículos y los sitios sin opt-in mantienen la tarjeta nativa con precio y
  compra.

Neutralización de precios en /shop
==================================

Con ``website.vanteras_catalog_group_by_model`` activo, el listado no debe
permitir inferir los precios internos de ``list_price``. El servidor y la
presentación del sitio habilitado aplican estas reglas:

- ``_get_search_options`` reduce ``min_price`` y ``max_price`` a cero antes de
  buscar, de modo que los parámetros explícitos de la URL no filtran por
  ``list_price``. El resto de filtros (texto, categoría, atributos, etiquetas)
  se conserva.
- ``is_view_active("website_sale.filter_products_price")`` devuelve ``False``
  en el sitio con opt-in: no se calculan ni se renderizan los extremos del
  rango ni el control «Price Range»/«Rango de precio», aunque la vista nativa
  esté activa.
- ``_get_product_sort_mapping`` retira las opciones de orden por precio y
  ``_get_search_order`` sustituye cualquier orden monetario, explícito o
  configurado como predeterminado del sitio, por el orden no monetario
  ``website_sequence asc``. Las órdenes no monetarias (destacado, novedades,
  nombre) siguen funcionando.
- ``_shop_get_query_url_kwargs`` y la paginación no propagan
  ``min_price``/``max_price`` ni órdenes por ``list_price`` en los enlaces.

Límites reales de esta neutralización:

- Aplica únicamente a ``/shop`` (incluido ``/shop/reload`` y sus páginas) en el
  sitio con opt-in. El mismo sitio con ``vanteras_catalog_group_by_model=False``
  conserva el filtro, el rango y la ordenación nativos por precio.
- No modifica tarifas, ``list_price``, el backend, Ventas, el portal ni los
  presupuestos; esos contextos conservan sus importes internos.
- No altera otras rutas nativas fuera de ``/shop`` (por ejemplo búsqueda global,
  deseos, feed de producto o comparador), que siguen su comportamiento nativo.
- No añade CSS, rutas, endpoints ni campos de configuración nuevos.

Así se reutilizan el bloqueo de compra y el CTA de contacto nativos de OCB sin
editar sus métodos. La omisión de ``offers`` en el JSON-LD de esos vehículos la
aplica la excepción 9.3 B sobre la salida nativa (véase «SEO nativo y excepción
9.3 B»). En la ficha de un vehículo en modo catálogo, el CTA nativo
«Contact Us» se sustituye por un único enlace «Solicitar cotización» hacia
WhatsApp; los productos que no son vehículos y los sitios sin opt-in conservan
el enlace nativo.

SEO nativo y excepción 9.3 B
============================

La decisión 9.3 B mantiene el generador JSON-LD nativo de OCB 20 y autoriza una
única excepción puntual: retirar ``offers`` del JSON-LD de las variantes de
vehículos sujetos a solo cotización en el sitio habilitado, sin módulo SEO
adicional ni JSON-LD propio.

La excepción se implementa en ``product.product._prepare_jsonld_vals``:

- llama primero a ``super()`` y conserva el diccionario nativo completo
  (``@type``, ``@id``, ``name``, ``url``, ``image``, descripción, SKU, GTIN,
  propiedades y las variantes del ``ProductGroup``);
- resuelve el sitio igual que OCB: ``env.website`` o, en su defecto, el
  ``host_id`` del contexto;
- solo si hay sitio y ``website._vanteras_catalog_is_quote_only_product(self)``
  devuelve una copia del diccionario sin la clave ``offers``; en cualquier otro
  caso devuelve el resultado nativo intacto;
- no consulta ni modifica tarifas, precios, ``prevent_sale`` ni
  ``request.pricelist``; no cambia URLs, sitemap, metadatos ni otros productos.

Con el opt-in activo, las variantes de vehículos publicados del sitio dejan de
publicar ``offers`` aunque el precio efectivo de la petición no sea cero
(extra de color, tarifa propia de sitio del portal, tarifa pública distinta de
cero o ``prevent_sale`` desactivado). El ``ProductGroup`` de una ficha
multivariante conserva ``hasVariant`` y cada variante se devuelve sin
``offers``.

Límites de esta excepción:

- No altera el JSON-LD de productos sin ``vehicle_model_id``, de vehículos
  restringidos a otro sitio ni de sitios sin opt-in o con un vehículo no sujeto
  a solo cotización; en esos casos se conserva la oferta nativa.
- No añade ni corrige otros metadatos SEO: el resto del JSON-LD, las etiquetas,
  ``aggregateRating``, URLs, canónicas y sitemap siguen siendo los nativos de
  OCB.
- Las tarifas persistentes, los recargos de atributos y los precios internos de
  Ventas no se tocan; el filtro/orden por precio de ``/shop`` se neutraliza en
  el sitio con opt-in, mientras el backend, Ventas, el portal de pedidos y
  otras rutas nativas conservan sus importes internos, que no son metadatos
  públicos.
- La excepción no autoriza abrir la tienda ni cambia ``ecommerce_access``;
  despublicar sigue siendo la decisión editorial para retirar una ficha.

Ficha de vehículo
=================

Con el opt-in activo en el sitio actual, la ficha nativa de un vehículo
(``product.template`` con ``vehicle_model_id``) incorpora dos bloques nuevos
mediante la herencia de ``website_sale.product_title``:

- **Selector accesible de versiones** (``<nav aria-label="Versiones disponibles">``
  con una lista de enlaces nativos ``website_url``): incluye la versión actual y
  las alternativas del mismo ``vehicle_model_id`` publicadas, activas,
  vendibles, del sitio/compañía actual y legibles por el usuario según el
  dominio y las reglas nativas de ``sale_product_domain()``. La etiqueta de cada
  enlace combina año y versión comercial (``vehicle_year`` y
  ``vehicle_version``) y usa el nombre del producto como respaldo. El enlace de
  la versión actual lleva ``aria-current="page"``. La consulta se hace con el
  entorno de la petición, sin ``sudo``, y se ordena por ``website_sequence, id``.
- El selector no se renderiza en productos que no son vehículos ni cuando el
  modelo no tiene alternativas visibles. No añade fuentes, precios ni atributos
  ``data-price``.
- **Especificaciones de la versión actual**: tecnología (etiqueta de
  ``vehicle_technology``), carrocería (``vehicle_body_type`` original y, solo
  como respaldo, la etiqueta normalizada de ``vehicle_body_style``), potencia en
  kW si ``vehicle_power_known``, batería en kWh si ``vehicle_battery_known`` y
  autonomía eléctrica en km con su ciclo si ``vehicle_range_known`` y
  ``vehicle_range_cycle`` están presentes. Los valores desconocidos se omiten
  sin inferirlos, no se muestra ``vehicle_range_source`` y no se duplica un
  mismo valor en dos campos.

Cotización contextual por WhatsApp
==================================

Con el opt-in activo y la ficha de un vehículo, ``_prepare_product_values``
calcula ``vanteras_whatsapp_quote_url`` y la vista heredada
``website_sale.cta_wrapper`` sustituye el único enlace de
``#contact_us_wrapper`` sin duplicarlo:

- **Teléfono dinámico**: se lee de ``website.company_id.phone`` (con la
  compañía actual como respaldo) y se reducen únicamente sus dígitos ASCII,
  igual que la portada. Si no quedan dígitos, no se genera URL de WhatsApp y se
  conserva el CTA nativo.
- **Mensaje**: español, con el nombre comercial público del producto (que
  identifica marca y modelo), la versión comercial (``vehicle_version``) y el
  año (``vehicle_year``) cuando existen. No incluye importes, fuentes internas
  ni datos del visitante. El enlace abre ``wa.me/<teléfono>?text=...`` con
  ``text`` codificado por ``urlencode``; no envía mensajes automáticamente.
- **Permisos**: la taxonomía ``product.vehicle.brand`` y
  ``product.vehicle.model`` sigue siendo interna. El controlador no usa
  ``sudo`` ni cambia permisos; se apoya en campos públicos del producto.
- **Datos incompletos**: sin teléfono válido o sin nombre de producto no se
  crea enlace de WhatsApp y se mantiene el enlace nativo. Versión o año
  ausentes se omiten sin generar valores vacíos o ``None``.
- **Versiones y colores**: al cambiar de versión la URL se recalcula para el
  producto de la ficha; en variantes de color el CTA sigue presente y el
  precio continúa oculto. El JS nativo de OCB conserva el comportamiento de
  visibilidad del contenedor.

Configuración
=============

El campo booleano ``website.vanteras_catalog_group_by_model`` (etiqueta
«Group shop by vehicle model») se define en el modelo ``website`` con
``default=False``. Al instalarse, todos los sitios existentes quedan sin
agrupación, sin bloques de ficha y sin el modo solo cotización. Cada sitio
puede activarlos o desactivarlos por separado mediante ORM; esta propuesta no
añade todavía un campo a las vistas de ajustes.

Uso desde ORM
=============

.. code-block:: python

    website.vanteras_catalog_group_by_model = True

Con el campo en ``False``, ``_shop_lookup_products`` y
``_prepare_product_values`` conservan exactamente el resultado nativo de
``website_sale``. Con el campo en ``True`` y el resultado vacío, tampoco altera
la respuesta.

Detalles técnicos
=================

- Clave de agrupación: ``("model", vehicle_model_id)`` para plantillas con
  modelo y ``("product", id)`` para el resto. Se recorre el resultado nativo en
  orden y se conserva la primera aparición de cada clave.
- El recordset devuelto se construye con ``browse()`` sobre los identificadores
  representantes en el mismo orden, sin consultas adicionales ni ``sudo``.
- La lectura de ``vehicle_model_id`` se hace sobre los ``product.template`` ya
  filtrados por el dominio nativo; los productos no publicados, no vendibles o
  de otro sitio ya quedan fuera antes de agrupar.
- Las versiones de la ficha se buscan con
  ``Domain.AND([website.sale_product_domain(), ...])`` y el registro actual en
  el entorno de la petición, por lo que las reglas de acceso nativas
  (``product_template_public`` y compañía) siguen aplicándose.
- La vista ``views/product_templates.xml`` solo añade plantillas de
  presentación; no contiene lógica de negocio ni estilos específicos nuevos.
  Incluye la herencia mínima de la tarjeta para ocultar el precio de vehículos
  solo cotización y la del selector de orden para usar el orden predeterminado
  seguro del sitio.

Pruebas
========

Las pruebas ``HttpCase`` de ``tests/test_shop_grouping.py`` y
``tests/test_vehicle_page.py`` están marcadas con
``@tagged("post_install", "-at_install")`` y crean todos sus datos en la
transacción de prueba: no usan el catálogo del cliente ni persisten cambios.
Cubren:

- opt-in desactivado por defecto, aislado por sitio y reversible dentro de la
  transacción de prueba (la respuesta anónima de ``/shop`` cambia al activarlo
  y vuelve a la nativa al desactivarlo);
- agrupación, recuento y orden del representante;
- paginación posterior a la agrupación y respuesta de ``/shop/page/2``;
- exclusión de productos ocultos, no vendibles y de otro sitio;
- productos comunes sin modelo;
- búsqueda que coincide con una o varias versiones del mismo modelo y filtro
  por categoría aplicados antes de agrupar;
- comportamiento nativo de acceso: anónimo con tienda restringida recibe 303
  en ``/shop`` y ``/shop/page/1``; interno autenticado conserva 200;
- petición anónima real al segundo sitio mediante cabecera ``Host``, que usa su
  propio opt-in y no altera el sitio principal;
- selector de versiones solo con opt-in activo, con enlaces nativos
  ``website_url``, etiqueta de año y versión y ``aria-current`` en la actual;
- ausencia de selector en productos no vehículo y en modelos sin alternativas;
- exclusión de versiones no vendibles, archivadas, sin publicar, de otro sitio o
  de otro modelo, más aislamiento del opt-in y del catálogo entre sitios;
- acceso restringido ``logged_in`` sin cambios (303 anónimo, 200 interno);
- navegación real entre versiones siguiendo los enlaces del selector y
  actualizando ``aria-current``;
- especificaciones de la versión actual, omisión de valores desconocidos y de
  autonomía sin ciclo declarado, ausencia de fuentes y de importes en los bloques
  nuevos;
- pruebas ``HttpCase`` de ``tests/test_vehicle_whatsapp_quote.py`` con teléfonos
  ficticios: CTA único «Solicitar cotización», URL ``wa.me`` con ``text``
  decodificado y acentos codificados, mensaje con marca/modelo/versión/año sin
  importes ni fuentes, teléfono dinámico de compañía, respaldo nativo sin
  teléfono, opt-out, preservación de productos no vehículo, cambio de versión,
  variante de color con precio oculto y taxonomía interna sin lectura pública;
- regresiones de catálogo solo cotización con el opt-in activo: una variante con
  ``price_extra`` de color 250 y un portal con tarifa propia de sitio a 12345.67
  mantienen precio visual oculto, CTA de cotización y carrito rechazado
  (incluido ``quick_add``), sin modificar la tarifa persistente ni el precio
  interno; sus aserciones de ausencia de ``offers`` en JSON-LD se conservan
  íntegras y ahora pasan con la excepción 9.3 B;
- tarjeta de vehículo solo cotización con ``prevent_sale=False`` y precio
  sintético no nulo: sin importe visible, sin «0,00» ni «Gratis», CTA de
  contacto visible y sin oferta en JSON-LD; los productos no vehículo y los
  vehículos con el sitio sin opt-in conservan tarjeta nativa con precio y
  «Add to Cart»;
- neutralización de precios en ``/shop`` con agrupación activa: parámetros
  explícitos ``min_price``/``max_price`` ignorados, sin control de rango ni
  etiquetas de orden por precio, orden no monetario y búsqueda conservados,
  orden predeterminado por precio sustituido por uno no monetario y paginación
  completa sin arrastrar parámetros de precio; el sitio sin opt-in conserva
  filtro, rango y orden nativos por precio;
- pruebas de igualdad de ``tests/test_jsonld_native.py``: con el opt-in activo,
  el JSON-LD de una variante de vehículo es idéntico al nativo salvo la clave
  ``offers``; con el opt-out, en otro sitio (incluido el contexto ``host_id``)
  o para un vehículo restringido a otro sitio se conserva la oferta nativa; un
  producto no vehículo mantiene el JSON-LD nativo sin cambios;
- escenarios nativos preservados: con el opt-in desactivado la variante con
  extra y la tarifa propia de sitio vuelven a mostrar precio, oferta JSON-LD y
  permitir compra; los productos sin vehículo y la venta interna de Ventas
  conservan su cálculo nativo aunque el opt-in esté activo.

Comando de referencia para ejecutarlas en la base de desarrollo autorizada
(Doodba, base ``devel``, puerto de pruebas 18068, sin workers ni cron):

.. code-block:: bash

    odoo -d devel --stop-after-init --workers=0 --max-cron-threads=0 \
        --http-port=18068 --test-tags /website_vanteras_catalog,/product_vehicle,/website_vanteras,/website_vanteras_sale,/website_vanteras_crm \
        -u website_vanteras_catalog,product_vehicle,website_vanteras,website_vanteras_sale,website_vanteras_crm

La primera instalación del módulo usa ``-i website_vanteras_catalog``. Todas
las pruebas se ejecutaron en ``devel`` con datos sintéticos y transaccionales;
el opt-in no se activó de forma persistente. El lote privado de productos de
prueba del cliente no se modificó ni se publicó. La ejecución integrada de
referencia sobre los cinco módulos deja 0 fallos y 0 errores; la salida real
está en ``control-web/8-tarjetas-final.log``.

Licencia
========

GPL-3, según la licencia del repositorio. Ver ``LICENSE``.
