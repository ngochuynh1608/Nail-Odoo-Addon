/** @odoo-module **/

import { Component, useState } from "@odoo/owl";
import { usePos } from "@point_of_sale/app/store/pos_hook";
import { Dialog } from "@web/core/dialog/dialog";

export class TechnicianSelectionPopup extends Component {
    static template = "pos_commission_nail.TechnicianSelectionPopup";
    static components = { Dialog };
    static props = {
        title: { type: String, optional: true },
        technicians: { type: Array, optional: true },
        currentTechnician: { type: [Object, { value: null }], optional: true },
        getPayload: { type: Function, optional: true },
        close: Function,
    };
    static defaultProps = {
        title: "Chọn Thợ",
        technicians: [],
        currentTechnician: null,
    };

    setup() {
        this.pos = usePos();
        this.state = useState({
            selectedTechnician: this.props.currentTechnician || null,
            searchText: '',
        });
        
        // Use arrow function to preserve 'this' context
        this.selectTechnician = (technician) => {
            if (!this.state) {
                console.error('[TechnicianSelectionPopup] state is undefined');
                return;
            }
            this.state.selectedTechnician = technician;
        };
    }

    get technicians() {
        return this.props.technicians || this.pos?.technicians || [];
    }

    get filteredTechnicians() {
        if (!this.state || !this.state.searchText) {
            return this.technicians;
        }
        const search = this.state.searchText.toLowerCase();
        return this.technicians.filter(tech => 
            tech && tech.name && tech.name.toLowerCase().includes(search)
        );
    }

    isSelected(technician) {
        if (!technician || !this.state.selectedTechnician) {
            return false;
        }
        return technician.id === this.state.selectedTechnician.id;
    }

    confirm() {
        if (!this.state || !this.state.selectedTechnician) {
            // Không có thợ nào được chọn
            return;
        }
        
        // Gọi getPayload trước, sau đó close
        if (this.props.getPayload) {
            this.props.getPayload({ confirmed: true, payload: this.state.selectedTechnician });
        }
        if (this.props.close) {
            this.props.close();
        }
    }

    cancel() {
        // Gọi getPayload với confirmed: false, sau đó close
        if (this.props.getPayload) {
            this.props.getPayload({ confirmed: false, payload: null });
        }
        if (this.props.close) {
            this.props.close();
        }
    }
}
