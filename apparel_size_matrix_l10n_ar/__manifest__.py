{
    "name": "Apparel Size Matrix - Argentina",
    "version": "20.0.1.0.0",
    "category": "Accounting/Localizations",
    "summary": "Argentinian invoices print the size matrix with the prices of their letter",
    "description": """
Apparel Size Matrix - Argentina
===============================
Bridge between Apparel Size Matrix and the Argentinian localization, installed
with both.

The size matrix of an invoice or bill printed with the Argentinian report shows
its prices as that report shows the other lines: VAT included on B, C, X and R
documents, where the VAT is not detailed, and without VAT on the others, whose
taxes column lists the VAT rates only, under "% VAT".
""",
    "author": "Odoo Development Services",
    "license": "LGPL-3",
    "depends": ["apparel_size_matrix", "l10n_ar"],
    "data": [
        "report/account_move_report_templates.xml",
    ],
    "demo": [
        "demo/account_move_demo.xml",
    ],
    "auto_install": True,
    "installable": True,
}
