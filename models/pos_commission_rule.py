# -*- coding: utf-8 -*-

from odoo import api, fields, models
from odoo.exceptions import ValidationError


class PosCommissionRule(models.Model):
    _name = 'pos.commission.rule'
    _description = 'Commission Rule for Nail Salon'
    _order = 'sequence, id'

    name = fields.Char(
        string='Tên rule',
        required=True,
        help='Tên mô tả rule hoa hồng'
    )
    
    active = fields.Boolean(
        string='Kích hoạt',
        default=True,
        help='Bật/tắt rule này'
    )
    
    sequence = fields.Integer(
        string='Thứ tự',
        default=10,
        help='Thứ tự ưu tiên khi tìm rule (số nhỏ hơn = ưu tiên cao hơn)'
    )
    
    # Điều kiện áp dụng
    product_id = fields.Many2one(
        'product.product',
        string='Sản phẩm',
        ondelete='cascade',
        help='Áp dụng cho sản phẩm cụ thể (ưu tiên cao hơn category)'
    )
    
    category_id = fields.Many2one(
        'product.category',
        string='Danh mục',
        ondelete='cascade',
        help='Áp dụng cho tất cả sản phẩm trong danh mục này'
    )
    
    # Loại commission
    commission_type = fields.Selection(
        [
            ('percent', 'Phần trăm (%)'),
            ('fixed', 'Cố định'),
        ],
        string='Loại hoa hồng',
        required=True,
        default='percent',
        help='Cách tính hoa hồng: phần trăm hoặc số tiền cố định'
    )
    
    value = fields.Float(
        string='Giá trị',
        required=True,
        default=0.0,
        help='Giá trị hoa hồng: % nếu là percent, số tiền nếu là fixed'
    )
    
    # Override theo technician
    technician_override_ids = fields.One2many(
        'pos.commission.rule.technician',
        'rule_id',
        string='Override theo thợ',
        help='Ghi đè rule cho từng thợ cụ thể'
    )
    
    # Ghi chú
    note = fields.Text(
        string='Ghi chú',
        help='Ghi chú về rule này'
    )
    
    @api.constrains('product_id', 'category_id')
    def _check_product_or_category(self):
        """Phải có ít nhất 1 trong 2: product_id hoặc category_id"""
        for rule in self:
            if not rule.product_id and not rule.category_id:
                raise ValidationError(
                    'Rule "%s" phải có ít nhất Sản phẩm hoặc Danh mục' % rule.name
                )
    
    def _match_product(self, product):
        """Kiểm tra rule có match với product không"""
        self.ensure_one()
        if self.product_id and self.product_id.id == product.id:
            return True
        if self.category_id and product.categ_id.id == self.category_id.id:
            return True
        return False
    
    def get_commission_value(self, product, technician=None, base_amount=0.0):
        """
        Tính commission value cho product và technician
        
        :param product: product.product record
        :param technician: hr.employee record (optional)
        :param base_amount: Số tiền cơ sở để tính commission
        :return: dict với keys: type, value, amount, rule_id
        """
        self.ensure_one()
        
        # Kiểm tra override theo technician
        if technician:
            override = self.technician_override_ids.filtered(
                lambda o: o.technician_id.id == technician.id
            )
            if override:
                override = override[0]
                commission_type = override.commission_type
                value = override.value
            else:
                commission_type = self.commission_type
                value = self.value
        else:
            commission_type = self.commission_type
            value = self.value
        
        # Tính amount
        if commission_type == 'percent':
            amount = base_amount * (value / 100.0)
        else:  # fixed
            amount = value
        
        return {
            'type': commission_type,
            'value': value,
            'amount': amount,
            'rule_id': self.id,
        }


class PosCommissionRuleTechnician(models.Model):
    _name = 'pos.commission.rule.technician'
    _description = 'Commission Rule Override by Technician'

    rule_id = fields.Many2one(
        'pos.commission.rule',
        string='Rule',
        required=True,
        ondelete='cascade',
        index=True
    )
    
    technician_id = fields.Many2one(
        'hr.employee',
        string='Thợ',
        required=True,
        domain="[('is_technician', '=', True)]",
        ondelete='cascade',
        index=True
    )
    
    commission_type = fields.Selection(
        [
            ('percent', 'Phần trăm (%)'),
            ('fixed', 'Cố định'),
        ],
        string='Loại hoa hồng',
        required=True,
        default='percent'
    )
    
    value = fields.Float(
        string='Giá trị',
        required=True,
        default=0.0
    )
    
    _sql_constraints = [
        ('unique_rule_technician', 'unique(rule_id, technician_id)',
         'Mỗi thợ chỉ có thể có 1 override cho mỗi rule!')
    ]
