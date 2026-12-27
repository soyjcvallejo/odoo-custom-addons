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

- Hereda los controladores ``WebsiteSale`` y ``website_sale.controllers.website.Website``
  y sobrescribe ``_shop_lookup_products``, ``_prepare_product_values``,
  ``_get_search_order``, ``_get_search_options``,
  ``_shop_get_query_url_kwargs`` y ``autocomplete``. No redefine rutas ni añade
  endpoints nuevos.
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
- No añade CSS, rutas ni endpoints nuevos. Los campos de configuración por sitio
  de los filtros estructurados y del catálogo solo cotización se describen en
  sus secciones correspondientes.
- La búsqueda global queda protegida en el mismo sitio con opt-in: hereda
  ``autocomplete`` y elimina ``min_price``/``max_price`` de las opciones, y
  ``_get_search_order`` sustituye cualquier orden monetario por el orden seguro
  del sitio. El otro sitio sin opt-in conserva el filtro y el orden nativos por
  ``list_price``.

Así se reutilizan el bloqueo de compra y el CTA de contacto nativos de OCB sin
editar sus métodos. La omisión de ``offers`` en el JSON-LD de esos vehículos la
aplica la excepción 9.3 B sobre la salida nativa (véase «SEO nativo y excepción
9.3 B»). En la ficha de un vehículo en modo catálogo, el CTA nativo
«Contact Us» se sustituye por un único enlace «Solicitar cotización» hacia
WhatsApp; los productos que no son vehículos y los sitios sin opt-in conservan
el enlace nativo.

Filtros estructurados ``vf_*`` en ``/shop``
===========================================

El motor de filtros se activa por sitio con el booleano
``website.vanteras_catalog_filters`` (``False`` por defecto). Sin ese opt-in
los parámetros ``vf_*`` se ignoran, los resultados, la búsqueda, el orden, la
paginación y el enlace de restablecimiento conservan exactamente el
comportamiento nativo. El sitio sin opt-in no calcula opciones, no lee
taxonomía interna y no cambia sus URLs. Con el opt-in activo se muestran además
los controles QWeb de filtros en español, solo si hay opciones visibles.

Contrato de parámetros:

+-----------------+---------------------------------------------+--------------------------------------------------------------+
| Parámetro       | Fuente / valores                            | Dominio y validación                                         |
+=================+=============================================+==============================================================+
| ``vf_need``     | ``public_categ_ids``; entero de categoría   | ``public_categ_ids child_of id``; solo hijas directas        |
|                 | pública hija directa de la raíz del sitio   | de la raíz configurada con plantilla visible; excluye        |
|                 |                                             | ``not_in_shop`` y categorías vacías                          |
+-----------------+---------------------------------------------+--------------------------------------------------------------+
| ``vf_brand``    | ``vehicle_brand_id``; entero de marca       | ``vehicle_brand_id = id``; solo marcas visibles              |
+-----------------+---------------------------------------------+--------------------------------------------------------------+
| ``vf_year``     | ``vehicle_year``; entero positivo           | ``vehicle_year = año``; solo años visibles                   |
+-----------------+---------------------------------------------+--------------------------------------------------------------+
| ``vf_tech``     | ``vehicle_technology``; clave de selección  | ``vehicle_technology = clave``; debe estar permitida por el  |
|                 |                                             | sitio y visible                                              |
+-----------------+---------------------------------------------+--------------------------------------------------------------+
| ``vf_body``     | ``vehicle_body_style``; clave normalizada   | ``vehicle_body_style = clave``; solo estilos visibles        |
+-----------------+---------------------------------------------+--------------------------------------------------------------+
| ``vf_passengers`` | ``vehicle_passengers``; entero positivo   | ``vehicle_passengers = n`` y ``vehicle_passengers_known =    |
|                 |                                             | True``; desconocidos omitidos                                |
+-----------------+---------------------------------------------+--------------------------------------------------------------+
| ``vf_cycle``    | ``vehicle_range_cycle``; clave de selección | ``vehicle_range_cycle = clave`` y ``vehicle_range_known =    |
|                 |                                             | True``; solo ciclos con autonomía conocida visible           |
+-----------------+---------------------------------------------+--------------------------------------------------------------+
| ``vf_range``    | Tramo de ``vehicle_range_km`` en km:        | Requiere ``vf_cycle`` válido; mismo ciclo y conocido en la   |
|                 | ``lt200``, ``200-299``, ``300-399``,        | misma versión. Nunca mezcla ciclos ni incluye valores        |
|                 | ``400-499``, ``gte500``                     | desconocidos                                                 |
+-----------------+---------------------------------------------+--------------------------------------------------------------+

