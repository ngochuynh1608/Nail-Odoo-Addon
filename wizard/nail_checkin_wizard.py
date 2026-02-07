# -*- coding: utf-8 -*-

from odoo import _, api, fields, models
from odoo.exceptions import UserError


class NailCheckinWizard(models.TransientModel):
    _name = 'nail.checkin.wizard'
    _description = 'Check-in tại quầy: tìm theo SĐT/tên, 1 nút Check-in'

    search_phone = fields.Char(string='Số điện thoại', help='Tìm theo số điện thoại')
    search_name = fields.Char(string='Tên khách', help='Tìm theo tên khách')
    booking_ids = fields.Many2many(
        'nail.booking',
        'nail_checkin_wizard_booking_rel',
        'wizard_id',
        'booking_id',
        string='Kết quả tìm kiếm',
        readonly=True,
    )
    booking_id = fields.Many2one(
        'nail.booking',
        string='Chọn booking để Check-in',
        help='Chọn 1 booking từ kết quả tìm kiếm, sau đó bấm Check-in.',
    )
    # Walk-in: tạo mới nhanh
    walkin_name = fields.Char(string='Tên khách (Walk-in)')
    walkin_phone = fields.Char(string='Số điện thoại (Walk-in)')
    walkin_notes = fields.Text(string='Ghi chú (Walk-in)')

    def action_search(self):
        """Tìm booking theo phone / name."""
        self.ensure_one()
        domain = ['|', ('state', '=', 'cancel'), ('state', '!=', 'cancel')]
        # Exclude cancelled in practice: active bookings
        domain = [('state', 'in', ['draft', 'confirmed'])]
        if self.search_phone and self.search_phone.strip():
            phone = self.search_phone.strip().replace(' ', '')
            domain.append(('customer_phone', 'ilike', phone))
        if self.search_name and self.search_name.strip():
            domain.append(('customer_name', 'ilike', self.search_name.strip()))
        if not self.search_phone and not self.search_name:
            # Hiển thị các booking draft/confirmed gần đây
            domain = [('state', 'in', ['draft', 'confirmed'])]
        bookings = self.env['nail.booking'].search(domain, order='booking_date desc', limit=20)
        self.booking_ids = bookings
        self.booking_id = bookings[0] if bookings else False
        return True

    def action_check_in(self):
        """1 nút CHECK-IN: gán thứ tự, chuyển trạng thái, đưa vào queue."""
        self.ensure_one()
        if not self.booking_id:
            raise UserError(_('Vui lòng chọn một booking để Check-in.'))
        self.booking_id.action_check_in()
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'nail.booking',
            'res_id': self.booking_id.id,
            'view_mode': 'form',
            'target': 'current',
        }

    def action_walkin_create(self):
        """Walk-in: thêm nhanh, không cần account. Tạo booking draft rồi check-in."""
        self.ensure_one()
        name = (self.walkin_name or '').strip() or _('Khách Walk-in')
        booking = self.env['nail.booking'].create({
            'customer_name': name,
            'customer_phone': (self.walkin_phone or '').strip(),
            'source': 'walk_in',
            'state': 'draft',
            'notes': self.walkin_notes or '',
        })
        booking.action_check_in()
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'nail.booking',
            'res_id': booking.id,
            'view_mode': 'form',
            'target': 'current',
        }
