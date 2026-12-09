import { Component, proxy, t, useProps } from "@odoo/owl";
import { ConfirmationDialog } from "@web/core/confirmation_dialog/confirmation_dialog";
import { Dropdown } from "@web/core/dropdown/dropdown";
import { DropdownItem } from "@web/core/dropdown/dropdown_item";
import { _t } from "@web/core/l10n/translation";
import { useService } from "@web/core/utils/hooks";
import { getDataURLFromFile } from "@web/core/utils/urls";
import { formatFloat, formatMonetary } from "@web/views/fields/formatters";
import { parseFloat } from "@web/views/fields/parsers";
import { Many2XAutocomplete } from "@web/views/fields/relational_utils";
import { SelectCreateDialog } from "@web/views/view_dialogs/select_create_dialog";

const EMPTY_MATRIX = {
    styles: [],
    other_lines: [],
    scales: [],
    quantity: 0,
    next_sequence: 1,
    has_sections_or_notes: false,
    partner_id: false,
    color_attribute_id: false,
    composition_attribute_id: false,
};

// Photo, customer code, HS code, composition, color | sizes | quantity, unit price,
// taxes, amount.
const COLUMNS_BEFORE_SIZES = 6;
const COLUMNS_AFTER_SIZES = 4;

/**
 * Size matrix of a document (sales order, purchase order, invoice): one block per
 * style, its sizes as columns and a row per color and composition.
 *
 * The matrix is the `size_matrix` field of the document, computed on the server.
 * Every change typed in it is sent through the `size_matrix_update` field, whose
 * onchange creates, updates or removes the lines; the document is saved as usual.
 * The image, HS code and customer code belong to the product: they are written on
 * it at once, and shown from local state until the next refresh of the matrix.
 */
export class SizeMatrix extends Component {
    static template = "apparel_size_matrix.SizeMatrix";
    static components = { Dropdown, DropdownItem, Many2XAutocomplete };

    props = useProps({
        record: t.object(),
        readonly: t.boolean().optional(false),
        // Products offered by "Add a style".
        styleDomain: t.array().optional([]),
    });

    setup() {
        this.orm = useService("orm");
        this.dialog = useService("dialog");
        this.notification = useService("notification");
        this.state = proxy({
            customerCodes: {},
            hsCodes: {},
            imageVersions: {},
        });
    }

    get matrix() {
        return this.props.record.data.size_matrix || EMPTY_MATRIX;
    }

    get isEditable() {
        return !this.props.readonly;
    }

    get currencyId() {
        return this.props.record.data.currency_id?.id;
    }

    /** The customer whose codes are shown, as the document gives it. */
    get partnerId() {
        return this.matrix.partner_id;
    }

    get sizeColumnCount() {
        return Math.max(1, ...this.matrix.styles.map((style) => style.sizes.length));
    }

    get columnCount() {
        return (
            COLUMNS_BEFORE_SIZES +
            this.sizeColumnCount +
            COLUMNS_AFTER_SIZES +
            (this.isEditable ? 1 : 0)
        );
    }

    get summaryColumnCount() {
        return COLUMNS_AFTER_SIZES + (this.isEditable ? 1 : 0);
    }

    getBlockRowCount(style) {
        // Scale row, size names, the rows, and the row adding a color.
        return 2 + style.rows.length + (this.isEditable ? 1 : 0);
    }

    getPaddingCells(style) {
        return Array.from(
            { length: this.sizeColumnCount - style.sizes.length },
            (_value, index) => index
        );
    }

    // -------------------------------------------------------------------------
    // Changes
    // -------------------------------------------------------------------------

    /**
     * Send changes to the server: the onchange of `size_matrix_update` applies them
     * to the lines (see `_apply_size_matrix_changes`).
     */
    async applyChanges(changes) {
        await this.props.record.update({ size_matrix_update: JSON.stringify(changes) });
    }

    getStyleChange(style, op, values = {}) {
        return { op, product_template_id: style.product_template_id, ...values };
    }

    getRowChange(style, row, op, values = {}) {
        return this.getStyleChange(style, op, {
            color_id: row.color.id,
            composition_ids: row.compositions.map((composition) => composition.id),
            sequence: style.sequence,
            ...values,
        });
    }

    // -------------------------------------------------------------------------
    // Styles
    // -------------------------------------------------------------------------

    onAddStyle() {
        this.dialog.add(SelectCreateDialog, {
            resModel: "product.template",
            title: _t("Add a style"),
            domain: this.props.styleDomain,
            multiSelect: false,
            noCreate: true,
            onSelected: async ([productTemplateId]) => {
                await this.applyChanges([
                    { op: "add_style", product_template_id: productTemplateId },
                ]);
            },
        });
    }

