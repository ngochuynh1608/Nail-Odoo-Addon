# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import UserError
from datetime import datetime, timedelta


class NailPayroll(models.Model):
    _name = 'nail.payroll'
    _description = 'Nail Payroll - Bảng lương thợ nail'
    _order = 'date_from desc, date_to desc'
    _rec_name = 'name'

    name = fields.Char(
        string='Tên bảng lương',
        required=True,
        default=lambda self: _('Bảng lương %s') % fields.Date.today().strftime('%Y-%m'),
        help='Tên bảng lương'
    )
    
    date_from = fields.Date(
        string='Từ ngày',
        required=True,
        help='Ngày bắt đầu tính lương'
    )
    
    date_to = fields.Date(
        string='Đến ngày',
        required=True,
        help='Ngày kết thúc tính lương'
    )
    
    state = fields.Selection([
        ('draft', 'Lập bảng'),
        ('calculated', 'Lập bảng'),
        ('confirmed', 'Lập bảng'),
        ('paid', 'Đã chi trả'),
    ], string='Trạng thái', default='draft', required=True, tracking=True)
    
    paid_amount = fields.Float(
        string='Đã trả',
        default=0.0,
        help='Số tiền đã thanh toán'
    )
    
    remaining_amount = fields.Float(
        string='Còn lại',
        compute='_compute_remaining',
        store=True,
        help='Số tiền còn lại phải trả'
    )
    
    note = fields.Text(
        string='Ghi chú',
        help='Ghi chú cho bảng lương'
    )
    
    date_range = fields.Char(
        string='Thời gian',
        compute='_compute_date_range',
        store=True,
        help='Khoảng thời gian tính lương (Từ ngày - Đến ngày)'
    )

    payment_status = fields.Char(
        string='Trạng thái chi trả',
        compute='_compute_payment_status',
        store=True,
        help='Đã thanh toán / Lập bảng tính'
    )

    @api.depends('state')
    def _compute_payment_status(self):
        for r in self:
            r.payment_status = _('Đã thanh toán') if r.state == 'paid' else _('Lập bảng tính')

    @api.depends('date_from', 'date_to')
    def _compute_date_range(self):
        """Tính toán hiển thị thời gian"""
        for payroll in self:
            if payroll.date_from and payroll.date_to:
                payroll.date_range = f"{payroll.date_from.strftime('%d/%m/%Y')} - {payroll.date_to.strftime('%d/%m/%Y')}"
            else:
                payroll.date_range = ''
    
    @api.depends('total_amount', 'paid_amount')
    def _compute_remaining(self):
        """Tính số tiền còn lại"""
        for payroll in self:
            payroll.remaining_amount = payroll.total_amount - payroll.paid_amount
    
    line_ids = fields.One2many(
        'nail.payroll.line',
        'payroll_id',
        string='Chi tiết lương',
        help='Danh sách lương của từng thợ'
    )
    
    total_commission = fields.Float(
        string='Tổng commission',
        compute='_compute_totals',
        store=True,
        help='Tổng commission của tất cả thợ'
    )
    
    total_tip = fields.Float(
        string='Tổng tip',
        compute='_compute_totals',
        store=True,
        help='Tổng tip của tất cả thợ'
    )
    
    total_bonus = fields.Float(
        string='Tổng thưởng',
        compute='_compute_totals',
        store=True,
        help='Tổng thưởng của tất cả thợ'
    )
    
    total_amount = fields.Float(
        string='Tổng tiền',
        compute='_compute_totals',
        store=True,
        help='Tổng tiền lương phải trả'
    )
    
    company_id = fields.Many2one(
        'res.company',
        string='Công ty',
        default=lambda self: self.env.company,
        required=True
    )
    
    @api.depends('line_ids.commission_amount', 'line_ids.tip_amount', 
                 'line_ids.bonus_amount', 'line_ids.total_amount')
    def _compute_totals(self):
        """Tính tổng các khoản"""
        for payroll in self:
            payroll.total_commission = sum(payroll.line_ids.mapped('commission_amount'))
            payroll.total_tip = sum(payroll.line_ids.mapped('tip_amount'))
            payroll.total_bonus = sum(payroll.line_ids.mapped('bonus_amount'))
            payroll.total_amount = sum(payroll.line_ids.mapped('total_amount'))
    
    @api.constrains('date_from', 'date_to')
    def _check_dates(self):
        """Kiểm tra ngày hợp lệ"""
        for payroll in self:
            if payroll.date_from > payroll.date_to:
                raise UserError('Ngày bắt đầu phải nhỏ hơn hoặc bằng ngày kết thúc!')

    @api.model
    def _register_hook(self):
        """Đảm bảo ir.model.access cho payroll tồn tại (chạy mỗi lần server khởi động, cả upgrade)."""
        res = super()._register_hook()
        self._ensure_payroll_access()
        return res

    @api.model
    def _ensure_payroll_access(self):
        """Tạo ir.model.access cho nail.payroll, .line, .wizard nếu chưa có."""
        group_user = self.env.ref('base.group_user', raise_if_not_found=False)
        group_system = self.env.ref('base.group_system', raise_if_not_found=False)
        if not group_user:
            return
        Access = self.env['ir.model.access'].sudo()
        for model_name, name in [
            ('nail.payroll', 'access_nail_payroll'),
            ('nail.payroll.line', 'access_nail_payroll_line'),
            ('nail.payroll.wizard', 'access_nail_payroll_wizard'),
        ]:
            model = self.env['ir.model']._get(model_name)
            if not model:
                continue
            if Access.search([('model_id', '=', model.id), ('group_id', '=', group_user.id)], limit=1):
                continue
            Access.create({
                'name': name,
                'model_id': model.id,
                'group_id': group_user.id,
                'perm_read': True,
                'perm_write': True,
                'perm_create': True,
                'perm_unlink': True,
            })
        if group_system:
            for model_name, name in [
                ('nail.payroll', 'access_nail_payroll_system'),
                ('nail.payroll.line', 'access_nail_payroll_line_system'),
                ('nail.payroll.wizard', 'access_nail_payroll_wizard_system'),
            ]:
                model = self.env['ir.model']._get(model_name)
                if not model or Access.search([('model_id', '=', model.id), ('group_id', '=', group_system.id)], limit=1):
                    continue
                Access.create({
                    'name': name,
                    'model_id': model.id,
                    'group_id': group_system.id,
                    'perm_read': True,
                    'perm_write': True,
                    'perm_create': True,
                    'perm_unlink': True,
                })

    def action_calculate(self):
        """Tính lương cho tất cả thợ"""
        self.ensure_one()
        
        if self.state != 'draft':
            raise UserError('Chỉ có thể tính lương khi ở trạng thái Nháp!')
        
        # Xóa các dòng cũ nếu có
        self.line_ids.unlink()
        
        # Lấy tất cả thợ
        technicians = self.env['hr.employee'].search([('is_technician', '=', True)])
        
        if not technicians:
            raise UserError('Không có thợ nào để tính lương!')
        
        # Tạo dòng lương cho từng thợ
        for technician in technicians:
            # Tính commission và tip trong khoảng thời gian
            domain = [
                ('technician_id', '=', technician.id),
                ('date_order', '>=', self.date_from),
                ('date_order', '<=', self.date_to),
                ('state', 'in', ['paid', 'done', 'invoiced']),
            ]
            
            commissions = self.env['pos.technician.commission'].search(domain)
            
            commission_amount = sum(commissions.mapped('commission_amount'))
            tip_amount = sum(commissions.mapped('tip_amount'))
            
            # Tạo dòng lương
            self.env['nail.payroll.line'].create({
                'payroll_id': self.id,
                'technician_id': technician.id,
                'commission_amount': commission_amount,
                'tip_amount': tip_amount,
                'bonus_amount': 0.0,  # Mặc định không có thưởng
            })
        
        # Cập nhật trạng thái
        self.state = 'calculated'
        
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Thành công',
                'message': f'Đã tính lương cho {len(technicians)} thợ',
                'type': 'success',
                'sticky': False,
            }
        }
    
    def action_confirm(self):
        """Xác nhận bảng lương"""
        self.ensure_one()
        if self.state != 'calculated':
            raise UserError('Chỉ có thể xác nhận khi đã tính lương!')
        self.state = 'confirmed'
    
    def action_set_to_paid(self):
        """Đánh dấu đã thanh toán"""
        self.ensure_one()
        if self.state != 'confirmed':
            raise UserError('Chỉ có thể đánh dấu đã thanh toán khi đã xác nhận!')
        self.state = 'paid'

    def action_open_payroll_lines(self):
        """Mở danh sách chi tiết lương (chỉ dòng thuộc bảng lương này)"""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Chi tiết lương'),
            'res_model': 'nail.payroll.line',
            'view_mode': 'list',
            'domain': [('payroll_id', '=', self.id)],
            'context': {'default_payroll_id': self.id},
        }


