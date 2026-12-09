import { registry } from "@web/core/registry";
import {
    ProductLabelSectionAndNoteOne2Many,
    productLabelSectionAndNoteOne2Many,
} from "@account/components/product_label_section_and_note_o2m/product_label_section_and_note_field_o2m";
import { sizeMatrixOne2ManyMixin } from "../size_matrix_one2many/size_matrix_one2many";

const SALE_MOVE_TYPES = ["out_invoice", "out_refund", "out_receipt"];

export class AccountSizeMatrixOne2Many extends sizeMatrixOne2ManyMixin(
    ProductLabelSectionAndNoteOne2Many
) {
    get sizeMatrixStyleDomain() {
        const isSale = SALE_MOVE_TYPES.includes(this.props.record.data.move_type);
        return [[isSale ? "sale_ok" : "purchase_ok", "=", true]];
    }
}

export const accountSizeMatrixOne2Many = {
    ...productLabelSectionAndNoteOne2Many,
    component: AccountSizeMatrixOne2Many,
};

registry.category("fields").add("size_matrix_account_o2m", accountSizeMatrixOne2Many);
