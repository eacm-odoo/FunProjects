import { GeneratePrinterData } from "@point_of_sale/app/utils/printer/generate_printer_data";
import { patch } from "@web/core/utils/patch";

patch(GeneratePrinterData.prototype, {
    /**
     * Mirror of ``order_receipt_generate_data`` in
     * ``receipt/pos_order_receipt.py``: both must produce the same keys.
     */
    generateReceiptData() {
        const data = super.generateReceiptData(...arguments);
        const order = this.order;
        const member = order?.corporate_member_id;
        if (member) {
            const covered = order.getCorporateAmount();
            // Known only when this till checked the balance for the order.
            const remaining = order.uiState?.corporateRemaining;
            data.extra_data.corporate_program = {
                program: member.program_id?.name || "",
                employee: member.name,
                covered: this.formatCurrency(covered),
                remaining:
                    remaining === undefined
                        ? false
                        : this.formatCurrency(Math.max(remaining - covered, 0)),
            };
        }
        return data;
    },
});
