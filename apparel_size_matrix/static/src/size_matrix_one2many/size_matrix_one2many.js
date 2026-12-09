import { proxy } from "@odoo/owl";
import { browser } from "@web/core/browser/browser";
import { SizeMatrix } from "../size_matrix/size_matrix";

const DISPLAY_MODE_STORAGE_KEY = "apparel_size_matrix.line_display_mode";

/**
 * Turn the one2many widget of the lines of a document into one that shows them
 * either as a size matrix or as the standard list of variants. The choice is kept
 * in the browser for the next documents.
 *
 * @param {typeof import("@web/views/fields/x2many/x2many_field").X2ManyField} One2ManyClass
 */
export function sizeMatrixOne2ManyMixin(One2ManyClass) {
    return class extends One2ManyClass {
        static template = "apparel_size_matrix.SizeMatrixOne2Many";
        static components = { ...One2ManyClass.components, SizeMatrix };

        setup() {
            super.setup();
            this.displayState = proxy({
                showMatrix: browser.localStorage.getItem(DISPLAY_MODE_STORAGE_KEY) !== "variants",
            });
        }

        /** Products offered by "Add a style". */
        get sizeMatrixStyleDomain() {
            return [];
        }

        showMatrix(showMatrix) {
            this.displayState.showMatrix = showMatrix;
            browser.localStorage.setItem(
                DISPLAY_MODE_STORAGE_KEY,
                showMatrix ? "matrix" : "variants"
            );
        }
    };
}
