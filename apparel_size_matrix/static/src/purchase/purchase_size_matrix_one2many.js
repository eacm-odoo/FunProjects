import { registry } from "@web/core/registry";
import {
    ProductLabelSectionAndNoteOne2Many,
    productLabelSectionAndNoteOne2Many,
} from "@account/components/product_label_section_and_note_o2m/product_label_section_and_note_field_o2m";
import { sizeMatrixOne2ManyMixin } from "../size_matrix_one2many/size_matrix_one2many";

export class PurchaseSizeMatrixOne2Many extends sizeMatrixOne2ManyMixin(
    ProductLabelSectionAndNoteOne2Many
) {
    get sizeMatrixStyleDomain() {
        return [["purchase_ok", "=", true]];
    }
}

export const purchaseSizeMatrixOne2Many = {
    ...productLabelSectionAndNoteOne2Many,
    component: PurchaseSizeMatrixOne2Many,
};

registry.category("fields").add("size_matrix_purchase_o2m", purchaseSizeMatrixOne2Many);