    onRemoveStyle(style) {
        this.dialog.add(ConfirmationDialog, {
            body: _t("Remove %(style)s and all its quantities from this document?", {
                style: style.name,
            }),
            confirmLabel: _t("Remove"),
            confirm: () => this.applyChanges([this.getStyleChange(style, "remove_style")]),
            cancel: () => {},
        });
    }

    getStyleTitle(style) {
        return style.style_code ? `${style.name} - ${style.style_code}` : style.name;
    }

    getStyleSummary(style) {
        return _t("%(colors)s colors - %(quantity)s units - %(amount)s", {
            colors: style.rows.length,
            quantity: this.formatQuantity(style.quantity),
            amount: this.formatAmount(style.amount),
        });
    }

    // -------------------------------------------------------------------------
    // Sizes
    // -------------------------------------------------------------------------

    isSizeSelected(style, size) {
        return style.sizes.some((selectedSize) => selectedSize.id === size.id);
    }

    getRangeSizeId(style, bound) {
        const selectedSizes = style.scale_sizes.filter((size) => this.isSizeSelected(style, size));
        const size = bound === "from" ? selectedSizes[0] : selectedSizes.at(-1);
        return size?.id;
    }

    async setSizes(style, scale, sizeIds) {
        await this.applyChanges([
            this.getStyleChange(style, "set_sizes", {
                scale_id: scale?.id || false,
                size_ids: sizeIds,
            }),
        ]);
    }

    async onScaleSelected(style, scale) {
        await this.setSizes(
            style,
            scale,
            scale.sizes.map((size) => size.id)
        );
    }

    async onRangeChange(style, bound, ev) {
        const sizeIds = style.scale_sizes.map((size) => size.id);
        const fromIndex = sizeIds.indexOf(
            bound === "from" ? Number(ev.target.value) : this.getRangeSizeId(style, "from")
        );
        const toIndex = sizeIds.indexOf(
            bound === "to" ? Number(ev.target.value) : this.getRangeSizeId(style, "to")
        );
        const [first, last] = [Math.max(fromIndex, 0), toIndex < 0 ? sizeIds.length - 1 : toIndex];
        await this.setSizes(
            style,
            style.scale,
            sizeIds.slice(Math.min(first, last), Math.max(first, last) + 1)
        );
    }

    async toggleSize(style, size) {
        const sizeIds = style.scale_sizes
            .filter((scaleSize) =>
                scaleSize.id === size.id
                    ? !this.isSizeSelected(style, scaleSize)
                    : this.isSizeSelected(style, scaleSize)
            )
            .map((scaleSize) => scaleSize.id);
        await this.setSizes(style, style.scale, sizeIds);
    }

    async selectAllSizes(style) {
        await this.setSizes(
            style,
            style.scale,
            style.scale_sizes.map((size) => size.id)
        );
    }

    async deselectAllSizes(style) {
        await this.setSizes(style, style.scale, []);
    }

    // -------------------------------------------------------------------------
    // Rows (colors) and compositions
    // -------------------------------------------------------------------------

    getColorDomain() {
        return [["attribute_id", "=", this.matrix.color_attribute_id]];
    }

    getCompositionDomain(row) {
        return [
            ["attribute_id", "=", this.matrix.composition_attribute_id],
            ["id", "not in", row.compositions.map((composition) => composition.id)],
        ];
    }

    getColorActiveActions() {
        return { create: true, createEdit: false, link: true };
    }

    getCompositionActiveActions() {
        return { create: false, createEdit: false, link: true };
    }

    async addColors(style, colors) {
        if (!colors?.length) {
            return;
        }
        // A new color starts with the compositions of the last row of the style.
        const compositionIds = (style.rows.at(-1)?.compositions || []).map(
            (composition) => composition.id
        );
        await this.applyChanges(
            colors.map((color) =>
                this.getStyleChange(style, "add_row", {
                    color_id: color.id,
                    composition_ids: compositionIds,
                })
            )
        );
    }

    async quickCreateColor(style, name) {
        const color = await this.orm.call("product.template", "size_matrix_create_color", [name]);
        await this.addColors(style, [color]);
    }

    async removeRow(style, row) {
        await this.applyChanges([this.getRowChange(style, row, "remove_row")]);
    }

    async setCompositions(style, row, compositionIds) {
        await this.applyChanges([
            this.getRowChange(style, row, "set_compositions", {
                new_composition_ids: compositionIds,
            }),
        ]);
    }

