from odoo import fields, models


class ProductSizeScale(models.Model):
    _name = "product.size.scale"
    _description = "Size Scale"
    _order = "sequence, id"

    name = fields.Char(required=True, translate=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    value_ids = fields.Many2many(
        comodel_name="product.attribute.value",
        relation="product_size_scale_value_rel",
        column1="scale_id",
        column2="value_id",
        string="Sizes",
        domain=[("attribute_id.size_matrix_role", "=", "size")],
        help="Sizes of the scale, in the order of the attribute values. A style picks "
        "the range it uses.",
    )
