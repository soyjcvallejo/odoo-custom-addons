===============
Product Vehicle
===============

Reusable vehicle taxonomy for Odoo/OCB 20, independent from Website.

.. contents::
   :local:

Description
===========

This module provides the base management layer for an automotive product
catalog. It depends only on ``product`` and does not depend on ``fleet``,
``sale``, ``website`` or any OCA addon.

It adds:

- An own vehicle brand model (``product.vehicle.brand``) with a unique name.
- An own vehicle model (``product.vehicle.model``) linked to a brand, with a
  name unique per brand.
- Optional vehicle fields on ``product.template``: vehicle model, related
  vehicle brand and vehicle year. The product template represents the
  commercial version; the link is optional for any other product.
- An explicit optional commercial version (``vehicle_version``) that does not
  replace the product name. ``product.template`` keeps its native
  ``display_name`` (product name and code), while ``product.vehicle.model``
  shows brand and model so the selector distinguishes homonym models.
- Structured priority specifications on ``product.template``: technology,
  body type label, normalized body style, battery capacity in kWh, power in kW,
  electric range in km and optional integer passenger capacity. Body style is
  a separate extensible selection so the original body type label is
  preserved. Range cycle and internal technical source are stored in separate
  fields and never inferred. Passenger capacity is never inferred either.
  Known-data indicators distinguish a real zero from a missing value.
- A stored related commercial brand name (``vehicle_brand_name``) copied from
  the vehicle model taxonomy so the public site can show the brand label
  without opening access to the brand model or its internal data.
- Minimal management views and menus for brands and models, reachable from a
  ``Vehicles`` root menu for product managers.
- Native color variants through standard Odoo product attributes
  (``product.attribute`` and ``product.attribute.value``). This module does
  not create an alternative variant model.

Models and fields
=================

``product.vehicle.brand``
-------------------------

- ``name``: brand name, required and unique.
- ``active``: archive flag.
- ``model_ids``: models belonging to the brand.

``product.vehicle.model``
-------------------------

- ``name``: model name, required.
- ``brand_id``: brand, required and restricted on deletion.
- ``active``: archive flag.
- ``display_name``: brand and model (``Brand Model``) so the product selector
  shows an unambiguous label for homonym models from different brands.

``product.template``
--------------------

- ``vehicle_model_id``: optional vehicle model.
- ``vehicle_brand_id``: related stored brand taken from the vehicle model.
- ``vehicle_brand_name``: stored related commercial brand name
  (``vehicle_model_id.brand_id.name``). It is recomputed when the brand is
  renamed or the product is relinked to another model, and it is empty for
  products without a vehicle. It is readable by public and portal users
  without granting access to ``product.vehicle.brand``.
- ``vehicle_year``: optional model year.
- ``vehicle_version``: optional commercial version. It does not replace
  ``name``.
- ``vehicle_technology``: structured technology selection (BEV, HEV, PHEV,
  EREV, MHEV, gasoline, diesel, hydrogen).
- ``vehicle_body_type``: original body type label as received (for example,
  SUV compacto or Hatchback). It is never overwritten by normalization.
- ``vehicle_body_style``: normalized, extensible body style selection for
  filtering (sedan, hatchback, SUV, pickup, van, coupe, convertible, wagon or
  other), stored separately from the original label so no source data is lost.
- ``vehicle_battery_kwh`` and ``vehicle_battery_known``: battery capacity in
  kWh and its known-data indicator.
- ``vehicle_power_kw`` and ``vehicle_power_known``: power in kW and its
  known-data indicator.
- ``vehicle_range_km`` and ``vehicle_range_known``: electric range in km and
  its known-data indicator.
- ``vehicle_range_cycle``: structured range cycle (WLTP, NEDC, CLTC, EPA or
  other). It is left empty when the source does not declare it; the module
  never infers it.
- ``vehicle_range_source``: internal technical source for the range value.
  Kept separate from the value and cycle. Restricted to internal users
  (``base.group_user``).
- ``vehicle_passengers``: optional declared passenger capacity as an integer.
  It is left empty when the source does not declare it and is never inferred
  from the body style, technology or vehicle model.
