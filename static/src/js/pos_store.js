/** @odoo-module **/

import { patch } from "@web/core/utils/patch";
import { PosStore } from "@point_of_sale/app/store/pos_store";
import { PosOrderline } from "@point_of_sale/app/models/pos_order_line";
import { PosOrder } from "@point_of_sale/app/models/pos_order";
import { Orderline } from "@point_of_sale/app/generic_components/orderline/orderline";
import { usePos } from "@point_of_sale/app/store/pos_hook";
import { makeAwaitable } from "@point_of_sale/app/store/make_awaitable_dialog";
import { AlertDialog } from "@web/core/confirmation_dialog/confirmation_dialog";
import { TechnicianSelectionPopup } from "./technician_popup";
import { TipSelectionPopup } from "./tip_popup";
import { Base } from "@point_of_sale/app/models/related_models";
import { formatCurrency } from "@point_of_sale/app/models/utils/currency";
import { floatIsZero } from "@web/core/utils/numbers";
import { registry } from "@web/core/registry";
import { PaymentScreen } from "@point_of_sale/app/screens/payment_screen/payment_screen";
import { Navbar } from "@point_of_sale/app/navbar/navbar";
import { ConnectionLostError, RPCError } from "@web/core/network/rpc";
import { handleRPCError } from "@point_of_sale/app/errors/error_handlers";
import { serializeDateTime } from "@web/core/l10n/dates";

// Patch Base.setup to preserve custom field for pos.session
patch(Base.prototype, {
    setup(_vals) {
        super.setup(...arguments);
        const isPosSession = this.model?.modelName === 'pos.session' || 
                            this.model?.pythonModel === 'pos.session';
        
        if (isPosSession && _vals?.custom) {
            this.custom = _vals.custom;
        }
    },
});

// Patch PosOrderline
patch(PosOrderline.prototype, {
    setup(vals) {
        super.setup(...arguments);
        // Skip reward lines - they don't need technician assignment
        if (this.is_reward_line) {
            return;
        }
        this.technician_id = vals?.technician_id || null;
        this.technician_name = vals?.technician_name || '';
        this.tip_amount = vals?.tip_amount || 0;
        this.commission_rate = vals?.commission_rate || 0;
        this.commission_amount = vals?.commission_amount || 0;
    },

    export_as_JSON() {
        const json = super.export_as_JSON();
        // Skip reward lines - they don't need technician assignment
        if (this.is_reward_line) {
            return json;
        }
        json.technician_id = this.technician_id;
        json.technician_name = this.technician_name;
        json.tip_amount = this.tip_amount;
        json.commission_rate = this.commission_rate;
        json.commission_amount = this.commission_amount;
        return json;
    },

    serialize(options = {}) {
        const result = super.serialize(options);
        // Skip reward lines - they don't need technician assignment
        if (this.is_reward_line) {
            return result;
        }
        // Luôn gửi technician_id và tip_amount khi sync lên server (để backend ghi commission)
        if (options.orm) {
            const techId = this.technician_id;
            result.technician_id = (techId != null && techId !== undefined && techId !== false)
                ? (typeof techId === 'number' ? techId : (techId && techId.id ? techId.id : false))
                : false;
            result.tip_amount = (this.tip_amount != null && this.tip_amount !== undefined)
                ? (Number(this.tip_amount) || 0)
                : 0;
        } else {
            if (this.technician_id !== null && this.technician_id !== undefined) {
                result.technician_id = this.technician_id;
            }
            if (this.tip_amount !== null && this.tip_amount !== undefined && this.tip_amount > 0) {
                result.tip_amount = Number(this.tip_amount) || 0;
            }
        }
        return result;
    },

    init_from_JSON(json) {
        super.init_from_JSON(...arguments);
        // Skip reward lines - they don't need technician assignment
        if (this.is_reward_line) {
            return;
        }
        this.technician_id = json.technician_id || null;
        this.technician_name = json.technician_name || '';
        this.tip_amount = json.tip_amount || 0;
        this.commission_rate = json.commission_rate || 0;
        this.commission_amount = json.commission_amount || 0;
    },

    set_technician(technician) {
        // Skip reward lines - they don't need technician assignment
        if (this.is_reward_line) {
            return;
        }
        if (!technician) {
            this.technician_id = null;
            this.technician_name = '';
        } else {
            this.technician_id = technician.id;
            this.technician_name = technician.name || '';
        }
        // Trigger UI update by marking line as changed
        if (this.uiState) {
            this.uiState.hasChange = true;
        }
        // Mark line as dirty to trigger re-render
        if (typeof this.setDirty === 'function') {
            this.setDirty();
        }
        // Trigger order change event to force re-render of OrderSummary
        if (this.order_id) {
            if (typeof this.order_id.trigger === 'function') {
                this.order_id.trigger('change');
            }
            // Force order to be marked as changed by incrementing a counter
            // This ensures OWL reactivity system picks up the change
            if (!this.order_id._technician_change_counter) {
                this.order_id._technician_change_counter = 0;
            }
            this.order_id._technician_change_counter++;
        }
        // Commission sẽ được tính ở backend
    },

    getDisplayData() {
        const data = super.getDisplayData();
        // Skip reward lines - they don't need technician assignment
        if (this.is_reward_line) {
            return data;
        }
        // Thêm technician_id và technician_name vào display data
        // Use undefined instead of null for OWL props validation (optional: true allows undefined but not null)
        data.technician_id = this.technician_id != null ? this.technician_id : undefined;
        data.technician_name = this.technician_name || '';
        // Thêm tip_amount vào display data
        data.tip_amount = this.tip_amount || 0;
        // Thêm price_subtotal vào display data cho customer display
        data.price_subtotal = this.price_subtotal || 0;
        return data;
    },
});

