/** @odoo-module **/

import { patch } from "@web/core/utils/patch";
import { OrderSummary } from "@point_of_sale/app/screens/product_screen/order_summary/order_summary";

patch(OrderSummary.prototype, {
    get currentOrder() {
        const order = super.currentOrder;
        // Access _technician_change_counter to ensure reactivity when technician_id changes
        if (order && order._technician_change_counter !== undefined) {
            // Accessing this property will trigger re-render when it changes
            const counter = order._technician_change_counter;
            // This ensures OWL tracks this property and re-renders when it changes
        }
        return order;
    },
    
    // Helper method to get line display data - ensures getDisplayData() is called on every access
    getLineDisplayData(line) {
        if (!line) return null;
        // Always call getDisplayData() to get fresh data
        return line.getDisplayData ? line.getDisplayData() : line;
    },
});
