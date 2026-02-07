/** @odoo-module **/

import { Component, useState } from "@odoo/owl";
import { usePos } from "@point_of_sale/app/store/pos_hook";
import { Dialog } from "@web/core/dialog/dialog";

export class TipSelectionPopup extends Component {
    static template = "pos_commission_nail.TipSelectionPopup";
    static components = { Dialog };
    static props = {
        title: { type: String, optional: true },
        orderTotal: { type: Number, optional: true },
        getPayload: { type: Function, optional: true },
        close: Function,
    };
    static defaultProps = {
        title: "Chọn Tip",
        orderTotal: 0,
    };

    setup() {
        this.pos = usePos();
        this.state = useState({
            tipType: 'percent', // 'percent' or 'custom'
            tipPercent: 15, // 15% or 20%
            customAmount: 0,
        });
        
        // Use arrow functions to preserve 'this' context
        this.selectPercent = (percent) => {
            if (!this.state) {
                console.error('[TipSelectionPopup] state is undefined');
                return;
            }
            this.state.tipType = 'percent';
            this.state.tipPercent = percent;
        };
        
        this.selectCustom = () => {
            if (!this.state) {
                console.error('[TipSelectionPopup] state is undefined');
                return;
            }
            this.state.tipType = 'custom';
        };
        
        this.onCustomAmountChange = (ev) => {
            const value = parseFloat(ev.target.value) || 0;
            if (this.state) {
                this.state.customAmount = value;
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

    getPercentButtonClass(tipType) {
        return tipType === 'percent' ? 'btn-primary' : 'btn-outline-primary';
    }

    getCustomButtonClass(tipType) {
        return tipType === 'custom' ? 'btn-primary' : 'btn-outline-primary';
    }

    getPercentOptionClass(tipPercent, percent) {
        return tipPercent === percent ? 'btn-success' : 'btn-outline-success';
    }

    formatCurrency(amount) {
        // Đảm bảo amount là số
        const numAmount = typeof amount === 'number' ? amount : parseFloat(amount) || 0;
        
        if (!this.pos || !this.pos.currency) {
            return numAmount.toFixed(2);
        }
        return this.env.utils.formatCurrency(numAmount, this.pos.currency.id);
    }


    confirm() {
        const tipAmount = this.calculatedTip;
        if (tipAmount <= 0) {
            return;
        }
        
        if (this.props.getPayload) {
            this.props.getPayload({ 
                confirmed: true, 
                payload: {
                    tipType: this.state.tipType,
                    tipPercent: this.state.tipType === 'percent' ? this.state.tipPercent : null,
                    tipAmount: tipAmount,
                }
            });
        }
        if (this.props.close) {
            this.props.close();
        }
    }

    cancel() {
        if (this.props.getPayload) {
            this.props.getPayload({ confirmed: false, payload: null });
        }
        if (this.props.close) {
            this.props.close();
        }
    }
}