// Patch PosOrder
patch(PosOrder.prototype, {
    setup() {
        super.setup(...arguments);
        this.default_technician_id = null; // Thợ mặc định cho order
    },

    export_as_JSON() {
        const json = super.export_as_JSON();
        json.default_technician_id = this.default_technician_id;
        return json;
    },

    init_from_JSON(json) {
        super.init_from_JSON(...arguments);
        this.default_technician_id = json.default_technician_id || null;
    },

    set_default_technician(technician) {
        this.default_technician_id = technician ? technician.id : null;
        
        // Tự động gán cho các line chưa có technician (skip reward lines)
        if (technician) {
            this.get_orderlines().forEach(line => {
                // Skip reward lines
                if (line.is_reward_line) {
                    return;
                }
                if (!line.technician_id) {
                    const product = line.get_product ? line.get_product() : (line.product_id || null);
                    if (product && this._is_service_product(product)) {
                        line.set_technician(technician);
                    }
                }
            });
        }
    },

    _is_service_product(product) {
        return product && product.type === 'service';
    },
});

// Patch PosStore
patch(PosStore.prototype, {
    async setup() {
        await super.setup(...arguments);
        this.selectedTechnician = null; // Thợ đang được chọn trong popup
        
        // Listen for tip selection from customer display
        this.customerDisplayTipChannel = new BroadcastChannel("CUSTOMER_DISPLAY_TIP");
        this.customerDisplayTipChannel.onmessage = (event) => {
            if (event.data && event.data.action === 'SELECT_TIP') {
                this.handleCustomerDisplayTip(event.data.payload);
            }
        };
    },

    async processServerData() {
        await super.processServerData(...arguments);
        
        // Copy custom data from session to data.custom for easier access
        try {
            const sessionModel = this.data?.models?.['pos.session'];
            if (sessionModel && sessionModel.getFirst) {
                const session = sessionModel.getFirst();
                if (session?.custom) {
                    if (!this.data.custom) {
                        this.data.custom = {};
                    }
                    // Merge session custom data into data.custom
                    Object.assign(this.data.custom, session.custom);
                    console.log('[PosStore.processServerData] Copied custom data from session:', this.data.custom);
                }
            }
        } catch (e) {
            console.error('[PosStore.processServerData] Error copying custom data:', e);
        }
    },

    get technicians() {
        try {
            // Method 1: From data.custom (cached)
            if (this.data?.custom?.technicians) {
                console.log('[PosStore.technicians] Found in data.custom:', this.data.custom.technicians);
                return this.data.custom.technicians;
            }
            
            // Method 2: From session model
            try {
                const sessionModel = this.data?.models?.['pos.session'];
                if (sessionModel && sessionModel.getFirst) {
                    const session = sessionModel.getFirst();
                    console.log('[PosStore.technicians] Session:', session);
                    console.log('[PosStore.technicians] Session.custom:', session?.custom);
                    if (session?.custom?.technicians) {
                        // Cache in data.custom
                        if (!this.data.custom) {
                            this.data.custom = {};
                        }
                        this.data.custom.technicians = session.custom.technicians;
                        console.log('[PosStore.technicians] Found in session.custom:', session.custom.technicians);
                        return session.custom.technicians;
                    }
                }
            } catch (e) {
                console.error('[PosStore.technicians] Error accessing session:', e);
            }
            
            console.warn('[PosStore.technicians] No technicians found, returning empty array');
            return [];
        } catch (error) {
            console.error('[PosStore.technicians] Fatal error:', error);
            return [];
        }
    },

    get requireTechnician() {
        try {
            // Method 1: From data.custom (cached)
            if (this.data?.custom?.require_technician !== undefined) {
                return Boolean(this.data.custom.require_technician);
            }
            
            // Method 2: From session model
            try {
                const sessionModel = this.data?.models?.['pos.session'];
                if (sessionModel && sessionModel.getFirst) {
                    const session = sessionModel.getFirst();
                    if (session?.custom?.require_technician !== undefined) {
                        // Cache in data.custom
                        if (!this.data.custom) {
                            this.data.custom = {};
                        }
                        this.data.custom.require_technician = session.custom.require_technician;
                        return Boolean(session.custom.require_technician);
                    }
                }
            } catch (e) {
                console.error('[PosStore.requireTechnician] Error accessing session:', e);
            }
            
            return false;
        } catch (error) {
            console.error('[PosStore.requireTechnician] Fatal error:', error);
            return false;
        }
    },

    async selectTechnicianForLine(line) {
        if (!line) {
            console.error('[PosStore.selectTechnicianForLine] line is undefined');
            return;
        }
        
        const result = await makeAwaitable(
            this.dialog,
            TechnicianSelectionPopup,
            {
                title: 'Chọn thợ',
                technicians: this.technicians,
                currentTechnician: line.technician_id ? 
                    this.technicians.find(t => t.id === line.technician_id) : null,
            }
        );

        console.log('[PosStore.selectTechnicianForLine] Result:', result);
        
        // makeAwaitable returns the response from getPayload
        // Response format: { confirmed: true/false, payload: technician }
        // Or undefined if dialog was closed without calling getPayload
        if (!result) {
            console.log('[PosStore.selectTechnicianForLine] No result (dialog closed without selection)');
            return;
        }

        // Check if confirmed and has payload
        let technician = null;
        if (result.confirmed && result.payload) {
            technician = result.payload;
        } else if (result.payload) {
            // If no confirmed field, payload might be technician directly
            technician = result.payload;
        } else if (result.confirmed === false) {
            // User cancelled
            console.log('[PosStore.selectTechnicianForLine] User cancelled');
            return;
        }

        if (!technician) {
            console.log('[PosStore.selectTechnicianForLine] No technician selected');
            return;
        }

        console.log('[PosStore.selectTechnicianForLine] Setting technician:', technician);
        
        // Set technician - try method first, fallback to direct assignment
        if (technician) {
            // Try to use set_technician method if available
            if (typeof line.set_technician === 'function') {
                line.set_technician(technician);
                console.log('[PosStore.selectTechnicianForLine] Used set_technician method');
            } else {
                // Fallback: set directly if method doesn't exist
                console.warn('[PosStore.selectTechnicianForLine] set_technician not found, setting directly');
                line.technician_id = technician.id;
                line.technician_name = technician.name || '';
                // Trigger UI update by marking line as changed
                if (line.uiState) {
                    line.uiState.hasChange = true;
                }
                // Mark line as dirty to trigger re-render
                if (typeof line.setDirty === 'function') {
                    line.setDirty();
                }
            }
        } else {
            // Clear technician
            line.technician_id = null;
            line.technician_name = '';
            if (line.uiState) {
                line.uiState.hasChange = true;
            }
            // Mark line as dirty to trigger re-render
            if (typeof line.setDirty === 'function') {
                line.setDirty();
            }
        }
        
        console.log('[PosStore.selectTechnicianForLine] After setting - technician_id:', line.technician_id, 'technician_name:', line.technician_name);
        
        // Force UI update - trigger order change event multiple times to ensure re-render
        try {
            const order = this.get_order();
            if (order) {
                // Mark order as dirty to trigger re-render
                if (typeof order.setDirty === 'function') {
                    order.setDirty();
                }
                // Trigger change event
                if (order.trigger) {
                    order.trigger('change');
                    // Trigger multiple times to ensure re-render
                    setTimeout(() => {
                        if (order.trigger) {
                            order.trigger('change');
                        }
                    }, 0);
                }
                // Also try to trigger on the line's order_id if available
                if (line.order_id && line.order_id.trigger) {
                    line.order_id.trigger('change');
                }
                // Force re-render by accessing getSortedOrderlines (this will trigger reactivity)
                if (order.getSortedOrderlines) {
                    order.getSortedOrderlines();
                }
                // Also try to trigger pos store update
                if (this.trigger && typeof this.trigger === 'function') {
                    this.trigger('update-order');
                }
            }
        } catch (e) {
            console.error('[PosStore.selectTechnicianForLine] Error triggering update:', e);
        }
    },

    async selectDefaultTechnician() {
        const order = this.get_order();
        if (!order) {
            return;
        }

        const result = await makeAwaitable(
            this.dialog,
            TechnicianSelectionPopup,
            {
                title: 'Chọn thợ mặc định',
                technicians: this.technicians,
                currentTechnician: order.default_technician_id ?
                    this.technicians.find(t => t.id === order.default_technician_id) : null,
            }
        );

        if (result && result.confirmed) {
            order.set_default_technician(result.payload);
        } else if (result && result.payload) {
            // Nếu không có confirmed field, payload có thể là technician trực tiếp
            order.set_default_technician(result.payload);
        }
    },

    async addProductToCurrentOrder(product, options = {}) {
        const result = await super.addProductToCurrentOrder(...arguments);
        
        const order = this.get_order();
        if (!order) {
            return result;
        }

        // Tìm line vừa thêm (line cuối cùng)
        const lines = order.get_orderlines();
        const newLine = lines[lines.length - 1];

        if (!newLine) {
            return result;
        }

        // Lấy product từ line
        const lineProduct = newLine.get_product ? newLine.get_product() : (newLine.product_id || null);
        if (!lineProduct || !this._is_service_product(lineProduct)) {
            return result;
        }

        // Nếu order đã có default technician → tự gán
        if (order.default_technician_id) {
            const technician = this.technicians.find(t => t.id === order.default_technician_id);
            if (technician) {
                newLine.set_technician(technician);
                return result;
            }
        }

        // Nếu require_technician = true → bắt chọn thợ
        if (this.requireTechnician) {
            await this.selectTechnicianForLine(newLine);
        }

        return result;
    },

    _is_service_product(product) {
        return product && product.type === 'service';
    },

    async validateOrder(isForceValidate) {
        if (!this.requireTechnician) {
            return await super.validateOrder(...arguments);
        }

        const order = this.get_order();
        if (!order) {
            return await super.validateOrder(...arguments);
        }

        // Kiểm tra lines thiếu technician (skip reward lines)
        const linesWithoutTech = order.get_orderlines().filter(line => {
            // Skip reward lines
            if (line.is_reward_line) {
                return false;
            }
            if (line.technician_id) {
                return false;
            }
            const product = line.get_product ? line.get_product() : (line.product_id || null);
            return product && this._is_service_product(product);
        });

        if (linesWithoutTech.length > 0) {
            const productNames = linesWithoutTech.map(line => {
                const product = line.get_product ? line.get_product() : (line.product_id || null);
                return product ? (product.display_name || product.name || 'Unknown') : 'Unknown';
            }).join(', ');
            this.dialog.add(AlertDialog, {
                title: 'Thiếu thợ',
                body: `Vui lòng chọn thợ cho các dịch vụ sau:\n${productNames}`,
            });
            return false;
        }

        return await super.validateOrder(...arguments);
    },

    async handleCustomerDisplayTip(payload) {
        // Xử lý tip selection từ customer display
        const { tipType, tipPercent, tipAmount } = payload;
        
        const order = this.get_order();
        if (!order) {
            return;
        }

        // Tính tổng giá sản phẩm của các lines có thợ (không bao gồm reward lines)
        const linesWithTechnician = order.get_orderlines().filter(line => {
            return !line.is_reward_line && line.technician_id;
        });

        if (linesWithTechnician.length === 0) {
            return;
        }

        console.log('[PosStore.handleCustomerDisplayTip] Received tip from customer display:', payload);

        // Phân bổ TIP (sử dụng logic tương tự selectTip)
        if (linesWithTechnician.length === 1) {
            // Chỉ có 1 thợ: gán toàn bộ TIP cho thợ đó
            const line = linesWithTechnician[0];
            line.tip_amount = tipAmount;
            if (typeof line.setDirty === 'function') {
                line.setDirty();
            }
        } else {
            // Nhiều thợ: phân bổ theo tỉ lệ giá sản phẩm
            if (tipType === 'percent' && tipPercent) {
                // Nếu TIP được tính theo %: tính TIP của mỗi thợ theo % được chọn với giá sản phẩm mà thợ đó được gán
                linesWithTechnician.forEach(line => {
                    const linePrice = line.price_subtotal || 0;
                    const lineTip = (linePrice * tipPercent) / 100;
                    const roundedTip = Math.round(lineTip * 100) / 100;
                    line.tip_amount = roundedTip;
                    if (typeof line.setDirty === 'function') {
                        line.setDirty();
                    }
                });
            } else {
                // Custom amount: phân bổ theo tỉ lệ giá sản phẩm
                const totalPrice = linesWithTechnician.reduce((sum, line) => {
                    return sum + (line.price_subtotal || 0);
                }, 0);

                if (totalPrice > 0) {
                    let remainingTip = tipAmount;
                    linesWithTechnician.forEach((line, index) => {
                    const linePrice = line.price_subtotal || 0;
                    let lineTip = 0;
                    
                    if (index === linesWithTechnician.length - 1) {
                        // Line cuối cùng: nhận phần còn lại để tránh làm tròn sai
                        lineTip = remainingTip;
                    } else {
                        // Tính theo tỉ lệ
                        lineTip = (tipAmount * linePrice) / totalPrice;
                        // Làm tròn đến 2 chữ số thập phân
                        lineTip = Math.round(lineTip * 100) / 100;
                        remainingTip -= lineTip;
                    }
                    
                    line.tip_amount = lineTip;
                    if (typeof line.setDirty === 'function') {
                        line.setDirty();
                    }
                });
                }
            }
        }

        // Trigger order update
        if (order.trigger) {
            order.trigger('change');
        }
        if (typeof order.setDirty === 'function') {
            order.setDirty();
        }
        
        // Force re-render của orderlines
        linesWithTechnician.forEach(line => {
            if (line.trigger) {
                line.trigger('change');
            }
        });
        
        console.log('[PosStore.handleCustomerDisplayTip] Tip distributed. Lines:', linesWithTechnician.map(l => ({ uuid: l.uuid, tip: l.tip_amount })));
    },

    async selectTip() {
        const order = this.get_order();
        if (!order) {
            return;
        }

        // Tính tổng giá sản phẩm của các lines có thợ (không bao gồm reward lines)
        const linesWithTechnician = order.get_orderlines().filter(line => {
            return !line.is_reward_line && line.technician_id;
        });

        if (linesWithTechnician.length === 0) {
            this.dialog.add(AlertDialog, {
                title: 'Không có thợ',
                body: 'Vui lòng chọn thợ cho ít nhất một dịch vụ trước khi thêm tip.',
            });
            return;
        }

        // Tính tổng giá sản phẩm (price_subtotal, không bao gồm tax)
        const totalAmount = linesWithTechnician.reduce((sum, line) => {
            const linePrice = line.price_subtotal || 0;
            return sum + (typeof linePrice === 'number' ? linePrice : parseFloat(linePrice) || 0);
        }, 0);

        const result = await makeAwaitable(
            this.dialog,
            TipSelectionPopup,
            {
                title: 'Chọn Tip',
                orderTotal: Number(totalAmount) || 0,
            }
        );

        if (!result || !result.confirmed || !result.payload) {
            return;
        }

        const tipAmount = result.payload.tipAmount;
        const tipType = result.payload.tipType;
        const tipPercent = result.payload.tipPercent;
        
        if (tipAmount <= 0) {
            return;
        }

        // Phân bổ TIP
        console.log('[PosStore.selectTip] Distributing tip:', { tipAmount, tipType, tipPercent, linesCount: linesWithTechnician.length });
        
        if (linesWithTechnician.length === 1) {
            // Chỉ có 1 thợ: gán toàn bộ TIP cho thợ đó
            const line = linesWithTechnician[0];
            line.tip_amount = tipAmount;
            console.log('[PosStore.selectTip] Single technician - assigned tip:', tipAmount, 'to line:', line.uuid);
            if (typeof line.setDirty === 'function') {
                line.setDirty();
            }
        } else {
            // Nhiều thợ: phân bổ theo tỉ lệ giá sản phẩm
            if (tipType === 'percent' && tipPercent) {
                // Nếu TIP được tính theo %: tính TIP của mỗi thợ theo % được chọn với giá sản phẩm mà thợ đó được gán
                linesWithTechnician.forEach(line => {
                    const linePrice = line.price_subtotal || 0;
                    const lineTip = (linePrice * tipPercent) / 100;
                    const roundedTip = Math.round(lineTip * 100) / 100;
                    line.tip_amount = roundedTip;
                    console.log('[PosStore.selectTip] Percent tip - line:', line.uuid, 'price:', linePrice, 'tip:', roundedTip, 'percent:', tipPercent);
                    if (typeof line.setDirty === 'function') {
                        line.setDirty();
                    }
                });
            } else {
                // Custom amount: phân bổ theo tỉ lệ giá sản phẩm
                const totalPrice = linesWithTechnician.reduce((sum, line) => {
                    return sum + (line.price_subtotal || 0);
                }, 0);

                if (totalPrice > 0) {
                    let remainingTip = tipAmount;
                    linesWithTechnician.forEach((line, index) => {
                    const linePrice = line.price_subtotal || 0;
                    let lineTip = 0;
                    
                    if (index === linesWithTechnician.length - 1) {
                        // Line cuối cùng: nhận phần còn lại để tránh làm tròn sai
                        lineTip = remainingTip;
                    } else {
                        // Tính theo tỉ lệ
                        lineTip = (tipAmount * linePrice) / totalPrice;
                        // Làm tròn đến 2 chữ số thập phân
                        lineTip = Math.round(lineTip * 100) / 100;
                        remainingTip -= lineTip;
                    }
                    
                    line.tip_amount = lineTip;
                    console.log('[PosStore.selectTip] Custom tip - line:', line.uuid, 'price:', linePrice, 'tip:', lineTip);
                    if (typeof line.setDirty === 'function') {
                        line.setDirty();
                    }
                });
                }
            }
        }

        // Trigger order update để UI refresh
        if (order.trigger) {
            order.trigger('change');
        }
        if (typeof order.setDirty === 'function') {
            order.setDirty();
        }
        
        // Force re-render của orderlines
        linesWithTechnician.forEach(line => {
            if (line.trigger) {
                line.trigger('change');
            }
        });
        
        console.log('[PosStore.selectTip] Tip distribution completed. Lines:', linesWithTechnician.map(l => ({ uuid: l.uuid, tip: l.tip_amount })));
    },
});