Reglas de combinación y URL:

- Distintas familias se combinan con **AND** sobre la misma versión
  (``product.template``). El dominio se añade a ``extra_domain`` en
  ``_get_search_options`` antes de agrupar por modelo y antes de paginar.
- Un modelo aparece si una versión visible cumple todos los filtros; el
  representante es la primera versión que los cumple en el orden nativo, aunque
  en el listado sin filtrar no fuera la primera del modelo.
- El tramo de autonomía exige un ciclo válido en la misma petición. Cambiar de
  ciclo no hereda el tramo anterior y un tramo sin ciclo se ignora.
- Las opciones visibles se calculan con el entorno de la petición (sin
  ``sudo``) desde ``website.sale_product_domain()``, la búsqueda y la categoría
  actuales, más el mismo ``extra_domain`` nativo de categorías vacías o
  ``not_in_shop`` que aplica ``shop()``. Solo cuentan plantillas publicadas,
  ``sale_ok``, del sitio y compañía, con datos conocidos y con la tecnología
  permitida por el sitio.
- Todo valor ausente, malformado, no numérico, no permitido, no visible o
  perteneciente a borradores, otro sitio o productos no vendibles se ignora sin
  error ni redirección. Un valor ``0`` equivale a ausente.
- Los parámetros validados se propagan en ``_shop_get_query_url_kwargs`` para
  los enlaces ``keep()`` y el paginador nativo. ``_get_shop_filter_reset_params``
  añade ``vf_* = 0`` a ``reset_filters`` para que el enlace de restablecimiento
  los borre. No se crean rutas, endpoints ni JavaScript nuevos.
- Las necesidades usan las categorías públicas nativas
  (``product.public.category``) como una sección ``need`` más del contrato
  ``vf_*``. El parámetro ``vf_need`` solo acepta hijas directas de la raíz
  configurada en el sitio que tengan al menos una plantilla visible en la
  búsqueda, categoría y atributos actuales; el dominio usa
  ``public_categ_ids child_of id`` antes de agrupar. Una plantilla puede estar
  asignada manualmente a varias necesidades y aparece en cada una; no hay
  clasificación automática por tecnología, carrocería u otros campos.

Configuración por sitio:

- ``website.vanteras_catalog_filters``: activa el motor (``False`` por defecto).
- ``website.vanteras_catalog_visible_technologies``: claves separadas por comas
  permitidas en ``vf_tech`` y en las opciones. Valor predeterminado
  ``bev,hev,phev,erev``; MHEV, gasolina, diésel o hidrógeno solo aparecen si
  el sitio los incluye expresamente. Claves fuera de la selección de
  ``product.template`` se ignoran.
- ``website.vanteras_catalog_need_root_id``: categoría pública de nivel
  superior cuyas hijas directas se ofrecen como necesidades. Vacío por defecto:
  sin raíz no se muestra la sección ``need`` ni se acepta ``vf_need``. La raíz
  y sus hijas deben crearse y asignarse manualmente desde Odoo (Categorías
  públicas y «Website Product Category» de cada plantilla), con «Not in Shop»
  desmarcado; una categoría o raíz marcada «Not in Shop» no se ofrece, y si un
  vehículo queda solo en categorías ocultas el dominio nativo lo excluye del
  listado general. No se crean categorías, asignaciones ni datos de ejemplo
  persistentes al actualizar el módulo.

