# Part of website_vanteras. See LICENSE file for full copyright and licensing details.
{
    "name": "Vanteras Motors · Portada",
    "summary": "Portada editable en /vanteras y páginas de guía e importación con estilos propios",
    "version": "20.0.1.7.0",
    "category": "Website/Website",
    "author": "Open Support",
    "website": "https://www.opensupport.com.bo",
    "license": "GPL-3",
    "depends": ["website"],
    "data": [
        "views/website_vanteras_templates.xml",
    ],
    "assets": {
        "web.assets_frontend": [
            "website_vanteras/static/src/js/hero_video.js",
            "website_vanteras/static/src/scss/website_vanteras.scss",
        ],
    },
    "installable": True,
    "application": False,
    "auto_install": False,
}
