from odoo import fields, models


class ProductCustomerCode(models.Model):
    _name = "product.customer.code"
    _description = "Customer Product Code"
    _order = "partner_id, product_tmpl_id"
    _rec_name = "code"

    partner_id = fields.Many2one(
        comodel_name="res.partner",
        string="Customer",
        required=True,
        index=True,
        ondelete="cascade",
    )
    product_tmpl_id = fields.Many2one(
        comodel_name="product.template",
        string="Product",
        required=True,
        index=True,
        ondelete="cascade",
    )
    code = fields.Char(required=True, help="Code the customer gives to the product.")

    _partner_product_uniq = models.Constraint(
        "unique (partner_id, product_tmpl_id)",
        "This customer already has a code for this product.",
    )