Publicación frente a opciones de filtro:

- La publicación y visibilidad nativas (``is_published``, ``sale_ok``, sitio y
  compañía aplicables, búsqueda y categoría actuales) son las que deciden qué
  productos y qué opciones de filtro existen. Los ajustes
  ``vanteras_catalog_filters``, ``vanteras_catalog_visible_technologies`` y
  ``vanteras_catalog_need_root_id`` solo restringen la presentación, validan
  los parámetros ``vf_*`` y añaden controles QWeb; no publican, despublican,
  crean, archivan ni reclasifican productos o categorías.
- Una tecnología, marca, año, carrocería, pasajeros, ciclo, tramo o necesidad
  solo se ofrece si al menos una plantilla publicada, vendible y visible en el
  sitio y en la búsqueda/categoría actuales tiene ese valor y, en tecnologías,
  está permitida por el sitio; las necesidades requieren además ser hija
  directa de la raíz configurada y tener una plantilla visible asignada
  manualmente. Despublicar un vehículo o marcar ``sale_ok=False`` retira sus
  valores de las opciones sin tocar los ajustes.
- A la inversa, activar filtros o marcar tecnologías/raíz no hace visibles
  productos borrador ni categorías ocultas, y desactivar filtros no cambia el
  dominio nativo de la tienda: solo deja de mostrar controles y de aceptar
  ``vf_*``.

Interfaz QWeb de filtros (escritorio y móvil):

``views/product_templates.xml`` hereda ``website_sale.products``,
``website_sale.o_wsale_offcanvas`` y ``website_sale.floating_bar`` para
insertar las secciones en la barra lateral y en el offcanvas móvil. Solo se
renderiza con ``website.vanteras_catalog_filters`` activo y con al menos una
sección con opciones; las secciones vacías se omiten (por ejemplo, autonomía
sin ciclo activo o cualquier filtro sin resultados publicados). Los controles
son enlaces ``GET`` generados con ``keep()`` fuera de ``form.js_attributes``,
sin JavaScript ni rutas nuevas:

- Cada opción y el enlace «Todas/Todos» conservan búsqueda, categoría, orden y
  el resto de filtros; el enlace activo usa ``aria-current="true"`` y volver a
  pulsarlo quita ese filtro. Cambiar de ciclo elimina el tramo anterior.
- «Limpiar filtros» usa ``keep(**reset_filters)`` y borra todos los ``vf_*``
  conservando búsqueda, orden y categoría; la paginación nativa conserva los
  filtros válidos y los enlaces de filtro vuelven a la página 1.
- Escritorio usa encabezados ``h3`` y lista de enlaces; móvil usa el acordeón
  nativo del offcanvas con botones, ``aria-controls`` y ``aria-expanded``. Los
  identificadores nuevos usan el prefijo ``o_vanteras_filter`` sin duplicarse
  entre barra lateral y offcanvas. No se añaden estilos ni activos externos.

Contrato de presentación:

``_get_additional_shop_values`` expone ``vanteras_shop_filters`` en el contexto
QWeb con esta forma::

    {
        "enabled": True,
        "has_active": True,
        "has_visible_sections": True,
        "active": {"vf_brand": 12, "vf_cycle": "wltp", "vf_range": "400-499"},
        "sections": [
            {
                "key": "need", "param": "vf_need", "label": "Necesidad",
                "all_label": "Todas las necesidades", "has_active": False,
                "options": [
                    {"value": 12, "label": "...", "active": False},
                ],
            },
            {
                "key": "brand", "param": "vf_brand", "label": "Marca",
                "all_label": "Todas las marcas", "has_active": True,
                "options": [
                    {"value": 12, "label": "...", "active": True},
                ],
            },
            # year, technology, body, passengers, cycle y range
            # La sección range incluye "cycle" y solo lista los tramos
            # disponibles para el ciclo activo; sin ciclo válido no aparece.
        ],
    }

