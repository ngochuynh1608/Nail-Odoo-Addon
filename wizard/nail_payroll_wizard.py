# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import UserError
from datetime import datetime, timedelta


class NailPayrollWizard(models.TransientModel):
    _name = 'nail.payroll.wizard'
    _description = 'Wizard tạo bảng lương'

    date_from = fields.Date(
        string='Từ ngày',
        required=True,
        default=lambda self: self._default_date_from(),
        help='Ngày bắt đầu tính lương'
    )

    date_to = fields.Date(
        string='Đến ngày',
        required=True,
        default=lambda self: self._default_date_to(),
        help='Ngày kết thúc tính lương'
    )

    quick_select = fields.Selection([
        ('this_week', 'Tuần này'),
        ('last_week', 'Tuần trước'),
        ('this_month', 'Tháng này'),
        ('last_month', 'Tháng trước'),
    ], string='Chọn nhanh', default='this_week', help='Chọn nhanh theo tuần/tháng (chu kỳ thường 1 tuần)')

    @api.model
    def _default_date_from(self):
        today = fields.Date.today()
        monday = today - timedelta(days=today.weekday())
        return monday

    @api.model
    def _default_date_to(self):
        today = fields.Date.today()
        monday = today - timedelta(days=today.weekday())
        return monday + timedelta(days=6)
    
    @api.onchange('quick_select')
    def _onchange_quick_select(self):
        """Cập nhật ngày khi chọn quick select"""
        today = fields.Date.today()
        
        if self.quick_select == 'this_week':
            # Tuần này: Thứ 2 đến Chủ nhật
            days_since_monday = today.weekday()
            monday = today - timedelta(days=days_since_monday)
            sunday = monday + timedelta(days=6)
            self.date_from = monday
            self.date_to = sunday
            
        elif self.quick_select == 'last_week':
            # Tuần trước
            days_since_monday = today.weekday()
            last_monday = today - timedelta(days=days_since_monday + 7)
            last_sunday = last_monday + timedelta(days=6)
            self.date_from = last_monday
            self.date_to = last_sunday
            
        elif self.quick_select == 'this_month':
            # Tháng này
            self.date_from = today.replace(day=1)
            self.date_to = today
            
        elif self.quick_select == 'last_month':
            # Tháng trước
            first_day_this_month = today.replace(day=1)
            last_day_last_month = first_day_this_month - timedelta(days=1)
            first_day_last_month = last_day_last_month.replace(day=1)
            self.date_from = first_day_last_month
            self.date_to = last_day_last_month
    
    def action_create_payroll(self):
        """Tạo bảng lương"""
        self.ensure_one()
        
        if self.date_from > self.date_to:
            raise UserError('Ngày bắt đầu phải nhỏ hơn hoặc bằng ngày kết thúc!')
        
        # Tạo bảng lương
        payroll = self.env['nail.payroll'].create({
            'name': f'Bảng lương {self.date_from.strftime("%d/%m/%Y")} - {self.date_to.strftime("%d/%m/%Y")}',
            'date_from': self.date_from,
            'date_to': self.date_to,
            'state': 'draft',
        })
        
        # Tính lương tự động
        payroll.action_calculate()
        
        # Mở form view của bảng lương vừa tạo
        return {
            'type': 'ir.actions.act_window',
            'name': 'Bảng lương',
            'res_model': 'nail.payroll',
            'res_id': payroll.id,
            'view_mode': 'form',
            'target': 'current',
        }
