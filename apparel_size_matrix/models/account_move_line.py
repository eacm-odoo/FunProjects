from odoo import fields, models


class AccountMoveLine(models.Model):
    _inherit = "account.move.line"

    product_no_variant_attribute_value_ids = fields.Many2many(
        comodel_name="product.template.attribute.value",
        string="Extra Values",
        ondelete="restrict",
        help="Values of the attributes that create no variant, such as the composition, "
        "as on the sales and purchase lines.",
    )
