from odoo import fields, models
from odoo.fields import Command
from odoo.tools import get_lang


class PurchaseOrder(models.Model):
    _name = "purchase.order"
    _inherit = ["purchase.order", "size.matrix.mixin"]

    customer_id = fields.Many2one(
        comodel_name="res.partner",
        string="Customer",
        index="btree_not_null",
        tracking=True,
        check_company=True,
        help="Customer the goods are bought for. The size matrix shows its product codes.",
    )

    def _get_size_matrix_depends(self):
        return [
            *super()._get_size_matrix_depends(),
            "order_line.product_id",
            "order_line.product_qty",
            "order_line.price_unit",
            "order_line.price_subtotal",
            "order_line.price_total",
            "order_line.tax_ids",
            "order_line.sequence",
            "order_line.display_type",
            "order_line.name",
            "order_line.product_no_variant_attribute_value_ids",
            "document_tax_mode",
            "customer_id",
            "currency_id",
        ]

    def _get_size_matrix_lines_field(self):
        return "order_line"

    def _get_size_matrix_quantity_field(self):
        return "product_qty"

    def _get_size_matrix_product_lines(self):
        return self.order_line.filtered(lambda line: not line.display_type)

    def _get_size_matrix_partner(self):
        return self.customer_id

    def _can_remove_size_matrix_lines(self):
        return self.state in ("draft", "sent", "to approve")

    def _setup_size_matrix_line(self, line, row_line):
        # As in the variant grid of purchase_product_matrix: the unit, the description
        # and the taxes of a purchase line come from an onchange, not from computes.
        line._product_id_change()
        super()._setup_size_matrix_line(line, row_line)

    def _update_size_matrix_line_descriptions(self, lines):
        # The description lists the compositions, but is only set with the product.
        lang = get_lang(self.env, self.partner_id.lang).code
        for line in lines:
            product_lang = line.product_id.with_context(
                lang=lang,
                partner_id=None,
                company_id=line.company_id.id,
            )
            line.name = line._get_product_purchase_description(product_lang)

    # -------------------------------------------------------------------------
    # Quotation of the customer
    # -------------------------------------------------------------------------

    def button_approve(self, force=False):
        result = super().button_approve(force=force)
        self.filtered(lambda order: order.state == "purchase")._create_customer_quotations()
        return result

    def _create_customer_quotations(self):
        """Create a draft quotation for the customer of each order with the goods
        bought for it, its lines linked to the purchase lines they sell.

        A line already linked to a sales line is left out, so that approving an
        order again, after a cancellation, does not quote its goods twice.
        """
        for order in self.filtered("customer_id"):
            purchase_lines = order.order_line.filtered(
                lambda line: (
                    not line.display_type
                    and not line.sale_line_id
                    and line.product_id.sale_ok
                    and line.uom_id.compare(line.product_qty, 0.0) > 0
                ),
            )
            if not purchase_lines:
                continue
            # The buyer confirming the order may have no right on sales; the quotation
            # is made for the salespeople, as sale_purchase makes purchase orders for
            # the buyers.
            sale_order = (
                self.env["sale.order"]
                .with_company(order.company_id)
                .sudo()
                .create(order._prepare_customer_quotation_values(purchase_lines))
            )
            sale_order.message_post_with_source(
                "mail.message_origin_link",
                render_values={"self": sale_order, "origin": order},
                subtype_xmlid="mail.mt_note",
            )
            order.message_post(
                body=self.env._(
                    "Quotation %s created for the customer.", sale_order._get_html_link(),
                ),
            )

    def _prepare_customer_quotation_values(self, purchase_lines):
        """Return the values of the quotation selling `purchase_lines` to the customer:
        the styles keep the sizes picked on the order, without its empty rows."""
        self.ensure_one()
        template_ids = purchase_lines.product_id.product_tmpl_id.ids
        return {
            "partner_id": self.customer_id.id,
            "company_id": self.company_id.id,
            "origin": self.name,
            "size_matrix_layout": [
                {**style, "pending_rows": []}
                for style in self.size_matrix_layout or []
                if style["product_template_id"] in template_ids
            ],
            "order_line": [
                Command.create(line._prepare_customer_quotation_line_values())
                for line in purchase_lines
            ],
        }

    # -------------------------------------------------------------------------
    # Request for quotation and purchase order reports
    # -------------------------------------------------------------------------

    def _get_size_matrix_report_amount_field(self):
        # The purchase order prints the amounts without taxes.
        return "price_subtotal"

    def _get_size_matrix_report_description(self, template):
        return template.description_purchase
