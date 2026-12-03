import { PosStore } from "@point_of_sale/app/services/pos_store";
import { AlertDialog } from "@web/core/confirmation_dialog/confirmation_dialog";
import { _t } from "@web/core/l10n/translation";
import { patch } from "@web/core/utils/patch";

patch(PosStore.prototype, {
    async addLineToOrder(vals, order, opts = {}, configure = true) {
        if (order.corporate_member_id && !opts.force && !vals.refunded_orderline_id) {
            const template = vals.product_tmpl_id;
            const templateId = typeof template === "number" ? template : template?.id;
            if (templateId && !order.isCorporateProductAllowed(templateId)) {
                const product = this.models["product.template"].get(templateId);
                this.dialog.add(AlertDialog, {
                    title: _t("Product not covered"),
                    body: _t("%(product)s is not part of the corporate program %(program)s.", {
                        product: product?.display_name || "",
                        program: order.corporateProgram.name,
                    }),
                });
                return;
            }
        }
        return await super.addLineToOrder(...arguments);
    },
    setPartnerToCurrentOrder(partner) {
        const order = this.getOrder();
        // Picking another customer takes the order out of the program.
        if (
            order?.corporate_member_id &&
            partner?.id !== order.corporateProgram.partner_id?.id
        ) {
            this.removeCorporateProgram(order);
        }
        return super.setPartnerToCurrentOrder(...arguments);
    },
    async fetchCorporateBalance(member) {
        return await this.data.call("pos.corporate.program.member", "get_pos_balance", [
            [member.id],
        ]);
    },
    /**
     * Put the order under the employee's program: the corporate customer
     * becomes the order's customer and the program's prices apply.
     *
     * @returns {Promise<number|false>} the allowance left, or false when the
     * program could not be applied.
     */
    async applyCorporateMember(order, member) {
        const program = member.program_id;
        const notCovered = order.lines.filter(
            (line) => !program.raw.product_tmpl_ids.includes(line.product_id?.product_tmpl_id?.id)
        );
        if (notCovered.length) {
            this.dialog.add(AlertDialog, {
                title: _t("Products not covered"),
                body: _t(
                    "Remove these products before applying the program %(program)s: %(products)s",
                    {
                        program: program.name,
                        products: notCovered.map((line) => line.product_id.display_name).join(", "),
                    }
                ),
            });
            return false;
        }
        if (!program.partner_id) {
            this.dialog.add(AlertDialog, {
                title: _t("Corporate customer missing"),
                body: _t("Reload the Point of Sale to load the customer of program %(program)s.", {
                    program: program.name,
                }),
            });
            return false;
        }
        let remaining;
        try {
            remaining = await this.fetchCorporateBalance(member);
        } catch {
            this.dialog.add(AlertDialog, {
                title: _t("Connection needed"),
                body: _t("The employee's allowance can only be checked online."),
            });
            return false;
        }
        if (order.corporate_member_id && order.corporate_member_id.id !== member.id) {
            this.removeCorporateProgram(order);
        }
        order.setPartner(program.partner_id);
        order.corporate_member_id = member;
        if (program.pricelist_id) {
            order.setPricelist(program.pricelist_id);
        }
        order.uiState.corporateRemaining = remaining;
        return remaining;
    },
    removeCorporateProgram(order) {
        for (const line of order.getCorporatePaymentLines()) {
            order.removePaymentline(line);
        }
        order.corporate_member_id = false;
        delete order.uiState.corporateRemaining;
    },
});
