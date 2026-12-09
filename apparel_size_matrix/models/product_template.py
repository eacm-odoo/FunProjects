from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.fields import Command

# Fields of a style that the users of the size matrix may set from a document.
SIZE_MATRIX_STYLE_FIELDS = {"hs_code", "image_1920"}


class ProductTemplate(models.Model):
    _inherit = "product.template"

    style_code = fields.Char(
        help="Code of the style, shared by all its colors and sizes.",
    )
    size_scale_id = fields.Many2one(
        comodel_name="product.size.scale",
        string="Size Scale",
        ondelete="set null",
        help="Scale offered when the style is added to the size matrix of a document.",
    )
    customer_code_ids = fields.One2many(
        comodel_name="product.customer.code",
        inverse_name="product_tmpl_id",
        string="Customer Codes",
    )
    # Stored so that the code of a style survives before its first variant exists:
    # with dynamic attributes, the variants are only created by the orders.
    hs_code = fields.Char(store=True, readonly=False)

    @api.depends("product_variant_ids.hs_code")
    def _compute_variant_hs_code(self):
        """Show the HS code shared by all the variants of the style.

        The code is stored on each variant, where the customs documents read it.
        A style without variants keeps its own code, given to its first variants.
        """
        for template in self:
            hs_codes = set(template.product_variant_ids.mapped("hs_code"))
            if len(hs_codes) == 1:
                template.hs_code = hs_codes.pop()
            elif hs_codes:
                template.hs_code = False
            else:
                template.hs_code = template.hs_code

    def _inverse_variant_hs_code(self):
        self._set_product_variant_field("hs_code", update_all_variants=True)

    # -------------------------------------------------------------------------
    # Size matrix
    # -------------------------------------------------------------------------

    def _get_size_matrix_values(self, role):
        """Return the attribute values of the given role linked to this style."""
        self.ensure_one()
        return self.valid_product_template_attribute_line_ids.filtered(
            lambda attribute_line: attribute_line.attribute_id.size_matrix_role == role,
        ).value_ids

    def _get_size_matrix_default_sizes(self):
        """Return the sizes offered as columns when the style is added to a document.

        Those are the sizes of the style that belong to its scale, or the whole scale
        when the style has none of them yet.
        """
        self.ensure_one()
        sizes = self._get_size_matrix_values("size")
        if not self.size_scale_id:
            return sizes
        return (sizes & self.size_scale_id.value_ids) or self.size_scale_id.value_ids

    def _check_size_matrix_attributes(self):
        """Refuse the styles whose variants depend on attributes the matrix lacks."""
        for template in self:
            other_lines = template.valid_product_template_attribute_line_ids.filtered(
                lambda attribute_line: not attribute_line.attribute_id.size_matrix_role,
            )
            if other_lines:
                raise UserError(
                    self.env._(
                        "%(product)s uses attributes that the size matrix does not show "
                        "(%(attributes)s): add it in Variant Detail.",
                        product=template.display_name,
                        attributes=", ".join(other_lines.attribute_id.mapped("name")),
                    ),
                )

    def _get_size_matrix_ptavs(self, attribute_values):
        """Return the values of the style matching the given attribute values.

        The values the style does not have yet are added to it first, so that the
        variant of any size, color and composition typed in a document can be
        created. Done as superuser: sales and purchase users may not edit products,
        while typing a new color or size in an order is part of their job.

        :param product.attribute.value attribute_values: values of the matrix roles
        :rtype: product.template.attribute.value
        """
        self.ensure_one()
        template = self.sudo()
        attribute_lines = template.attribute_line_ids.grouped("attribute_id")
        for attribute, values in attribute_values.grouped("attribute_id").items():
            attribute_line = attribute_lines.get(attribute)
            if not attribute_line:
                template.attribute_line_ids = [
                    Command.create({
                        "attribute_id": attribute.id,
                        "value_ids": [Command.set(values.ids)],
                    }),
                ]
            elif values - attribute_line.value_ids:
                attribute_line.value_ids = [
                    Command.link(value.id) for value in values - attribute_line.value_ids
                ]
        ptavs = (
            self.valid_product_template_attribute_line_ids.product_template_value_ids._only_active()
        ).filtered(lambda ptav: ptav.product_attribute_value_id in attribute_values)
        if ptavs.product_attribute_value_id != attribute_values:
            raise UserError(
                self.env._(
                    "%(values)s cannot be used on %(product)s.",
                    values=", ".join(
                        (attribute_values - ptavs.product_attribute_value_id).mapped("name"),
                    ),
                    product=self.display_name,
                ),
            )
        return ptavs

    @api.model
    def _get_size_matrix_editor_groups(self):
        """Return the groups allowed to edit styles from the size matrix of a document."""
        return [
            "sales_team.group_sale_salesman",
            "purchase.group_purchase_user",
            "account.group_account_invoice",
        ]

    @api.model
    def _check_size_matrix_editor(self):
        groups = self._get_size_matrix_editor_groups()
        if not any(self.env.user.has_group(group) for group in groups):
            raise AccessError(self.env._("You are not allowed to edit styles from a document."))

    @api.model
    def size_matrix_create_color(self, name):
        """Return the color of the given name, created if it does not exist yet.

        Called by the size matrix, where colors are typed on the fly. Created as
        superuser, since sales and purchase users may not create attribute values.

        :param str name: name of the color
        :return: the color, as `{"id": int, "display_name": str}`
        :rtype: dict
        """
        self._check_size_matrix_editor()
        name = (name or "").strip()
        attribute = self.env["product.attribute"]._get_size_matrix_attribute("color")
        if not name or not attribute:
            raise UserError(self.env._("Type the name of the color."))
        color = attribute.value_ids.filtered(
            lambda value: value.name.casefold() == name.casefold(),
        )[:1]
        if not color:
            color = (
                self.env["product.attribute.value"]
                .sudo()
                .create({"attribute_id": attribute.id, "name": name})
            )
        return {"id": color.id, "display_name": color.name}

    def size_matrix_write_style(self, values):
        """Write the image or the HS code of styles from the size matrix of a document.

        Sales and purchase users may not edit products: only these fields are opened
        to them, as superuser.

        :param dict values: values of `SIZE_MATRIX_STYLE_FIELDS`
        """
        self._check_size_matrix_editor()
        if not values or set(values) - SIZE_MATRIX_STYLE_FIELDS:
            raise AccessError(self.env._("Only the image and the HS code can be set here."))
        if "hs_code" in values:
            values = dict(values, hs_code=(values["hs_code"] or "").strip())
        self.sudo().write(values)
        return True

    def set_customer_code(self, partner_id, code):
        """Set the code a customer gives to this style, from the size matrix of a document.

        The code belongs to the commercial partner, so that every contact of the
        customer shares it. An empty code removes it.

        :param int partner_id: the customer
        :param str code: the code, or an empty string
        """
        self.ensure_one()
        partner = self.env["res.partner"].browse(partner_id).commercial_partner_id
        customer_code = self.customer_code_ids.filtered(
            lambda existing_code: existing_code.partner_id == partner,
        )
        code = (code or "").strip()
        if not code:
            customer_code.unlink()
        elif customer_code:
            customer_code.code = code
        else:
            self.env["product.customer.code"].create({
                "partner_id": partner.id,
                "product_tmpl_id": self.id,
                "code": code,
            })
        return True

    def _get_customer_code(self, partner):
        self.ensure_one()
        commercial_partner = partner.commercial_partner_id
        if not commercial_partner:
            return ""
        customer_code = self.customer_code_ids.filtered(
            lambda existing_code: existing_code.partner_id == commercial_partner,
        )[:1]
        return customer_code.code or ""
