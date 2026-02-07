# -*- coding: utf-8 -*-

from odoo import api, fields, models
from odoo.exceptions import UserError


class PosOrder(models.Model):
    _inherit = 'pos.order'

    def _validate_technician_required(self):
        """Validate technician required trước khi payment"""
        for order in self:
            config = order.config_id
            if not config.require_technician:
                continue
            
            # Kiểm tra lines thiếu technician
            lines_without_tech = order.lines.filtered(
                lambda l: l.product_id.type == 'service' and not l.technician_id
            )
            
            if lines_without_tech:
                product_names = ', '.join(lines_without_tech.mapped('product_id.name'))
                raise UserError(
                    f'Vui lòng chọn thợ cho các dịch vụ sau:\n{product_names}'
                )
    
    def _get_total_tip(self):
        """Tổng tip từ lines (backend)."""
        return sum(self.lines.mapped("tip_amount"))

    def _compute_prices(self):
        """Override: amount_total = base + tax + total_tip để order detail hiển thị đúng."""
        super()._compute_prices()
        for order in self:
            total_tip = sum(order.lines.mapped("tip_amount"))
            if total_tip:
                order.amount_total = order.amount_total + total_tip
                order.amount_difference = order.amount_paid - order.amount_total

    def action_pos_order_paid(self):
        """Override để validate và tạo commission records.
        Gọi super() trước để state='paid' luôn được set.
        Nếu super() raise "Order not fully paid" do tip (amount_paid >= amount_total + tip),
        vẫn đánh dấu paid. Validate/commission chạy sau; lỗi chỉ log.
        """
        import logging
        from odoo.tools import float_compare

        _logger = logging.getLogger(__name__)
        currency = self.currency_id
        rounding = currency.rounding

        try:
            result = super().action_pos_order_paid()
        except UserError as e:
            msg = str(e)
            if "not fully paid" not in msg:
                raise
            total_tip = self._get_total_tip()
            # Overpaid: paid includes tip, backend total does not (amount_paid >= amount_total + tip)
            if total_tip > 0 and float_compare(
                self.amount_paid, self.amount_total + total_tip, precision_rounding=rounding
            ) >= 0:
                self.write({"state": "paid"})
                _logger.info(
                    "[pos_commission_nail] Marked order %s paid (amount_paid >= amount_total + tip).",
                    self.name,
                )
                result = True
            # Underpaid by tip: total includes tip, paid = base+tax only (amount_paid >= amount_total - tip)
            elif total_tip > 0 and float_compare(
                self.amount_paid, self.amount_total - total_tip, precision_rounding=rounding
            ) >= 0:
                self.write({"state": "paid"})
                _logger.info(
                    "[pos_commission_nail] Marked order %s paid (amount_paid >= amount_total - tip; tip not required).",
                    self.name,
                )
                result = True
            else:
                raise

        try:
            self._validate_technician_required()
        except Exception as e:
            _logger.warning(
                "[pos_commission_nail] Technician validation failed (order still marked paid): %s",
                str(e),
            )

        try:
            self._create_commission_records()
        except Exception as e:
            _logger.error(
                "[pos_commission_nail] Error creating commission records: %s",
                str(e),
                exc_info=True,
            )

        return result
    
    def _create_commission_records(self):
        """Tạo commission records cho tất cả lines có technician.
        Luôn tạo record khi line có technician_id (kể cả commission = 0) để hiển thị trong Nail Commission.
        """
        import logging
        _logger = logging.getLogger(__name__)
        
        Commission = self.env['pos.technician.commission']
        
        for order in self:
            # Flush để đảm bảo mọi write (sync technician_id) đã ghi xuống DB
            order.flush_recordset()
            order.lines.flush_recordset()
            # Đọc lại lines để lấy dữ liệu mới nhất (technician_id từ sync)
            order = order.browse(order.ids)
            
            _logger.info(
                "[pos_commission_nail] Creating commission records for order: %s, lines count: %s, lines with technician: %s",
                order.name,
                len(order.lines),
                sum(1 for l in order.lines if l.technician_id),
            )
            for line in order.lines:
                if not line.technician_id:
                    _logger.info(
                        "[pos_commission_nail] Line %s (uuid=%s) has no technician, skipping",
                        line.id,
                        getattr(line, "uuid", None),
                    )
                    continue
                
                # Đảm bảo computed fields đã được tính (invalidate để đọc lại)
                line.invalidate_recordset(['commission_rule_id', 'commission_rate', 'commission_amount'])
                
                _logger.info("[pos_commission_nail] Processing line %s with technician %s", 
                            line.id, line.technician_id.name)
                
                # Tính base amount (không bao gồm tax)
                base_amount = line.price_subtotal
                if order.config_id.commission_include_tip and line.tip_amount:
                    base_amount += line.tip_amount
                
                _logger.info("[pos_commission_nail] Base amount: %s, Commission rule: %s, Commission rate: %s, Commission amount: %s",
                            base_amount, line.commission_rule_id.name if line.commission_rule_id else 'None',
                            line.commission_rate, line.commission_amount)
                
                # Tìm rule nếu có
                rule_result = None
                if line.commission_rule_id:
                    rule_result = line.commission_rule_id.get_commission_value(
                        line.product_id,
                        line.technician_id,
                        base_amount
                    )
                    _logger.info("[pos_commission_nail] Rule result: %s", rule_result)
                else:
                    # Nếu không có rule, dùng default commission của thợ hoặc commission_amount đã tính
                    if line.technician_id.default_commission_type and line.technician_id.default_commission_value:
                        # Có default commission của thợ
                        if line.technician_id.default_commission_type == 'percent':
                            commission_amount = base_amount * (line.technician_id.default_commission_value / 100.0)
                        else:
                            commission_amount = line.technician_id.default_commission_value
                        
                        rule_result = {
                            'type': line.technician_id.default_commission_type,
                            'value': line.technician_id.default_commission_value,
                            'amount': commission_amount,
                            'rule_id': False,
                        }
                        _logger.info("[pos_commission_nail] Using technician default commission: %s", rule_result)
                    elif line.commission_rate > 0 or (line.commission_amount and line.commission_amount > 0):
                        # Dùng commission_rate và commission_amount đã tính từ line
                        rule_result = {
                            'type': 'percent' if line.commission_rate > 0 else 'fixed',
                            'value': line.commission_rate if line.commission_rate > 0 else 0,
                            'amount': line.commission_amount or 0.0,
                            'rule_id': False,
                        }
                        _logger.info("[pos_commission_nail] Using computed commission: %s", rule_result)
                    else:
                        _logger.info("[pos_commission_nail] No rule and no default commission for line %s. Creating record with commission 0.", line.id)
                
                # Luôn tạo commission record khi có technician_id (kể cả commission = 0)
                try:
                    commission_record = Commission.create_from_order_line(line, rule_result)
                    _logger.info("[pos_commission_nail] Created commission record: %s", commission_record.id)
                except Exception as e:
                    _logger.error("[pos_commission_nail] Error creating commission record: %s", str(e), exc_info=True)
    
    @api.model
    def _order_fields(self, ui_order):
        """Override để nhận technician_id từ UI lines"""
        import logging
        _logger = logging.getLogger(__name__)
        
        _logger.info("[pos_commission_nail] _order_fields called with ui_order lines: %s", 
                    [line.get('technician_id') for line in ui_order.get('lines', [])])
        
        result = super()._order_fields(ui_order)
        # Technician_id đã được xử lý trong _order_line_fields
        return result
    
    @api.model
    def _process_order(self, order, existing_order):
        """Override: xử lý technician_id; ép amount_total (có tip) / amount_paid; đảm bảo order paid được đánh dấu paid."""
        import logging
        _logger = logging.getLogger(__name__)

        was_paid = order.get("state") == "paid"

        if order.get("lines"):
            _logger.debug(
                "[pos_commission_nail] _process_order - lines technician: %s",
                [line[2].get("technician_id") if isinstance(line, (list, tuple)) and len(line) > 2 else None
                 for line in order.get("lines", [])],
            )

        result = super()._process_order(order, existing_order)
        pos_order = self.browse(result)
        pos_order.with_context(backend_recomputation=True)._compute_prices()
        pos_order.write({
            "amount_total": pos_order.amount_total,
            "amount_tax": pos_order.amount_tax,
            "amount_paid": pos_order.amount_paid,
            "amount_difference": pos_order.amount_difference,
        })

        # Đồng bộ technician_id và tip_amount từ payload vào lines (đảm bảo có record khi tạo commission)
        for item in order.get("lines", []):
            if not isinstance(item, (list, tuple)) or len(item) < 3:
                continue
            cmd, _line_id, vals = item[0], item[1], item[2]
            if cmd not in (0, 1):
                continue
            uuid_val = vals.get("uuid")
            tech_id = vals.get("technician_id")
            tip_val = vals.get("tip_amount")
            if not uuid_val:
                continue
            line = pos_order.lines.filtered(lambda l: l.uuid == uuid_val)
            if not line:
                continue
            write_vals = {}
            if tech_id not in (None, False, ""):
                try:
                    write_vals["technician_id"] = int(tech_id)
                except (TypeError, ValueError):
                    pass
            if tip_val is not None:
                try:
                    write_vals["tip_amount"] = float(tip_val)
                except (TypeError, ValueError):
                    pass
            if write_vals:
                line.write(write_vals)
                _logger.info(
                    "[pos_commission_nail] Synced line uuid=%s technician_id=%s tip_amount=%s",
                    uuid_val, write_vals.get("technician_id"), write_vals.get("tip_amount"),
                )

        if was_paid and pos_order.state == "draft":
            pos_order.write({"state": "paid"})
            _logger.info(
                "[pos_commission_nail] Order %s synced as paid but was still draft; set state=paid.",
                pos_order.name,
            )

        return result


