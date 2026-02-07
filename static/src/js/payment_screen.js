/** @odoo-module **/

import { patch } from "@web/core/utils/patch";
import { PaymentScreen } from "@point_of_sale/app/screens/payment_screen/payment_screen";

patch(PaymentScreen.prototype, {
    async addTip() {
        // Override để sử dụng TipSelectionPopup custom thay vì NumberPopup mặc định
        await this.pos.selectTip();
    },
});
