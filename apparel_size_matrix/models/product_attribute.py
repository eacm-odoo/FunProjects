from odoo import api, fields, models
from odoo.exceptions import ValidationError


class ProductAttribute(models.Model):
    _inherit = "product.attribute"

    size_matrix_role = fields.Selection(
        selection=[
            ("size", "Size"),
            ("color", "Color"),
            ("composition", "Composition"),
        ],
        string="Size Matrix Role",
        copy=False,
        help="Place of the attribute in the size matrix of the orders and invoices: "
        "the sizes are the columns, the colors the rows, and the compositions are "
        "picked on each row.",
    )

    _size_matrix_role_uniq = models.Constraint(
        "unique (size_matrix_role)",
        "Another attribute already has this role in the size matrix.",
    )

    @api.constrains("size_matrix_role", "create_variant", "display_type")
    def _check_size_matrix_role(self):
        for attribute in self:
            if attribute.size_matrix_role in ("size", "color") and (
                attribute.create_variant == "no_variant"
            ):
                raise ValidationError(
                    self.env._(
                        "The sizes and the colors of the matrix are variants: the attribute "
                        "%(attribute)s must create variants.",
                        attribute=attribute.name,
                    ),
                )
            if attribute.size_matrix_role == "composition" and attribute.display_type != "multi":
                raise ValidationError(
                    self.env._(
                        "Several compositions can be picked on a row: the attribute "
                        "%(attribute)s must use the Multi-checkbox display type.",
                        attribute=attribute.name,
                    ),
                )

    @api.model
    def _get_size_matrix_attribute(self, role):
        return self.search([("size_matrix_role", "=", role)], limit=1)