class PosOrderLine(models.Model):
    _inherit = 'pos.order.line'

    @api.model_create_multi
    def create(self, vals_list):
        """Đảm bảo technician_id và tip_amount từ UI luôn được ghi khi tạo line."""
        import logging
        _logger = logging.getLogger(__name__)
        for vals in vals_list:
            if vals.get("technician_id") is not None:
                _logger.info(
                    "[pos_commission_nail] pos.order.line create with technician_id=%s",
                    vals.get("technician_id"),
                )
            if "tip_amount" in vals:
                _logger.info(
                    "[pos_commission_nail] pos.order.line create with tip_amount=%s",
                    vals.get("tip_amount"),
                )
        return super().create(vals_list)

    # Technician
    technician_id = fields.Many2one(
        'hr.employee',
        string='Thợ',
        domain="[('is_technician', '=', True)]",
        ondelete='set null',
        index=True,
        help='Thợ được gán cho dịch vụ này'
    )
    
    technician_name = fields.Char(
        string='Tên thợ',
        related='technician_id.name',
        store=True,
        readonly=True
    )
    
    # Tip
    tip_amount = fields.Float(
        string='Tip',
        default=0.0,
        help='Tiền tip cho dịch vụ này'
    )
    
    # Commission
    commission_rate = fields.Float(
        string='Tỷ lệ hoa hồng (%)',
        compute='_compute_commission_rate',
        store=True,
        readonly=True,
        help='Tỷ lệ hoa hồng được áp dụng (từ rule hoặc default)'
    )
    
    commission_amount = fields.Float(
        string='Hoa hồng',
        compute='_compute_commission_amount',
        store=True,
        readonly=True,
        help='Số tiền hoa hồng được tính'
    )
    
    commission_rule_id = fields.Many2one(
        'pos.commission.rule',
        string='Rule hoa hồng',
        compute='_compute_commission_rule',
        store=True,
        readonly=True,
        help='Rule commission được sử dụng'
    )
    
    @api.depends('product_id', 'technician_id', 'order_id.config_id')
    def _compute_commission_rule(self):
        """Tìm rule commission phù hợp"""
        for line in self:
            if not line.product_id or not line.technician_id:
                line.commission_rule_id = False
                continue
            
            # Tìm rule: ưu tiên product_id, sau đó category_id
            # Sắp xếp theo sequence (nhỏ hơn = ưu tiên cao hơn)
            rules = self.env['pos.commission.rule'].search([
                ('active', '=', True),
                '|',
                ('product_id', '=', line.product_id.id),
                ('category_id', '=', line.product_id.categ_id.id),
            ], order='sequence, id')
            
            # Tìm rule match đầu tiên
            matched_rule = False
            for rule in rules:
                if rule._match_product(line.product_id):
                    matched_rule = rule
                    break
            
            line.commission_rule_id = matched_rule
    
    @api.depends('commission_rule_id', 'technician_id', 'order_id.config_id', 
                 'technician_id.default_commission_type', 'technician_id.default_commission_value')
    def _compute_commission_rate(self):
        """Tính commission rate từ rule hoặc default của thợ"""
        for line in self:
            if not line.technician_id:
                line.commission_rate = 0.0
                continue
            
            if line.commission_rule_id:
                # Kiểm tra override theo technician
                override = line.commission_rule_id.technician_override_ids.filtered(
                    lambda o: o.technician_id.id == line.technician_id.id
                )
                if override:
                    # Có override: dùng value từ override
                    if override[0].commission_type == 'percent':
                        line.commission_rate = override[0].value
                    else:
                        # Fixed: không có rate
                        line.commission_rate = 0.0
                else:
                    # Không có override: dùng rule value
                    if line.commission_rule_id.commission_type == 'percent':
                        line.commission_rate = line.commission_rule_id.value
                    else:
                        line.commission_rate = 0.0
            else:
                # Không có rule: dùng default commission của thợ
                if line.technician_id.default_commission_type == 'percent':
                    line.commission_rate = line.technician_id.default_commission_value or 0.0
                else:
                    # Fixed: không có rate
                    line.commission_rate = 0.0
    
    @api.depends('price_subtotal', 'tip_amount', 'commission_rate', 
                 'commission_rule_id', 'technician_id', 'order_id.config_id',
                 'technician_id.default_commission_type', 'technician_id.default_commission_value')
    def _compute_commission_amount(self):
        """Tính commission amount"""
        for line in self:
            if not line.technician_id:
                line.commission_amount = 0.0
                continue
            
            config = line.order_id.config_id
            
            # Tính base amount (không bao gồm tax, có thể bao gồm tip)
            base_amount = line.price_subtotal
            if config.commission_include_tip and line.tip_amount:
                base_amount += line.tip_amount
            
            # Tính commission
            if line.commission_rule_id:
                # Dùng rule
                rule_result = line.commission_rule_id.get_commission_value(
                    line.product_id,
                    line.technician_id,
                    base_amount
                )
                commission_amount = rule_result['amount']
            else:
                # Không có rule: dùng default commission của thợ
                if line.technician_id.default_commission_type == 'percent':
                    # Phần trăm: tính từ base amount
                    commission_amount = base_amount * (line.technician_id.default_commission_value / 100.0)
                elif line.technician_id.default_commission_type == 'fixed':
                    # Cố định: dùng giá trị cố định
                    commission_amount = line.technician_id.default_commission_value or 0.0
                else:
                    # Fallback: dùng rate (nếu có)
                    commission_amount = base_amount * (line.commission_rate / 100.0)
            
            # Rounding
            if config.commission_rounding == 'round':
                commission_amount = round(commission_amount)
            elif config.commission_rounding == 'floor':
                import math
                commission_amount = math.floor(commission_amount)
            elif config.commission_rounding == 'ceil':
                import math
                commission_amount = math.ceil(commission_amount)
            # else: 'none' - không làm tròn
            
            line.commission_amount = commission_amount
    
    @api.model
    def _load_pos_data_fields(self, config_id):
        """Override để thêm technician_id và technician_name vào fields được load"""
        fields = super()._load_pos_data_fields(config_id)
        if 'technician_id' not in fields:
            fields.append('technician_id')
        if 'technician_name' not in fields:
            fields.append('technician_name')
        if 'tip_amount' not in fields:
            fields.append('tip_amount')
        return fields
    
    @api.model
    def _order_line_fields(self, line, session_id=None):
        """Override để nhận technician_id từ UI"""
        import logging
        _logger = logging.getLogger(__name__)
        
        _logger.info("[pos_commission_nail] _order_line_fields called with line: %s", line)
        
        result = super()._order_line_fields(line, session_id)
        if result and len(result) > 2:
            values = result[2]
            # Store technician_id from UI
            if line.get('technician_id'):
                values['technician_id'] = line['technician_id']
                _logger.info("[pos_commission_nail] Setting technician_id: %s", line['technician_id'])
            else:
                _logger.warning("[pos_commission_nail] No technician_id in line data: %s", line)
            if line.get('tip_amount'):
                values['tip_amount'] = line['tip_amount']
        else:
            _logger.warning("[pos_commission_nail] Invalid result format: %s", result)
        return result
    
    def _export_for_ui(self, orderline):
        """Export technician info cho UI"""
        result = super()._export_for_ui(orderline)
        result['technician_id'] = orderline.technician_id.id if orderline.technician_id else None
        result['technician_name'] = orderline.technician_name or ''
        result['tip_amount'] = orderline.tip_amount
        result['commission_rate'] = orderline.commission_rate
        result['commission_amount'] = orderline.commission_amount
        return result