// Patch PosOrder để thêm tip vào tổng tiền
patch(PosOrder.prototype, {
    get_total_tip() {
        // Tính tổng tip từ tất cả lines
        return this.get_orderlines().reduce((sum, line) => {
            if (line.is_reward_line) {
                return sum;
            }
            const tip = line.tip_amount || 0;
            return sum + (typeof tip === 'number' ? tip : parseFloat(tip) || 0);
        }, 0);
    },

    get taxTotals() {
        const taxTotals = super.taxTotals;
        const tipTotal = this.get_total_tip();
        
        // Thêm tip vào order_total trong taxTotals
        if (tipTotal > 0) {
            // Lưu các giá trị ban đầu
            const originalRemaining = taxTotals.order_remaining || 0;
            const originalTotal = taxTotals.order_total || 0;
            
            // Thêm tip vào order_total và total_amount_currency
            taxTotals.order_total = originalTotal + tipTotal;
            taxTotals.total_amount_currency = taxTotals.total_amount_currency + tipTotal;
            
            // Tính lại order_remaining từ đầu: order_total - payments
            // Điều này đảm bảo remaining được tính đúng dựa trên payments hiện tại
            const documentSign = taxTotals.order_sign || 1;
            let remaining = taxTotals.order_total;
            const validPayments = this.payment_ids.filter((p) => p.is_done() && !p.is_change);
            for (const payment of validPayments) {
                const paymentAmount = documentSign * payment.get_amount();
                remaining -= paymentAmount;
            }
            
            // Cập nhật order_remaining với giá trị mới (đã tính lại từ đầu)
            taxTotals.order_remaining = remaining;
            
            // Kiểm tra lại order_has_zero_remaining sau khi thêm tip
            const remaining_with_rounding = remaining + (taxTotals.order_rounding || 0);
            const currency = this.config.currency_id;
            if (currency) {
                taxTotals.order_has_zero_remaining = floatIsZero(remaining_with_rounding, currency.decimal_places);
            }
        }
        
        return taxTotals;
    },

    get_total_with_tax() {
        const baseTotal = super.get_total_with_tax(...arguments);
        const tipTotal = this.get_total_tip();
        return baseTotal + tipTotal;
    },

    export_for_printing(baseUrl, headerData) {
        const result = super.export_for_printing(...arguments);
        const tipTotal = this.get_total_tip();
        
        // Thêm tip vào receipt data
        result.total_tip = tipTotal;
        result.show_tip = tipTotal > 0;
        
        return result;
    },
});

