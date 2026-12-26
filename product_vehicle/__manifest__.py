# Part of product_vehicle. See LICENSE file for full copyright and licensing details.
{
    "name": "Product Vehicle",
    "summary": "Vehicle brand and model taxonomy for the product catalog",
    "version": "20.0.1.1.0",
    "category": "Sales/Products",
    "author": "Open Support",
    "website": "https://www.opensupport.com.bo",
    "license": "GPL-3",
    "depends": ["product"],
    "data": [
        "security/ir.access.csv",
        "views/product_vehicle_views.xml",
        "views/product_template_views.xml",
    ],
    "installable": True,
    "application": False,
    "auto_install": False,
}
