import { registry } from "@web/core/registry";
import {
    SaleOrderLineOne2Many,
    saleOrderLineOne2Many,
} from "@sale/js/sale_order_line_field/sale_order_line_field";
import { sizeMatrixOne2ManyMixin } from "../size_matrix_one2many/size_matrix_one2many";

export class SaleSizeMatrixOne2Many extends sizeMatrixOne2ManyMixin(SaleOrderLineOne2Many) {
    get sizeMatrixStyleDomain() {
        return [["sale_ok", "=", true]];
    }
}

export const saleSizeMatrixOne2Many = {
    ...saleOrderLineOne2Many,
    component: SaleSizeMatrixOne2Many,
};

registry.category("fields").add("size_matrix_sale_o2m", saleSizeMatrixOne2Many);