// Patch Orderline Component để thêm pos hook và thêm technician fields vào props
// Ensure we have valid base props before patching
const baseProps = Orderline.props || {};
const baseLineProps = baseProps.line || { type: Object };
const baseShape = baseLineProps.shape || {};

patch(Orderline, {
    props: {
        ...baseProps,
        line: {
            ...baseLineProps,
            shape: {
                ...baseShape,
                // technician_id can be Number or undefined (not null, to work with OWL optional validation)
                technician_id: { type: Number, optional: true },
                technician_name: { type: String, optional: true },
                // tip_amount can be Number or undefined
                tip_amount: { type: Number, optional: true },
                // price_subtotal can be Number or undefined (for customer display)
                price_subtotal: { type: Number, optional: true },
            },
        },
        // Add originalLine prop to access the original line object
        originalLine: { type: Object, optional: true },
    },
});

patch(Orderline.prototype, {
    setup() {
        super.setup(...arguments);
        try {
            this.pos = usePos();
        } catch (e) {
            // In receipt context, usePos() may not be available
            this.pos = null;
        }
    },
    get isReceiptContext() {
        // Check if we're in receipt context
        return this.props.basic_receipt || !this.pos;
    },
    
    // Getter to access technician info from original line or display data
    get technicianInfo() {
        const originalLine = this.props.originalLine;
        const displayLine = this.props.line;
        
        // Prefer originalLine if available (it's reactive)
        if (originalLine) {
            return {
                id: originalLine.technician_id,
                name: originalLine.technician_name,
            };
        }
        
        // Fallback to display data
        if (displayLine) {
            return {
                id: displayLine.technician_id,
                name: displayLine.technician_name,
            };
        }
        
        return null;
    },
    
    // Helper method to format currency
    formatCurrency(amount) {
        if (!amount || amount === 0) {
            return '0';
        }
        const numAmount = typeof amount === 'number' ? amount : parseFloat(amount) || 0;
        if (!this.pos || !this.pos.currency) {
            return numAmount.toFixed(2);
        }
        return this.env.utils.formatCurrency(numAmount, this.pos.currency.id);
    },
});

