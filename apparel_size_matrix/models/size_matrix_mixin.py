import copy
import json

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.fields import Command


def _get_line_values(line, role):
    """Return the attribute values of the given matrix role on a document line.

    Sizes and colors come from the variant; compositions, which create no variant,
    from the values kept on the line.
    """
    if role == "composition":
        ptavs = line.product_no_variant_attribute_value_ids
    else:
        ptavs = line.product_id.product_template_attribute_value_ids
    return ptavs.filtered(
        lambda ptav: ptav.attribute_id.size_matrix_role == role,
    ).product_attribute_value_id


def _sort_values(values):
    return values.sorted(lambda value: (value.sequence, value.id))


def _format_values(values):
    return [{"id": value.id, "name": value.name} for value in _sort_values(values)]


class SizeMatrixMixin(models.AbstractModel):
    """Lines of a document entered and shown as a size matrix.

    One block per style (product template), with the sizes of its scale as columns
    and a row per color and composition. Each cell is the quantity of one line,
    whose variant is the size and the color of the cell. The matrix of the form is
    the computed `size_matrix`; the changes typed in it come back through the
    `size_matrix_update` onchange, which creates, updates or removes the lines.
    `size_matrix_layout` keeps what the lines cannot tell: the scale and sizes
    picked for each style and the rows added without quantities yet.

    The inheriting models implement the `_get_size_matrix_*` hooks.
    """

    _name = "size.matrix.mixin"
    _description = "Size Matrix of a Document"

    size_matrix_layout = fields.Json(
        help="Technical field: per style, the size scale, the sizes shown as columns and "
        "the rows added without quantities yet.",
    )
    size_matrix = fields.Json(
        compute="_compute_size_matrix",
        exportable=False,
        help="Technical field: the lines grouped by style, color and size, for the matrix "
        "of the form.",
    )
    size_matrix_update = fields.Char(
        store=False,
        help="Technical field: the changes typed in the size matrix, applied by an onchange.",
    )

    # -------------------------------------------------------------------------
    # Hooks
    # -------------------------------------------------------------------------

    def _get_size_matrix_depends(self):
        return ["size_matrix_layout"]

    def _get_size_matrix_lines_field(self):
        """Return the name of the one2many holding the lines of the document."""
        raise NotImplementedError

    def _get_size_matrix_quantity_field(self):
        raise NotImplementedError

    def _get_size_matrix_product_lines(self):
        """Return the product lines: no sections, notes, taxes or combo items."""
        raise NotImplementedError

    def _get_size_matrix_partner(self):
        """Return the customer whose product codes are shown."""
        raise NotImplementedError

    def _get_size_matrix_amount_field(self):
        """Return the line field giving the amounts of the matrix of the form."""
        return "price_total" if self.document_tax_mode == "tax_included" else "price_subtotal"

    def _get_size_matrix_line_prices(self, line):
        """Return the unit price, the amount and the tax names of a line, as the matrix
        of the form shows them.

        :rtype: dict
        """
        return {
            "price_unit": line.price_unit,
            "amount": line[self._get_size_matrix_amount_field()],
            "taxes": line.tax_ids.mapped("name"),
        }

    def _can_remove_size_matrix_lines(self):
        """Return whether a quantity set to zero removes the line, or keeps it at zero."""
        raise NotImplementedError

    def _prepare_size_matrix_line_values(self, product, quantity, composition_ptavs, sequence):
        Line = self.env[self._fields[self._get_size_matrix_lines_field()].comodel_name]
        return {
            **Line.default_get(list(Line._fields)),
            "product_id": product.id,
            self._get_size_matrix_quantity_field(): quantity,
            "product_no_variant_attribute_value_ids": [Command.set(composition_ptavs.ids)],
            "sequence": sequence,
        }

    def _setup_size_matrix_line(self, line, row_line):
        """Finish a line just created from the matrix.

        :param line: the new line
        :param row_line: a line of the same row, or an empty recordset for a new row
        """
        if not row_line:
            return
        has_technical_price = "technical_price_unit" in line._fields
        if has_technical_price and row_line.price_unit == row_line.technical_price_unit:
            # The row has the computed prices of its variants: the line computes its own.
            return
        # A row has one price: a new size of a color takes the price typed for the others.
        price_values = {"price_unit": row_line.price_unit}
        if has_technical_price:
            # The price computed for the variant, kept apart from the price of the row,
            # marks the latter as typed by hand, so that recomputes do not replace it.
            price_values["technical_price_unit"] = line.price_unit
        line.update(price_values)

    def _update_size_matrix_line_descriptions(self, lines):
        """Refresh the description of lines whose compositions changed."""
        return

    def _get_size_matrix_default_layout_style(self, template):
        """Return the layout of a style the document has not changed yet: its scale and
        the sizes of the product in it, without rows waiting for quantities."""
        return {
            "product_template_id": template.id,
            "scale_id": template.size_scale_id.id,
            "size_ids": template._get_size_matrix_default_sizes().ids,
            "pending_rows": [],
        }

    # -------------------------------------------------------------------------
    # Matrix of the form
    # -------------------------------------------------------------------------

    @api.depends(lambda self: self._get_size_matrix_depends())
    def _compute_size_matrix(self):
        for document in self:
            document.size_matrix = document._get_size_matrix()

    def _get_size_matrix_lines(self):
        """Return the product lines of the styles shown in the matrix."""
        return self._get_size_matrix_product_lines().filtered(
            lambda line: _get_line_values(line, "size") and _get_line_values(line, "color"),
        )

    def _get_size_matrix_layout(self):
        """Return a copy of the layout, to change it and assign it back."""
        return copy.deepcopy(self.size_matrix_layout or [])

    def _get_size_matrix(self, line_prices=None):
        """Return the lines of the document as the size matrix shows them.

        :param line_prices: function giving the prices of a line, as
            `_get_size_matrix_line_prices` (the default) does
        :rtype: dict
        """
        self.ensure_one()
        line_prices = line_prices or self._get_size_matrix_line_prices
        quantity_field = self._get_size_matrix_quantity_field()
        product_lines = self._get_size_matrix_product_lines()
        prices_by_line = {line: line_prices(line) for line in product_lines}
        matrix_lines = self._get_size_matrix_lines()
        lines_by_template = matrix_lines.grouped(lambda line: line.product_id.product_tmpl_id)
        layout_by_template_id = {
            style["product_template_id"]: style for style in self.size_matrix_layout or []
        }
        templates = self.env["product.template"].browse(list(layout_by_template_id)).exists()
        templates |= self.env["product.template"].union(lines_by_template)
        styles = [
            self._get_size_matrix_style(
                template,
                lines_by_template.get(template, self.env[matrix_lines._name]),
                layout_by_template_id.get(template.id)
                or self._get_size_matrix_default_layout_style(template),
                prices_by_line,
            )
            for template in templates
        ]
        lines_field = self._get_size_matrix_lines_field()
        all_lines = self[lines_field]
        return {
            "styles": styles,
            "other_lines": [
                {
                    "name": line.name or line.product_id.display_name or "",
                    "quantity": line[quantity_field],
                    "price_unit": prices_by_line[line]["price_unit"],
                    "taxes": ", ".join(prices_by_line[line]["taxes"]),
                    "amount": prices_by_line[line]["amount"],
                }
                for line in product_lines - matrix_lines
            ],
            "scales": [
                {"id": scale.id, "name": scale.name, "sizes": _format_values(scale.value_ids)}
                for scale in self.env["product.size.scale"].search([])
            ],
            "quantity": sum(style["quantity"] for style in styles),
            "next_sequence": max(all_lines.mapped("sequence"), default=0) + 1,
            "has_sections_or_notes": bool(all_lines - product_lines),
            "partner_id": self._get_size_matrix_partner().id,
            "color_attribute_id": (
                self.env["product.attribute"]._get_size_matrix_attribute("color").id
            ),
            "composition_attribute_id": (
                self.env["product.attribute"]._get_size_matrix_attribute("composition").id
            ),
        }

    def _get_size_matrix_columns(self, template, lines, layout_style):
        """Return the scale and the sizes shown as columns for a style: the sizes of
        its layout, plus any size that has a quantity.

        :rtype: tuple(product.size.scale, product.attribute.value)
        """
        scale = self.env["product.size.scale"].browse(layout_style.get("scale_id")).exists()
        scale = scale or template.size_scale_id
        sizes = self.env["product.attribute.value"].browse(layout_style["size_ids"]).exists()
        sizes |= self.env["product.attribute.value"].union(
            _get_line_values(line, "size") for line in lines
        )
        return scale, _sort_values(sizes)

    def _get_size_matrix_style(self, template, lines, layout_style, prices_by_line):
        """Return one block of the matrix: a style, its columns and its rows."""
        scale, sizes = self._get_size_matrix_columns(template, lines, layout_style)
        rows = [
            self._get_size_matrix_row(color, compositions, row_lines, sizes, prices_by_line)
            for color, compositions, row_lines in self._get_size_matrix_rows(
                lines, layout_style,
            )
        ]
        return {
            "product_template_id": template.id,
            "name": template.name,
            "style_code": template.style_code or "",
            "image_unique": str(template.write_date or ""),
            "has_image": bool(template.image_128),
            "hs_code": template.hs_code or "",
            "customer_code": template._get_customer_code(self._get_size_matrix_partner()),
            "scale": {"id": scale.id, "name": scale.name} if scale else False,
            "sizes": _format_values(sizes),
            "scale_sizes": _format_values(scale.value_ids if scale else sizes),
            "rows": rows,
            "quantity": sum(row["quantity"] for row in rows),
            "amount": sum(row["amount"] for row in rows),
            "sequence": max(lines.mapped("sequence"), default=0) or None,
        }

    def _get_size_matrix_rows(self, lines, layout_style):
        """Return the rows of a style: its lines grouped by color and compositions,
        then the rows added without quantities.

        :return: list of (color, compositions, lines)
        """
        rows = {}
        for line in lines:
            color = _get_line_values(line, "color")
            compositions = _get_line_values(line, "composition")
            key = (color.id, tuple(sorted(compositions.ids)))
            if key in rows:
                rows[key][2] |= line
            else:
                rows[key] = [color, compositions, line]
        Value = self.env["product.attribute.value"]
        for pending_row in layout_style.get("pending_rows", []):
            key = (pending_row["color_id"], tuple(sorted(pending_row["composition_ids"])))
            color = Value.browse(pending_row["color_id"]).exists()
            if key not in rows and color:
                compositions = Value.browse(pending_row["composition_ids"]).exists()
                rows[key] = [color, compositions, lines.browse()]
        return list(rows.values())

    def _get_size_matrix_row(self, color, compositions, lines, sizes, prices_by_line):
        quantity_field = self._get_size_matrix_quantity_field()
        quantity = sum(lines.mapped(quantity_field))
        prices = [prices_by_line[line] for line in lines]
        if quantity:
            price_unit = sum(
                line_prices["price_unit"] * line[quantity_field]
                for line, line_prices in zip(lines, prices, strict=True)
            ) / quantity
        else:
            price_unit = prices[0]["price_unit"] if prices else 0.0
        quantity_by_size = dict.fromkeys(sizes.ids, 0.0)
        for line in lines:
            size = _get_line_values(line, "size")
            quantity_by_size[size.id] = quantity_by_size.get(size.id, 0.0) + line[quantity_field]
        return {
            "key": f"{color.id}-{'.'.join(map(str, sorted(compositions.ids)))}",
            "color": {"id": color.id, "name": color.name},
            "compositions": _format_values(compositions),
            "cells": [
                {"size_id": size.id, "quantity": quantity_by_size[size.id]} for size in sizes
            ],
            "quantity": quantity,
            "price_unit": price_unit,
            "taxes": ", ".join(
                dict.fromkeys(tax for line_prices in prices for tax in line_prices["taxes"]),
            ),
            "amount": sum(line_prices["amount"] for line_prices in prices),
            "has_lines": bool(lines),
        }

    # -------------------------------------------------------------------------
    # PDF reports
    # -------------------------------------------------------------------------

    def _get_size_matrix_report_lines(self):
        """Return the lines printed in the size matrix, left out of the standard table."""
        self.ensure_one()
        return self._get_size_matrix_lines()

    def _get_size_matrix_report_amount_field(self):
        """Return the line field giving the printed amounts, as in the standard table."""
        return self._get_size_matrix_amount_field()

    def _get_size_matrix_report_line_prices(self, line):
        """Return the unit price, the amount and the tax labels of a line, as the PDF
        reports print them in the standard table.

        :rtype: dict
        """
        return {
            "price_unit": line.price_unit,
            "amount": line[self._get_size_matrix_report_amount_field()],
            "taxes": [tax.tax_label for tax in line.tax_ids if tax.tax_label],
        }

    def _get_size_matrix_report_description(self, template):
        """Return the description printed under the name of a style."""
        return template.description_sale

    def _get_size_matrix_report(self):
        """Return the size matrix printed on the PDF reports of the document."""
        self.ensure_one()
        matrix = self._get_size_matrix(line_prices=self._get_size_matrix_report_line_prices)
        return self._get_size_matrix_report_values(matrix)

    def _get_size_matrix_report_values(self, matrix):
        """Return a matrix as the PDF reports print it.

        Rows and styles without quantities are left out. The image and HS code
        columns are only printed when a style has one, the taxes when a row has some.

        :param dict matrix: a result of `_get_size_matrix`
        :rtype: dict
        """
        Template = self.env["product.template"]
        styles = []
        for style in matrix["styles"]:
            rows = [row for row in style["rows"] if row["quantity"]]
            if rows:
                template = Template.browse(style["product_template_id"])
                styles.append(
                    dict(
                        style,
                        rows=rows,
                        product_template=template,
                        description=self._get_size_matrix_report_description(template) or "",
                    ),
                )
        return {
            "styles": styles,
            "size_column_count": max((len(style["sizes"]) for style in styles), default=0),
            "show_images": any(style["has_image"] for style in styles),
            "show_hs_codes": any(style["hs_code"] for style in styles),
            "show_taxes": any(row["taxes"] for style in styles for row in style["rows"]),
            "quantity": sum(style["quantity"] for style in styles),
        }

    # -------------------------------------------------------------------------
    # Changes typed in the matrix
    # -------------------------------------------------------------------------

    @api.onchange("size_matrix_update")
    def _onchange_size_matrix_update(self):
        if not self.size_matrix_update:
            return
        changes = json.loads(self.size_matrix_update)
        # Cleared so that the same change typed again is applied again.
        self.size_matrix_update = False
        self._apply_size_matrix_changes(changes)

    def _apply_size_matrix_changes(self, changes):
        """Apply the changes typed in the matrix, in order.

        Each change is a dict with an `op` and the ids of the product template
        (`product_template_id`) and of the attribute values it concerns:

        * `add_style`: add an empty block for the style.
        * `remove_style`: remove the style and its lines.
        * `set_sizes`: pick the scale (`scale_id`) and the columns (`size_ids`).
        * `add_row`: add an empty row (`color_id`, `composition_ids`).
        * `remove_row`: remove a row and its lines.
        * `set_quantity`: set the quantity (`quantity`) of a cell (`size_id`) of a
          row, creating the variant and the line when needed.
        * `set_price`: set the unit price (`price_unit`) of all the lines of a row.
        * `set_compositions`: replace the compositions of a row by
          `new_composition_ids`.

        :param list changes: the changes
        """
        self.ensure_one()
        handlers = {
            "add_style": self._size_matrix_add_style,
            "remove_style": self._size_matrix_remove_style,
            "set_sizes": self._size_matrix_set_sizes,
            "add_row": self._size_matrix_add_row,
            "remove_row": self._size_matrix_remove_row,
            "set_quantity": self._size_matrix_set_quantity,
            "set_price": self._size_matrix_set_price,
            "set_compositions": self._size_matrix_set_compositions,
        }
        layout = self._get_size_matrix_layout()
        for change in changes:
            handler = handlers.get(change.get("op"))
            if not handler:
                raise ValidationError(self.env._("Unknown change in the size matrix."))
            handler(layout, change)
        self.size_matrix_layout = layout

    def _browse_size_matrix_values(self, value_ids, role):
        values = self.env["product.attribute.value"].browse(value_ids).exists()
        if len(values) != len(set(value_ids)) or any(
            value.attribute_id.size_matrix_role != role for value in values
        ):
            raise ValidationError(self.env._("Unknown size, color or composition."))
        return values

    def _browse_size_matrix_change(self, change):
        """Return the style, color and compositions a change is about."""
        template = self.env["product.template"].browse(change["product_template_id"]).exists()
        if not template:
            raise ValidationError(self.env._("This product does not exist anymore."))
        color = self._browse_size_matrix_values([change["color_id"]], "color")
        compositions = self._browse_size_matrix_values(
            change.get("composition_ids", []), "composition",
        )
        return template, color, compositions

    def _get_size_matrix_layout_style(self, layout, template):
        """Return the layout of a style, added with its default columns if missing."""
        for style in layout:
            if style["product_template_id"] == template.id:
                return style
        style = self._get_size_matrix_default_layout_style(template)
        layout.append(style)
        return style

    def _get_size_matrix_row_lines(self, template, color, compositions):
        return self._get_size_matrix_lines().filtered(
            lambda line: (
                line.product_id.product_tmpl_id == template
                and _get_line_values(line, "color") == color
                and _get_line_values(line, "composition") == compositions
            ),
        )

    def _remove_size_matrix_lines(self, lines):
        if not lines:
            return
        if self._can_remove_size_matrix_lines():
            self[self._get_size_matrix_lines_field()] -= lines
        else:
            lines.update({self._get_size_matrix_quantity_field(): 0.0})

    def _remove_size_matrix_pending_row(self, layout_style, color, compositions):
        layout_style["pending_rows"] = [
            pending_row
            for pending_row in layout_style.get("pending_rows", [])
            if (pending_row["color_id"], set(pending_row["composition_ids"]))
            != (color.id, set(compositions.ids))
        ]

    def _size_matrix_add_style(self, layout, change):
        template = self.env["product.template"].browse(change["product_template_id"]).exists()
        if not template:
            raise ValidationError(self.env._("This product does not exist anymore."))
        template._check_size_matrix_attributes()
        self._get_size_matrix_layout_style(layout, template)

    def _size_matrix_remove_style(self, layout, change):
        template_id = change["product_template_id"]
        self._remove_size_matrix_lines(
            self._get_size_matrix_lines().filtered(
                lambda line: line.product_id.product_tmpl_id.id == template_id,
            ),
        )
        layout[:] = [style for style in layout if style["product_template_id"] != template_id]

    def _size_matrix_set_sizes(self, layout, change):
        template = self.env["product.template"].browse(change["product_template_id"]).exists()
        if not template:
            raise ValidationError(self.env._("This product does not exist anymore."))
        scale = self.env["product.size.scale"].browse(change.get("scale_id")).exists()
        sizes = self._browse_size_matrix_values(change["size_ids"], "size")
        layout_style = self._get_size_matrix_layout_style(layout, template)
        layout_style["scale_id"] = scale.id
        layout_style["size_ids"] = sizes.ids

    def _size_matrix_add_row(self, layout, change):
        template, color, compositions = self._browse_size_matrix_change(change)
        layout_style = self._get_size_matrix_layout_style(layout, template)
        if self._get_size_matrix_row_lines(template, color, compositions):
            return
        self._remove_size_matrix_pending_row(layout_style, color, compositions)
        layout_style["pending_rows"].append({
            "color_id": color.id,
            "composition_ids": compositions.ids,
        })

    def _size_matrix_remove_row(self, layout, change):
        template, color, compositions = self._browse_size_matrix_change(change)
        self._remove_size_matrix_lines(
            self._get_size_matrix_row_lines(template, color, compositions),
        )
        layout_style = self._get_size_matrix_layout_style(layout, template)
        self._remove_size_matrix_pending_row(layout_style, color, compositions)

    def _size_matrix_set_quantity(self, layout, change):
        template, color, compositions = self._browse_size_matrix_change(change)
        size = self._browse_size_matrix_values([change["size_id"]], "size")
        quantity = float(change["quantity"])
        if quantity < 0:
            raise ValidationError(self.env._("A quantity cannot be negative."))
        quantity_field = self._get_size_matrix_quantity_field()
        row_lines = self._get_size_matrix_row_lines(template, color, compositions)
        cell_lines = row_lines.filtered(lambda line: _get_line_values(line, "size") == size)
        if len(cell_lines) > 1:
            raise ValidationError(
                self.env._(
                    "%(product)s is on several lines: change its quantity in Variant Detail.",
                    product=cell_lines[0].product_id.display_name,
                ),
            )
        if cell_lines:
            if quantity:
                cell_lines[quantity_field] = quantity
            else:
                self._remove_size_matrix_lines(cell_lines)
            return
        if not quantity:
            return
        template._check_size_matrix_attributes()
        ptavs = template._get_size_matrix_ptavs(size | color | compositions)
        product = template._create_product_variant(ptavs)
        if not product:
            raise UserError(
                self.env._(
                    "The variant %(size)s, %(color)s of %(product)s cannot be created.",
                    size=size.name,
                    color=color.name,
                    product=template.display_name,
                ),
            )
        composition_ptavs = ptavs.filtered(
            lambda ptav: ptav.attribute_id.size_matrix_role == "composition",
        )
        lines_field = self._get_size_matrix_lines_field()
        sequence = max(row_lines.mapped("sequence"), default=0) or change.get("sequence") or (
            max(self[lines_field].mapped("sequence"), default=0) + 1
        )
        line_values = self._prepare_size_matrix_line_values(
            product, quantity, composition_ptavs, sequence,
        )
        lines = self[lines_field]
        self.update({lines_field: [Command.create(line_values)]})
        self._setup_size_matrix_line(self[lines_field] - lines, row_lines[:1])
        layout_style = self._get_size_matrix_layout_style(layout, template)
        self._remove_size_matrix_pending_row(layout_style, color, compositions)

    def _size_matrix_set_price(self, layout, change):
        template, color, compositions = self._browse_size_matrix_change(change)
        price_unit = float(change["price_unit"])
        if price_unit < 0:
            raise ValidationError(self.env._("A price cannot be negative."))
        self._get_size_matrix_row_lines(template, color, compositions).update({
            "price_unit": price_unit,
        })

    def _size_matrix_set_compositions(self, layout, change):
        template, color, compositions = self._browse_size_matrix_change(change)
        new_compositions = self._browse_size_matrix_values(
            change["new_composition_ids"], "composition",
        )
        if new_compositions == compositions:
            return
        layout_style = self._get_size_matrix_layout_style(layout, template)
        new_key = (color.id, set(new_compositions.ids))
        if self._get_size_matrix_row_lines(template, color, new_compositions) or any(
            (pending_row["color_id"], set(pending_row["composition_ids"])) == new_key
            for pending_row in layout_style.get("pending_rows", [])
        ):
            raise UserError(
                self.env._(
                    "%(color)s already has a row with this composition.",
                    color=color.name,
                ),
            )
        row_lines = self._get_size_matrix_row_lines(template, color, compositions)
        if row_lines:
            new_ptavs = template._get_size_matrix_ptavs(new_compositions)
            for line in row_lines:
                line.product_no_variant_attribute_value_ids = (
                    line.product_no_variant_attribute_value_ids.filtered(
                        lambda ptav: ptav.attribute_id.size_matrix_role != "composition",
                    )
                    | new_ptavs
                )
            self._update_size_matrix_line_descriptions(row_lines)
        for pending_row in layout_style.get("pending_rows", []):
            if (pending_row["color_id"], set(pending_row["composition_ids"])) == (
                color.id,
                set(compositions.ids),
            ):
                pending_row["composition_ids"] = new_compositions.ids
