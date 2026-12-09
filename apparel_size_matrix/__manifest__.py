{
    "name": "Apparel Size Matrix",
    "version": "20.0.1.0.0",
    "category": "Sales/Sales",
    "summary": "Apparel orders typed and printed as a matrix: sizes as columns, colors as rows",
    "description": """
Apparel Size Matrix
===================
Enters and prints apparel orders the way they are read: one block per style, the
sizes of its scale as columns and one row per color and composition, with the
quantity, unit price and amount of each row.

* Size, color and composition are native product attributes. Size and color
  create the variants when a quantity is typed (dynamic variants), so stock,
  deliveries and invoices are kept per size and color. Composition is a
  multi-select attribute carried by each line.
* Size scales (letters XS to XXL, waist 26 to 52, one size) give the columns;
  each style picks its own range.
* Colors can be created from the order; the style image, HS code and the code
  each customer gives to the style are set from the order too.
* Sales orders, purchase orders, customer invoices and vendor bills share the
  matrix. A purchase order names the customer the goods are bought for, whose
  product codes it and its bills show. Invoices keep the compositions and the
  sizes picked on their orders.
* Confirming a purchase order bought for a customer creates the quotation of
  that customer in draft, with the same styles, rows and quantities, linked
  line by line to the purchase order.
* Quotations, sales orders, pro-forma invoices, requests for quotation, purchase
  orders, invoices and bills print the styles as a matrix; the image and HS code
  columns only when a style has one. Invoices and bills print compact.
""",
    "author": "Odoo Development Services",
    "license": "LGPL-3",
    "depends": ["purchase_stock", "sale_purchase", "sale_stock", "stock_delivery"],
    "data": [
        "security/ir.access.csv",
        "data/product_attribute_data.xml",
        "views/product_attribute_views.xml",
        "views/product_size_scale_views.xml",
        "views/product_customer_code_views.xml",
        "views/product_template_views.xml",
        "views/sale_order_views.xml",
        "views/purchase_order_views.xml",
        "views/account_move_views.xml",
        "views/apparel_size_matrix_menus.xml",
        "report/size_matrix_report_templates.xml",
        "report/sale_order_report_templates.xml",
        "report/purchase_order_report_templates.xml",
        "report/account_move_report_templates.xml",
    ],
    "demo": [
        "demo/apparel_size_matrix_demo.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "apparel_size_matrix/static/src/size_matrix/**/*",
            "apparel_size_matrix/static/src/size_matrix_one2many/**/*",
            "apparel_size_matrix/static/src/sale/**/*",
            "apparel_size_matrix/static/src/purchase/**/*",
            "apparel_size_matrix/static/src/account/**/*",
        ],
        "web.report_assets_common": [
            "apparel_size_matrix/static/src/report/**/*",
        ],
    },
    "installable": True,
}
