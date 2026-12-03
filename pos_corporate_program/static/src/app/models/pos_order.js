import { PosOrder } from "@point_of_sale/app/models/pos_order";
import { patch } from "@web/core/utils/patch";

patch(PosOrder.prototype, {
    get corporateProgram() {
        return this.corporate_member_id?.program_id;
    },
    /**
     * Payment lines made with the program's Customer Account method: the part
     * of the order the corporate customer pays.
     */
    getCorporatePaymentLines() {
        const method = this.corporateProgram?.payment_method_id;
        if (!method) {
            return [];
        }
        return this.payment_ids.filter((payment) => payment.payment_method_id?.id === method.id);
    },
    getCorporateAmount() {
        return this.getCorporatePaymentLines().reduce(
            (total, payment) => total + payment.getAmount(),
            0
        );
    },
    /**
     * Compare raw ids: the allowed templates are not all loaded in the till.
     */
    isCorporateProductAllowed(productTemplateId) {
        const program = this.corporateProgram;
        return !program || program.raw.product_tmpl_ids.includes(productTemplateId);
    },
});
