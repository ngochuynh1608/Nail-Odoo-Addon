# -*- coding: utf-8 -*-

from odoo import api, fields, models
import math


class PosTechnicianCommission(models.Model):
    _name = 'pos.technician.commission'
    _description = 'Commission Record for Technician'
    _order = 'date desc, order_id desc, line_id'
    _rec_name = 'display_name'

    # Relations
    order_id = fields.Many2one(
        'pos.order',
        string='Order',
        required=True,
        ondelete='cascade',
        index=True,
        readonly=True
    )
    
    line_id = fields.Many2one(
        'pos.order.line',
        string='Order Line',
        required=True,
        ondelete='cascade',
        index=True,
        readonly=True
    )
    
    technician_id = fields.Many2one(
        'hr.employee',
        string='Thợ',
        required=True,
        domain="[('is_technician', '=', True)]",
        ondelete='restrict',
        index=True,
        readonly=True
    )
    
    pos_config_id = fields.Many2one(
        'pos.config',
        string='Cửa hàng',
        related='order_id.config_id',
        store=True,
        readonly=True,
        index=True
    )
    
    # Dates
    date = fields.Datetime(
        string='Ngày',
        related='order_id.date_order',
        store=True,
        readonly=True,
        index=True
    )
    
    date_order = fields.Date(
        string='Ngày đơn hàng',
        compute='_compute_date_order',
        store=True,
        readonly=True,
        index=True
    )
    
    @api.depends('date')
    def _compute_date_order(self):
        """Convert Datetime to Date"""
        for record in self:
            if record.date:
                record.date_order = record.date.date()
            else:
                record.date_order = False
    
    # Product info
    product_id = fields.Many2one(
        'product.product',
        string='Sản phẩm',
        related='line_id.product_id',
        store=True,
        readonly=True
    )
    
    product_name = fields.Char(
        string='Tên sản phẩm',
        related='line_id.product_id.name',
        store=True,
        readonly=True
    )
    
    # Amounts
    base_amount = fields.Float(
        string='Số tiền cơ sở',
        required=True,
        readonly=True,
        help='Số tiền dùng để tính commission (sau discount, trước tip)'
    )
    
    tip_amount = fields.Float(
        string='Tip',
        default=0.0,
        readonly=True
    )
    
    commission_base = fields.Float(
        string='Cơ sở tính hoa hồng',
        compute='_compute_commission_base',
        store=True,
        readonly=True,
        help='Số tiền dùng để tính commission (có thể bao gồm tip nếu config bật)'
    )
    
    commission_rate = fields.Float(
        string='Tỷ lệ hoa hồng (%)',
        readonly=True,
        help='Tỷ lệ hoa hồng được áp dụng'
    )
    
    commission_amount = fields.Float(
        string='Hoa hồng',
        required=True,
        readonly=True,
        help='Số tiền hoa hồng thực tế'
    )
    
    # Rule info
    rule_id = fields.Many2one(
        'pos.commission.rule',
        string='Rule áp dụng',
        readonly=True,
        help='Rule commission được sử dụng để tính hoa hồng'
    )
    
    rule_name = fields.Char(
        string='Tên rule',
        related='rule_id.name',
        readonly=True
    )
    
    # Display
    display_name = fields.Char(
        string='Tên hiển thị',
        compute='_compute_display_name',
        store=True
    )
    
    # State
    state = fields.Selection(
        [
            ('draft', 'Nháp'),
            ('paid', 'Đã thanh toán'),
            ('done', 'Hoàn thành'),
            ('invoiced', 'Đã xuất hóa đơn'),
            ('cancel', 'Hủy'),
        ],
        string='Trạng thái',
        related='order_id.state',
        store=True,
        readonly=True,
        index=True
    )
    
    @api.depends('base_amount', 'tip_amount', 'order_id.config_id.commission_include_tip')
    def _compute_commission_base(self):
        """Tính commission base: có thể bao gồm tip nếu config bật"""
        for record in self:
            config = record.order_id.config_id
            if config.commission_include_tip:
                record.commission_base = record.base_amount + record.tip_amount
            else:
                record.commission_base = record.base_amount
    
    @api.depends('technician_id', 'product_id', 'date_order', 'commission_amount')
    def _compute_display_name(self):
        """Tạo tên hiển thị"""
        for record in self:
            parts = []
            if record.technician_id:
                parts.append(record.technician_id.name)
            if record.product_id:
                parts.append(record.product_id.name)
            if record.date_order:
                parts.append(str(record.date_order))
            if record.commission_amount:
                parts.append(f"{record.commission_amount:,.0f}đ")
            record.display_name = ' - '.join(parts) if parts else f"Commission #{record.id}"
    
    @api.model
    def create_from_order_line(self, line, rule_result=None):
        """
        Tạo commission record từ order line
        
        :param line: pos.order.line record
        :param rule_result: dict từ rule.get_commission_value() (optional)
        :return: pos.technician.commission record
        """
        if not line.technician_id:
            return self.env['pos.technician.commission']
        
        # Tính base amount (không bao gồm tax, sau discount, trước tip)
        base_amount = line.price_subtotal
        
        # Tính commission
        config = line.order_id.config_id
        commission_base = base_amount
        if config.commission_include_tip and line.tip_amount:
            commission_base += line.tip_amount
        
        if rule_result:
            commission_amount = rule_result['amount']
            commission_rate = rule_result['value'] if rule_result['type'] == 'percent' else 0.0
            rule_id = rule_result.get('rule_id')
        else:
            # Fallback: dùng commission_rate từ line
            commission_rate = line.commission_rate or 0.0
            commission_amount = commission_base * (commission_rate / 100.0)
            rule_id = False
        
        # Rounding
        if config.commission_rounding == 'round':
            commission_amount = round(commission_amount)
        elif config.commission_rounding == 'floor':
            commission_amount = math.floor(commission_amount)
        elif config.commission_rounding == 'ceil':
            commission_amount = math.ceil(commission_amount)
        # else: 'none' - không làm tròn
        
        vals = {
            'order_id': line.order_id.id,
            'line_id': line.id,
            'technician_id': line.technician_id.id,
            'base_amount': base_amount,
            'tip_amount': line.tip_amount or 0.0,
            'commission_rate': commission_rate,
            'commission_amount': commission_amount,
            'rule_id': rule_id,
        }
        
        # Xóa record cũ nếu có (tránh duplicate)
        existing = self.search([
            ('line_id', '=', line.id),
            ('technician_id', '=', line.technician_id.id),
        ])
        if existing:
            existing.unlink()
        
        return self.create(vals)
