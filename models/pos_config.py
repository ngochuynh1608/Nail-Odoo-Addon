# -*- coding: utf-8 -*-

from odoo import fields, models


class PosConfig(models.Model):
    _inherit = 'pos.config'

    # Commission Settings
    require_technician = fields.Boolean(
        string='Yêu cầu chọn thợ',
        default=False,
        help='Bắt buộc chọn thợ cho từng dịch vụ nail trước khi thanh toán'
    )
    
    technician_ids = fields.Many2many(
        'hr.employee',
        'pos_config_commission_technician_rel',
        'config_id',
        'employee_id',
        string='Danh sách thợ',
        domain="[('is_technician', '=', True)]",
        help='Danh sách thợ làm việc tại cửa hàng này. Nếu để trống, sẽ load tất cả thợ có is_technician=True'
    )
    
    commission_include_tip = fields.Boolean(
        string='Tính hoa hồng trên tip',
        default=False,
        help='Nếu bật, commission sẽ được tính trên cả tip; nếu tắt chỉ tính trên doanh thu dịch vụ'
    )
    
    commission_rounding = fields.Selection(
        [
            ('none', 'Không làm tròn'),
            ('round', 'Làm tròn'),
            ('floor', 'Làm tròn xuống'),
            ('ceil', 'Làm tròn lên'),
        ],
        string='Cách làm tròn hoa hồng',
        default='round',
        help='Cách làm tròn số tiền hoa hồng'
    )
