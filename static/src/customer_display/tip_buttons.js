/** @odoo-module **/

import { Component, useState } from "@odoo/owl";
import { session } from "@web/session";

export class TipButtons extends Component {
    static template = "pos_commission_nail.CustomerDisplayTipButtons";
    static props = {
        orderTotal: { type: Number, optional: true },
    };
    static defaultProps = {
        orderTotal: 0,
    };

    setup() {
        this.state = useState({
            tipType: null, // 'percent' or 'custom' or null
            tipPercent: 15, // 15% or 20%
            customAmount: 0,
            showCustomInput: false,
            selectedTip: null, // Tip đã được chọn và gửi
        });
        
        // Channel để gửi tip selection về POS
        this.tipChannel = new BroadcastChannel("CUSTOMER_DISPLAY_TIP");
        
        // Use arrow functions to preserve 'this' context
        this.selectPercent = (percent) => {
            if (!this.state) {
                return;
            }
            this.state.tipType = 'percent';
            this.state.tipPercent = percent;
            this.state.showCustomInput = false;
            this.sendTipSelection();
        };
        
        this.selectCustom = () => {
            if (!this.state) {
                return;
            }
            this.state.tipType = 'custom';
            this.state.showCustomInput = true;
        };
        
        this.onCustomAmountChange = (ev) => {
            const value = parseFloat(ev.target.value) || 0;
            if (this.state) {
                this.state.customAmount = value;
            }
        };
        
        this.onCustomAmountConfirm = () => {
            if (this.calculatedTip > 0) {
                this.sendTipSelection();
            }
        };
    }

    get tipOptions() {
        return [15, 20];
    }

    get calculatedTip() {
        const orderTotal = typeof this.props.orderTotal === 'number' ? this.props.orderTotal : parseFloat(this.props.orderTotal) || 0;
        
        if (this.state.tipType === 'percent') {
            return (orderTotal * this.state.tipPercent) / 100;
        } else {
            const customAmount = typeof this.state.customAmount === 'number' ? this.state.customAmount : parseFloat(this.state.customAmount) || 0;
            return customAmount;
        }
    }

    get isTipDisabled() {
        return this.calculatedTip <= 0;
    }

    getPercentButtonClass(percent) {
        if (this.state.tipPercent === percent && this.state.tipType === 'percent') {
            return 'btn-success';
        }
        return 'btn-outline-success';
    }

    get getCustomButtonClass() {
        if (this.state.tipType === 'custom') {
            return 'btn-primary';
        }
        return 'btn-outline-primary';
    }

    sendTipSelection() {
        const tipAmount = this.calculatedTip;
        if (tipAmount <= 0) {
            return;
        }
        
        // Đánh dấu tip đã được chọn
        if (this.state) {
            this.state.selectedTip = tipAmount;
        }
        
        // Gửi tip selection về POS store
        this.tipChannel.postMessage({
            action: 'SELECT_TIP',
            payload: {
                tipType: this.state.tipType,
                tipPercent: this.state.tipType === 'percent' ? this.state.tipPercent : null,
                tipAmount: tipAmount,
            }
        });
    }

    formatCurrency(amount) {
        const numAmount = typeof amount === 'number' ? amount : parseFloat(amount) || 0;
        // Simple format - có thể cải thiện sau
        return numAmount.toFixed(2);
    }
}
