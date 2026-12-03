import { TicketScreen } from "@point_of_sale/app/screens/ticket_screen/ticket_screen";
import { patch } from "@web/core/utils/patch";

patch(TicketScreen.prototype, {
    async onDoRefund() {
        // Keep the employee on the refund, so the program gets its share back
        // and the allowance is restored.
        const refundedOrder = this.getSelectedOrder();
        await super.onDoRefund(...arguments);
        const member = refundedOrder?.corporate_member_id;
        const destinationOrder = this.pos.getOrder();
        if (member && destinationOrder && !destinationOrder.corporate_member_id) {
            destinationOrder.corporate_member_id = member;
        }
    },
});