// Patch PosStore.printReceipt to always set basic_receipt = true when printing receipt
// This ensures technician name is shown as text, not button in receipt
patch(PosStore.prototype, {
    async printReceipt({
        basic = false,
        order = this.get_order(),
        printBillActionTriggered = false,
    } = {}) {
        // Always set basic = true when printing receipt
        // This ensures technician name is shown as text, not button
        return super.printReceipt({
            basic: true,
            order: order,
            printBillActionTriggered: printBillActionTriggered,
        });
    },
});

// Patch ReceiptScreen to always set basic_receipt = true when rendering receipt
// This ensures technician name is shown as text, not button in receipt
// Use registry to get ReceiptScreen class to avoid import conflicts
// Note: We need to wait for registry to be populated, so we patch after module loads
setTimeout(() => {
    const ReceiptScreenClass = registry.category("pos_screens").get("ReceiptScreen");
    if (ReceiptScreenClass) {
        patch(ReceiptScreenClass.prototype, {
            generateTicketImage(isBasicReceipt = false) {
                // Always set basic_receipt = true when rendering receipt
                // This ensures technician name is shown as text, not button
                return super.generateTicketImage(true);
            },
        });
    }
}, 0);

// Helper: order should be hidden from topbar tabs (paid or explicitly hidden)
function shouldHideOrderFromTabs(order) {
    if (!order) return true;
    if (order.state === "paid") return true;
    if (order.uiState?.hideFromOrderTabs) return true;
    return false;
}

