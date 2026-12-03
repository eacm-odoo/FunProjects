{
    "name": "Sale Size Distribution",
    "version": "20.0.1.0.0",
    "category": "Sales/Sales",
    "summary": "Apparel orders: sizes as columns, colors as rows, composition per style",
    "description": """
Sale Size Distribution
======================
Prints the quotation the way apparel orders are read: one table per style,
the sizes as columns and the colors as rows, with the total quantity, unit
price and amount of each color.

* Sizes and colors are standard product variants, so stock, deliveries and
  invoices are kept per size. The order is filled through the variant grid of
  the Sale Matrix module.
* Each style can use its own size scale (S to XL, 30 to 38, ...).
* Products carry a style code and a composition picked from a catalog
  (100% Polyester, 100% Polyamide, ...), shown on the order lines and the
  quotation.
""",
    "author": "Odoo Development Services",
    "license": "LGPL-3",
    "depends": ["sale_product_matrix", "sale_stock"],
    "data": [
        "security/ir.access.csv",
        "views/product_composition_views.xml",
        "views/product_template_views.xml",
        "views/sale_order_views.xml",
        "views/sale_size_distribution_menus.xml",
        "report/sale_order_report_templates.xml",
    ],
    "demo": [
        "demo/sale_size_distribution_demo.xml",
    ],
    "installable": True,
}
