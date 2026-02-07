# -*- coding: utf-8 -*-

from odoo import api, fields, models


class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    is_technician = fields.Boolean(
        string='Là thợ',
        default=False,
        help='Đánh dấu nhân viên này là thợ nail để hiển thị trong POS'
    )
    
    # Default Commission Settings cho thợ
    default_commission_type = fields.Selection(
        [
            ('percent', 'Phần trăm (%)'),
            ('fixed', 'Cố định'),
        ],
        string='Loại hoa hồng mặc định',
        default='percent',
        help='Loại hoa hồng mặc định cho thợ này (sẽ được dùng nếu không có rule nào match)'
    )
    
    default_commission_value = fields.Float(
        string='Giá trị hoa hồng mặc định',
        default=0.0,
        help='Giá trị hoa hồng mặc định: % nếu là percent, số tiền nếu là fixed'
    )
    
    # Computed để tương thích với pos_nails_salon
    def _is_technician_any(self):
        """Check cả is_technician và is_nail_technician (tương thích với pos_nails_salon)"""
        return self.is_technician or (hasattr(self, 'is_nail_technician') and self.is_nail_technician)
    
    # Computed fields for reporting
    total_commission = fields.Float(
        string='Tổng hoa hồng',
        compute='_compute_commission_totals',
        store=False,
        help='Tổng hoa hồng đã nhận (từ commission records)'
    )
    
    @api.depends_context('date_from', 'date_to')
    def _compute_commission_totals(self):
        """Tính tổng commission từ commission records"""
        for emp in self:
            domain = [
                ('technician_id', '=', emp.id),
                ('state', 'in', ['paid', 'done', 'invoiced']),
            ]
            
            # Filter by date if context provided
            if self.env.context.get('date_from'):
                domain.append(('date_order', '>=', self.env.context['date_from']))
            if self.env.context.get('date_to'):
                domain.append(('date_order', '<=', self.env.context['date_to']))
            
            commissions = self.env['pos.technician.commission'].search(domain)
            emp.total_commission = sum(commissions.mapped('commission_amount'))