// Patch PosStore.get_open_orders: exclude paid/hidden orders so they never show in topbar tabs
patch(PosStore.prototype, {
    get_open_orders() {
        const orders = super.get_open_orders(...arguments);
        return orders.filter((o) => !shouldHideOrderFromTabs(o));
    },
});

// Patch Navbar.getOrderTabs: ensure paid/hidden orders never appear in topbar tabs
patch(Navbar.prototype, {
    getOrderTabs() {
        const tabs = super.getOrderTabs(...arguments);
        return tabs.filter((o) => !shouldHideOrderFromTabs(o));
    },
});

// Patch PaymentScreen: (1) do NOT revert state to 'draft' on RPC error – keep 'paid'
// so order stays hidden from topbar; (2) set hideFromOrderTabs on successful pay.
patch(PaymentScreen.prototype, {
    async _finalizeValidation() {
        if (this.currentOrder.is_paid_with_cash() || this.currentOrder.get_change()) {
            this.hardwareProxy.openCashbox();
        }
        this.currentOrder.date_order = serializeDateTime(luxon.DateTime.now());
        for (const line of this.paymentLines) {
            if (!line.amount === 0) {
                this.currentOrder.remove_paymentline(line);
            }
        }
        this.pos.addPendingOrder([this.currentOrder.id]);
        this.currentOrder.state = "paid";

        this.env.services.ui.block();
        let syncOrderResult;
        try {
            syncOrderResult = await this.pos.syncAllOrders({ throw: true });
            if (!syncOrderResult) return;
            if (this.shouldDownloadInvoice() && this.currentOrder.is_to_invoice()) {
                if (this.currentOrder.raw.account_move) {
                    await this.invoiceService.downloadPdf(this.currentOrder.raw.account_move);
                } else {
                    throw {
                        code: 401,
                        message: "Backend Invoice",
                        data: { order: this.currentOrder },
                    };
                }
            }
        } catch (error) {
            if (error instanceof ConnectionLostError) {
                this.afterOrderValidation();
                Promise.reject(error);
            } else if (error instanceof RPCError) {
                // Do NOT revert state to 'draft' – keep 'paid' so order stays hidden from topbar.
                this.currentOrder.uiState = this.currentOrder.uiState || {};
                this.currentOrder.uiState.hideFromOrderTabs = true;
                handleRPCError(error, this.dialog);
            } else {
                throw error;
            }
            return error;
        } finally {
            this.env.services.ui.unblock();
        }

        const postPushOrders = syncOrderResult.filter((o) => o.wait_for_push_order());
        if (postPushOrders.length > 0) {
            await this.postPushOrderResolve(postPushOrders.map((o) => o.id));
        }
        await this.afterOrderValidation(!!syncOrderResult && syncOrderResult.length > 0);
    },

    async afterOrderValidation(suggestToSync = true) {
        await super.afterOrderValidation(suggestToSync);
        if (this.currentOrder?.finalized) {
            this.currentOrder.uiState = this.currentOrder.uiState || {};
            this.currentOrder.uiState.hideFromOrderTabs = true;
        }
        // Không gọi selectNextOrder() ở đây: đổi order trước khi đóng Payment Success
        // khiến màn hình hiện order trống ($0, receipt trống). Order đã ẩn khỏi topbar
        // nhờ hideFromOrderTabs; user bấm "New Order" sẽ chuyển sang order mới.
    },
});