class NailPayrollLine(models.Model):
    _name = 'nail.payroll.line'
    _description = 'Nail Payroll Line - Chi tiết lương từng thợ'
    _order = 'technician_id'

    payroll_id = fields.Many2one(
        'nail.payroll',
        string='Bảng lương',
        required=True,
        ondelete='cascade',
        index=True
    )
    
    technician_id = fields.Many2one(
        'hr.employee',
        string='Thợ',
        required=True,
        domain="[('is_technician', '=', True)]",
        index=True
    )
    
    technician_name = fields.Char(
        string='Tên thợ',
        related='technician_id.name',
        store=True,
        readonly=True
    )
    
    commission_amount = fields.Float(
        string='Commission',
        default=0.0,
        help='Tổng commission nhận được trong kỳ'
    )
    
    tip_amount = fields.Float(
        string='Tip',
        default=0.0,
        help='Tổng tip nhận được trong kỳ'
    )
    
    bonus_amount = fields.Float(
        string='Thưởng',
        default=0.0,
        help='Số tiền thưởng thêm (có thể chỉnh sửa)'
    )
    
    total_amount = fields.Float(
        string='Tổng tiền',
        compute='_compute_total',
        store=True,
        help='Tổng tiền lương = Commission + Tip + Thưởng'
    )
    
    @api.depends('commission_amount', 'tip_amount', 'bonus_amount')
    def _compute_total(self):
        """Tính tổng tiền lương"""
        for line in self:
            line.total_amount = line.commission_amount + line.tip_amount + line.bonus_amount
