# Part of website_vanteras_crm. See LICENSE file for full copyright and licensing details.
{
    "name": "Vanteras Motors · Asesoría a CRM",
    "summary": "Página editable /asesoria con formulario nativo hacia crm.lead, en borrador y no indexada",
    "version": "20.0.1.1.0",
    "category": "Website/Website",
    "author": "Open Support",
    "website": "https://www.opensupport.com.bo",
    "license": "GPL-3",
    "depends": ["website_vanteras", "website_crm"],
    "data": [
        "views/website_asesoria_templates.xml",
        "views/res_config_settings_views.xml",
    ],
    "assets": {
        "web.assets_frontend": [
            "website_vanteras_crm/static/src/scss/website_vanteras_crm.scss",
            "website_vanteras_crm/static/src/js/website_vanteras_crm.js",
        ],
    },
    "installable": True,
    "application": False,
    "auto_install": False,
}
