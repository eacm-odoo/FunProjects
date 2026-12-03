from collections import defaultdict

from odoo import models


class SaleOrder(models.Model):
    _inherit = "sale.order"

    def _get_size_distribution_lines(self):
        """Return the lines the quotation prints in the size distribution tables.

        Those are the variant lines of the products added through the grid, the
        same products the Sale Matrix report prints a grid for. The "Print Variant
        Grids" option of the order turns the tables off.
        """
        self.ensure_one()
        if not self.report_grids:
            return self.env["sale.order.line"]
        return self._get_order_lines_to_report().filtered(
            lambda line: (
                not line.display_type
                and not line.combo_item_id
                and line.is_configurable_product
                and line.product_template_id.product_add_mode == "matrix"
            )
        )

    def _get_size_distribution_tables(self):
        """Return one table per product, in the order the products appear on the order."""
        self.ensure_one()
        lines_by_product = self._get_size_distribution_lines().grouped("product_template_id")
        return [
            self._get_size_distribution_table(product_template, product_lines)
            for product_template, product_lines in lines_by_product.items()
        ]

    def _get_size_distribution_table(self, product_template, lines):
        """Return the size distribution of one product on this order.

        The columns and rows follow the variant grid of the product: the values of
        its first attribute (the sizes) are the columns, the values of the other
        attributes (the colors) are the rows. Rows without lines are left out.

        The unit price of a row is its amount divided by its quantity, so that
        quantity times price gives the amount even when the sizes of a color have
        different prices or discounts.

        :param product.template product_template: a product sold through the grid
        :param sale.order.line lines: the lines of that product
        :rtype: dict
        """
        self.ensure_one()
        matrix = product_template._get_template_matrix(
            company_id=self.company_id,
            currency_id=self.currency_id,
        )
        price_field = (
            "price_total" if self.company_price_include == "tax_included" else "price_subtotal"
        )
        lines_by_combination = defaultdict(lambda: self.env["sale.order.line"])
        for line in lines:
            combination = (
                line.product_template_attribute_value_ids
                | line.product_no_variant_attribute_value_ids
            )
            lines_by_combination[tuple(sorted(combination.ids))] |= line

        rows = []
        for row_header, *cells in matrix["matrix"]:
            cell_lines = [lines_by_combination[tuple(cell["ptav_ids"])] for cell in cells]
            row_lines = self.env["sale.order.line"].union(cell_lines)
            if not row_lines:
                continue
            quantity = sum(row_lines.mapped("product_uom_qty"))
            amount = sum(row_lines.mapped(price_field))
            rows.append({
                "name": row_header["name"],
                "quantities": [
                    sum(lines_of_cell.mapped("product_uom_qty")) for lines_of_cell in cell_lines
                ],
                "quantity": quantity,
                "price_unit": amount / quantity if quantity else 0.0,
                "amount": amount,
            })

        attribute_lines = product_template.valid_product_template_attribute_line_ids
        sizes = [header_cell["name"] for header_cell in matrix["header"][1:]]
        return {
            "product_template": product_template,
            "size_label": attribute_lines[:1].attribute_id.name,
            "row_label": ", ".join(attribute_lines[1:].attribute_id.mapped("name")),
            "sizes": sizes,
            "rows": rows,
            "size_quantities": [
                sum(row["quantities"][index] for row in rows) for index in range(len(sizes))
            ],
            "quantity": sum(row["quantity"] for row in rows),
            "amount": sum(row["amount"] for row in rows),
        }