    async addCompositions(style, row, records) {
        if (!records?.length) {
            return;
        }
        const compositionIds = row.compositions.map((composition) => composition.id);
        for (const record of records) {
            if (!compositionIds.includes(record.id)) {
                compositionIds.push(record.id);
            }
        }
        await this.setCompositions(style, row, compositionIds);
    }

    async removeComposition(style, row, compositionToRemove) {
        await this.setCompositions(
            style,
            row,
            row.compositions
                .filter((composition) => composition.id !== compositionToRemove.id)
                .map((composition) => composition.id)
        );
    }

    // -------------------------------------------------------------------------
    // Quantities and prices
    // -------------------------------------------------------------------------

    parseNumber(input) {
        try {
            return input.value.trim() ? parseFloat(input.value) : 0;
        } catch {
            return NaN;
        }
    }

    async onCellChange(style, row, cell, ev) {
        const input = ev.target;
        const quantity = this.parseNumber(input);
        if (Number.isNaN(quantity) || quantity < 0) {
            input.value = this.formatCellQuantity(cell.quantity);
            this.notification.add(_t("Type a quantity of zero or more."), { type: "danger" });
            return;
        }
        if (quantity === cell.quantity) {
            return;
        }
        try {
            await this.applyChanges([
                this.getRowChange(style, row, "set_quantity", { size_id: cell.size_id, quantity }),
            ]);
        } catch (error) {
            input.value = this.formatCellQuantity(cell.quantity);
            throw error;
        }
    }

    async onPriceChange(style, row, ev) {
        const input = ev.target;
        const priceUnit = this.parseNumber(input);
        if (Number.isNaN(priceUnit) || priceUnit < 0) {
            input.value = this.formatPrice(row.price_unit);
            this.notification.add(_t("Type a price of zero or more."), { type: "danger" });
            return;
        }
        await this.applyChanges([
            this.getRowChange(style, row, "set_price", { price_unit: priceUnit }),
        ]);
    }

    // -------------------------------------------------------------------------
    // Style fields written on the product
    // -------------------------------------------------------------------------

    hasImage(style) {
        return Boolean(this.state.imageVersions[style.product_template_id]) || style.has_image;
    }

    getImageUrl(style) {
        const version =
            this.state.imageVersions[style.product_template_id] || style.image_unique;
        return `/web/image/product.template/${style.product_template_id}/image_128?unique=${encodeURIComponent(version)}`;
    }

    async onImageChange(style, ev) {
        const input = ev.target;
        const [file] = input.files;
        if (!file) {
            return;
        }
        const dataUrl = await getDataURLFromFile(file);
        input.value = "";
        await this.orm.call("product.template", "size_matrix_write_style", [
            [style.product_template_id],
            { image_1920: dataUrl.split(",")[1] },
        ]);
        this.state.imageVersions[style.product_template_id] = String(Date.now());
    }

    getHsCode(style) {
        return this.state.hsCodes[style.product_template_id] ?? style.hs_code;
    }

    async onHsCodeChange(style, ev) {
        const hsCode = ev.target.value.trim();
        await this.orm.call("product.template", "size_matrix_write_style", [
            [style.product_template_id],
            { hs_code: hsCode },
        ]);
        this.state.hsCodes[style.product_template_id] = hsCode;
    }

    getCustomerCodeKey(style) {
        return `${this.partnerId}-${style.product_template_id}`;
    }

    getCustomerCode(style) {
        return this.state.customerCodes[this.getCustomerCodeKey(style)] ?? style.customer_code;
    }

    async onCustomerCodeChange(style, ev) {
        const input = ev.target;
        if (!this.partnerId) {
            input.value = this.getCustomerCode(style);
            this.notification.add(_t("This document has no customer to give the code to."), {
                type: "warning",
            });
            return;
        }
        const code = input.value.trim();
        await this.orm.call("product.template", "set_customer_code", [
            [style.product_template_id],
            this.partnerId,
            code,
        ]);
        this.state.customerCodes[this.getCustomerCodeKey(style)] = code;
    }

    // -------------------------------------------------------------------------
    // Formatting
    // -------------------------------------------------------------------------

    formatQuantity(value) {
        return formatFloat(value, { digits: [16, 2], trailingZeros: false });
    }

    formatCellQuantity(value) {
        return value ? this.formatQuantity(value) : "";
    }

    formatPrice(value) {
        return formatFloat(value, { digits: [16, 2] });
    }

    formatAmount(value) {
        return formatMonetary(value, { currencyId: this.currencyId });
    }
}