Las etiquetas de sección y acción están en español; las tecnologías y ciclos
mantienen sus siglas (BEV, PHEV, WLTP, etc.) y los estilos de carrocería se
presentan en español (Sedán, SUV, Van, etc.) manteniendo la clave como valor.

Orden de opciones: marcas alfabéticamente por nombre visible, años
descendentes, tecnología en el orden de la selección del producto (con la
lista permitida del sitio), carrocería en el orden de ``VEHICLE_BODY_STYLES``,
pasajeros ascendente, ciclos en el orden de la selección y tramos en el orden
fijo ``lt200``, ``200-299``, ``300-399``, ``400-499``, ``gte500``. El nombre de
marca se lee del campo público almacenado ``vehicle_brand_name``; no se abre
lectura de ``product.vehicle.brand`` ni se leen ``vehicle_range_source``,
precios, costes o proveedores.

Visibilidad comercial por tecnología (opt-in)
=============================================

La visibilidad comercial por tecnología es un opt-in explícito y adicional por
sitio, independiente de los filtros estructurados:

- ``website.vanteras_catalog_technology_visibility`` (``False`` por defecto).
- Solo actúa si además está activo ``website.vanteras_catalog_group_by_model``
  (modo catálogo). Activarlo con los filtros desactivados funciona igual;
  activar solo ``vanteras_catalog_filters`` no restringe la visibilidad.
- Reutiliza ``website.vanteras_catalog_visible_technologies`` y su lector
  ``_vanteras_catalog_allowed_technologies()``; no crea un modelo de
  tecnologías ni cambia los campos de ``product_vehicle``. Las claves
  desconocidas del CSV se descartan.
- En modo restringido solo se muestran los vehículos
  (``product.template`` con ``vehicle_model_id``) cuya ``vehicle_technology``
  pertenece a la lista permitida del sitio. Los vehículos sin tecnología y los
  vehículos con tecnología desconocida o no habilitada quedan ocultos; esta
  regla se documenta también en la ayuda del campo. Los productos que no son
  vehículos no se alteran aunque tengan un valor residual en
  ``vehicle_technology``.
- La regla es un dominio de lectura añadido a
  ``website.sale_product_domain()`` para usuarios no internos. De ahí la
  heredan el listado ``/shop``, la búsqueda interna, la búsqueda global y el
  autocompletado, el selector de versiones, el sitemap generado, las
  categorías públicas, los accesorios/alternativas y el feed. La ficha pública
  directa se extiende en ``WebsiteSale.product`` para responder 404 a público y
  portal antes de servir una plantilla oculta; el alias nativo
  ``/shop/product/<id>`` puede redirigir primero a la URL canónica y terminar
  igualmente en 404. El comparador HTML y su RPC se alinean en
  ``controllers/comparison.py`` filtrando solo la tecnología no visible.
- Público y portal reciben la misma visibilidad restringida, sin ``sudo`` ni
  ACL nuevas y sin ampliar permisos. El personal interno
  (``env.user._is_internal()``) conserva la vista previa nativa de editores y
  sigue viendo todas las fichas, como ocurre con los borradores nativos.
- Nunca se escriben ``is_published``, ``website_published``, ``website_id``,
  ``sale_ok`` ni ``prevent_sale``; la publicación y retirada siguen siendo
  manuales mediante el botón nativo. El flujo interno de Ventas no usa este
  dominio. Los demás sitios mantienen su comportamiento nativo.
- Las etiquetas españolas de tecnología se comparten entre ficha y filtro con
  ``VANTERAS_CATALOG_TECHNOLOGY_LABELS`` (BEV, HEV, PHEV, EREV, MHEV, Gasolina,
  Diésel, Hidrógeno).

Límites reales de esta visibilidad:

- ``/sitemap.xml`` reutiliza el adjunto nativo cacheado hasta 12 h
  (``SITEMAP_CACHE_TIME``); la exclusión es correcta en el dominio generado,
  pero un cambio de configuración no purga esa caché automáticamente.
- El comparador nativo sigue buscando ``product.product`` solo por IDs y no
  aplica por sí mismo ``website_domain``/publicación; este bloque solo añade la
  exclusión de tecnología no visible para el sitio actual y no amplía ese
  alcance.
- La vista previa interna se apoya en la sesión interna nativa; si en el futuro
  se sirviera vista previa con sesión pública habría que añadir una comprobación
  específica de contexto/URL.
- No introduce migración, ``post_init``, datos demo ni activación persistente:
  el campo nace ``False`` en todos los sitios existentes y las pruebas usan
  datos sintéticos transaccionales.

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
puede activarlos o desactivarlos por separado mediante los ajustes nativos de
Website o por ORM.

Ajustes de Website (sitio seleccionado)
---------------------------------------

Con ``website_vanteras_catalog`` instalado, la pestaña **Website** de **Ajustes**
incorpora el bloque **Catálogo de vehículos**. Sus campos son relacionados de
escritura hacia el sitio elegido en el selector **Website** de la parte superior
(``res.config.settings.website_id``): al cambiar de sitio se cargan y guardan los
valores de ese sitio, sin tocar los demás. No se guardan valores globales en
``ir.config_parameter`` ni en ``ir.default``.

- **Agrupar /shop por modelo de vehículo**
  (``vanteras_catalog_group_by_model``): mismo booleano existente, desactivado
  por defecto.
- **Filtros estructurados del catálogo** (``vanteras_catalog_filters``): activa
  el motor ``vf_*`` y la sección de necesidades; desactivado por defecto.
- **Tecnologías visibles en los filtros**: casillas para BEV, HEV, PHEV, EREV,
  MHEV, gasolina, diésel e hidrógeno. La interfaz no muestra el CSV: al guardar
  escribe, en el orden canónico del contrato,
  ``website.vanteras_catalog_visible_technologies``; al abrir marca las claves
  permitidas por el sitio. Debe quedar al menos una tecnología seleccionada; si
  se desmarcan todas se rechaza el guardado. Cada casilla tiene su propio
  método de cómputo y comparte una sola inversa: así una escritura parcial (una
  casilla en un asistente nuevo o varias a la vez) conserva las casillas no
  escritas, calculadas desde el sitio, antes de reescribir el CSV. El campo
  Char y su semántica no cambian y siguen siendo configurables por ORM.
- **Categoría raíz de necesidades** (``vanteras_catalog_need_root_id``): solo
  ofrece categorías públicas de nivel superior con «Not in Shop» desmarcado y
  pertenecientes al sitio seleccionado o compartidas
  (``website_id`` en ``[website_id, False]``). Guardar una raíz de otro sitio
  se rechaza también por ORM. Vacío por defecto; sin raíz no se muestra la
  sección de necesidades.

El bloque solo se renderiza cuando hay un sitio seleccionado y está sujeto a los
grupos nativos de Ajustes (pestaña Website y acción de configuración); guardar
requiere el administrador nativo (``base.group_system``). No añade menús,
grupos, ACL, datos de ejemplo, valores por defecto nuevos ni cambios en
``ecommerce_access``, ``prevent_sale``, publicación, menús, publicidad o
apariencia de la tienda.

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

Las pruebas ``HttpCase`` de ``tests/test_shop_grouping.py``,
``tests/test_shop_filters_engine.py``, ``tests/test_shop_filters_ui.py``,
``tests/test_shop_needs_filters.py``, ``tests/test_technology_visibility.py`` y
``tests/test_vehicle_page.py`` están marcadas con
``@tagged("post_install", "-at_install")`` y crean todos sus datos en la
transacción de prueba: no usan el catálogo del cliente ni persisten cambios.
Cubren:

- opt-in desactivado por defecto, aislado por sitio y reversible dentro de la
  transacción de prueba (la respuesta anónima de ``/shop`` cambia al activarlo
  y vuelve a la nativa al desactivarlo);
- motor de filtros ``vf_*`` con pruebas HTTP reales: opt-out por sitio,
  combinaciones de marca/año/tecnología/carrocería/pasajeros, alternativa no
  representativa del modelo, autonomía por ciclo sin mezclar ciclos ni incluir
  desconocidos, búsqueda nativa, valores malformados u ocultos ignorados,
  paginación que conserva filtros válidos, restablecimiento que los borra y
  opciones calculadas solo con plantillas publicadas y vendibles sin ``sudo``;
- interfaz QWeb de filtros en ``tests/test_shop_filters_ui.py``: visibilidad
  solo con opt-in y con opciones, etiquetas en español, enlaces que conservan
  búsqueda/orden/categoría sin importes, autonomía sin mezcla de ciclos,
  paginación estable, reset sin ``vf_*``, ``aria-current``, ausencia de IDs
  duplicados y controles fuera de ``form.js_attributes``; tres recorridos de
  navegador transaccional (Chrome headless) en escritorio 1440x900, móvil
  390x844 con offcanvas y opt-out;
- filtros por necesidades en ``tests/test_shop_needs_filters.py``: categorías
  públicas nativas hijas directas de la raíz del sitio, una plantilla en varias
  necesidades, filtrado antes de agrupar con representante correcto,
  combinación con búsqueda, orden y ``vf_tech``, paginación que conserva
  ``vf_need``, limpieza que lo borra, valores vacíos/ocultos/de otro sitio/fuera
  de la raíz ignorados, raíz no configurada u oculta sin sección, ausencia de
  clasificación automática y mismas opciones en escritorio y offcanvas sin
  JavaScript nuevo; todos los datos son sintéticos y transaccionales;
- ajustes nativos de Website en ``tests/test_settings_vanteras_catalog.py``:
  bloque en la vista combinada de Ajustes bajo el selector de sitio con dominio
  de raíz restringido al sitio o compartido, defaults sin activar, guardado
  aislado por sitio, cambio de sitio que carga los valores propios, casillas de
  tecnologías contra el contrato CSV existente (orden canónico y claves
  desconocidas descartadas), escritura parcial de una casilla en un asistente
  nuevo sin precargar campos, escritura de varias casillas a la vez que
  conserva las demás, rechazo de selección vacía, rechazo de una raíz de otro
  sitio, permisos nativos de administrador frente a diseñador y empleado, y
  ausencia de cambios en ``ecommerce_access``, ``prevent_sale``, publicidad,
  menús y categorías;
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
- visibilidad comercial por tecnología en ``tests/test_technology_visibility.py``:
  interruptor desactivado por defecto, aislado por sitio y dependiente de
  ``vanteras_catalog_group_by_model`` pero independiente de
  ``vanteras_catalog_filters``; en modo restringido solo aparecen vehículos de
  tecnología habilitada (sin tecnología/desconocidos excluidos) y los productos
  no vehículo se conservan; listado, ficha directa y alias nativo, selector,
  búsqueda global/autocompletado, búsqueda de ``/shop``, comparador HTML/RPC y
  sitemap generado coinciden para público y portal; vista previa interna y
  comparador del personal conservan todas las fichas; ``is_published`` no se
  modifica, Ventas internas no se restringen, otro sitio conserva su opt-in
  nativo y el cambio de lista permitida se refleja en todas las superficies;
  etiquetas españolas de tecnología alineadas entre ficha y filtro; ajustes por
  sitio con campo relacionado escribible y ayuda explícita;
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
está en ``control-web/8-filtros-integrada.log`` y, tras añadir la visibilidad
por tecnología, en ``control-web/8-visibilidad-integrada.log``.

Licencia
========

GPL-3, según la licencia del repositorio. Ver ``LICENSE``.