- ``vehicle_passengers_known``: known-data indicator for the passenger
  capacity. When it is true, ``vehicle_passengers`` must be a positive
  integer; a database constraint rejects zero or negative values. When it is
  false, the capacity is treated as unknown and is not shown in filters.

``display_name``
----------------

``product.vehicle.model`` computes ``display_name`` as brand and model
(``Brand Model``). The product template selector therefore shows unambiguous
labels for homonym models from different brands without changing
``product.template`` record names.

``product.template`` does not override ``display_name``: it keeps the native
Odoo semantics, showing the product name and, when present and enabled by
context, the product code (for example ``[CODE] Name``). Vehicle brand, model
and commercial version are stored in their own fields and do not replace the
product name or code.

Known-data indicators
---------------------

Numeric fields default to zero, so the module adds an explicit boolean
indicator (``vehicle_battery_known``, ``vehicle_power_known``,
``vehicle_range_known``, ``vehicle_passengers_known``) to distinguish a
confirmed value from an absent one. When the indicator is false, the value
must be treated as unknown, not as zero. To publish or export a known value,
require the indicator to be true; do not infer cycle, source or passenger
capacity. Passenger capacity is an integer: when
``vehicle_passengers_known`` is true the value must be strictly positive
(``> 0``); unknown capacity stays at zero with the indicator false.

Security
========

``security/ir.access.csv`` grants:

- Internal users (``base.group_user``): read access to brands and models.
- Product managers (``product.group_product_manager``): create, read, update
  and delete access to brands and models.
- ``vehicle_range_source`` on ``product.template`` is restricted with
  ``groups="base.group_user"``: only internal users can read it.
- No access is granted on ``product.vehicle.brand`` to public or portal
  users. Public labels are exposed only through the stored
  ``vehicle_brand_name`` field on ``product.template``, whose related compute
  runs as superuser; direct reads of the brand taxonomy still raise
  ``AccessError`` for those users.

Usage
=====

As a product manager, open ``Vehicles > Brands`` to create brands and
``Vehicles > Models`` to create models for each brand. On a product form, the
``Vehicle`` group in the ``General Information`` page lets you link the
commercial version to a model, set its year and version and fill the priority
specifications (technology, original body type label, normalized body style,
battery, power, range, cycle, internal source and passenger capacity). Set the
``* Known`` indicators only when the corresponding value is actually known,
including when the real value is zero. For passengers, a known value must be a
positive integer; leave the indicator unset when the capacity is unknown.
The ``Commercial Brand Name`` field is filled automatically from the vehicle
model brand and is not edited by hand.

The vehicle model selector searches both by model name and by brand name, so a
model can be found by typing either part of its ``Brand Model`` label.

Archived brands and models
==========================

Brands and models are archived (``active = false``) instead of deleted when
they are no longer offered; the model's brand cannot be deleted while models
still reference it. Archived records are hidden by default from the product
vehicle model selector and from the management lists.

To review or reactivate them, open ``Vehicles > Brands`` or
``Vehicles > Models`` and use the ``Archived`` filter in the search bar to
list archived records (the default view hides them). Open the record and use
the archive action to reactivate it. Reactivating a brand does not reactivate
its models: reactivate each model explicitly. A product keeps its link to an
archived model or brand until it is reassigned.

Known limits
============

This scope covers identification and priority specifications only. It does
not include website presentation, price hiding, brand filters, remaining
technical specification groups, equipment lists, import tooling or data
exposure to the public site.

Tests
=====

The module includes transactional tests with synthetic data covering brand
name rename propagation, products without a vehicle, public/portal read
access to the stored brand name without brand ACL, unknown passenger data and
the positive-when-known constraint:

.. code-block:: bash

    odoo-bin -d devel -i product_vehicle --test-tags /product_vehicle --stop-after-init --workers=0 --max-cron-threads=0

or, from an existing environment:

.. code-block:: bash

    odoo-bin -d devel -u product_vehicle --test-tags /product_vehicle --stop-after-init --workers=0 --max-cron-threads=0
