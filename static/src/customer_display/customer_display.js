/** @odoo-module **/

import { patch } from "@web/core/utils/patch";
import { CustomerDisplay } from "@point_of_sale/customer_display/customer_display";
import { TipButtons } from "./tip_buttons";

// Add TipButtons to static components
CustomerDisplay.components = {
    ...CustomerDisplay.components,
    TipButtons,
};

patch(CustomerDisplay.prototype, {
    setup() {
        super.setup(...arguments);
    },
    
    get orderTotal() {
        if (!this.order || !this.order.lines) {
            return 0;
        }
        // Tính tổng giá sản phẩm (price_subtotal) của các lines có thợ
        // Lines từ customer display data có format khác với POS orderlines
        return this.order.lines.reduce((sum, line) => {
            // Chỉ tính các lines có technician_id (bỏ qua reward lines)
            if (line.technician_id) {
                // Line từ customer display có thể có price_subtotal hoặc cần tính từ unitPrice * qty
                let price = 0;
                if (line.price_subtotal !== undefined && line.price_subtotal !== null) {
                    price = line.price_subtotal;
                } else if (line.unitPrice && line.qty) {
                    // Tính từ unitPrice và qty nếu không có price_subtotal
                    // unitPrice có thể là string như "$45.00"
                    const unitPriceStr = String(line.unitPrice).replace(/[^\d.-]/g, '');
                    const unitPrice = parseFloat(unitPriceStr) || 0;
                    const qty = parseFloat(String(line.qty).replace(/[^\d.-]/g, '')) || 0;
                    price = unitPrice * qty;
                }
                return sum + (typeof price === 'number' ? price : parseFloat(price) || 0);
            }
            return sum;
        }, 0);
    },
    
    get hasTechnicianLines() {
        if (!this.order || !this.order.lines) {
            return false;
        }
        return this.order.lines.some(line => line.technician_id);
    },
});
