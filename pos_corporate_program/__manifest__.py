{
    "name": "POS Corporate Programs",
    "version": "20.0.1.0.0",
    "category": "Sales/Point of Sale",
    "summary": "Employees of a corporate customer buy at the till on a periodic allowance",
    "description": """
POS Corporate Programs
======================
A corporate customer pays part of what its employees buy in the shop:

* Each program belongs to one corporate customer and lists its employees.
* Every employee gets an allowance per period (month, quarter or year).
* Only the products listed on the program can be sold under it, optionally at a
  negotiated pricelist.
* At the till the program covers the order up to the allowance left, through a
  Customer Account payment method, so the debt lands on the corporate customer.
  The employee pays the rest with any other payment method.
""",
    "author": "Odoo Development Services",
    "license": "LGPL-3",
    "depends": ["point_of_sale"],
    "data": [
        "security/ir.model.access.csv",
        "security/pos_corporate_program_security.xml",
        "views/pos_corporate_program_views.xml",
        "views/pos_corporate_program_member_views.xml",
        "views/pos_order_views.xml",
        "views/pos_corporate_program_menus.xml",
        "receipt/pos_order_receipt.xml",
    ],
    "demo": [
        "demo/pos_corporate_program_demo.xml",
    ],
    "assets": {
        "point_of_sale._assets_pos": [
            "pos_corporate_program/static/src/**/*",
        ],
    },
    "installable": True,
}
