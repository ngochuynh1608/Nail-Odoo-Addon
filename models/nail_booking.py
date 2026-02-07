# -*- coding: utf-8 -*-

from odoo import _, api, fields, models
from odoo.exceptions import UserError


class NailBooking(models.Model):
    _name = 'nail.booking'
    _description = 'Booking / Appointment Nail Salon'
    _order = 'queue_sequence asc, check_in_date asc, id asc'

    name = fields.Char(
        string='Mã booking',
        required=True,
        copy=False,
        readonly=True,
        default=lambda self: _('New'),
    )
    # Customer (có thể không có account)
    partner_id = fields.Many2one(
        'res.partner',
        string='Khách hàng (account)',
        ondelete='set null',
        help='Nếu có, link với contact. Walk-in có thể để trống.',
    )
    customer_name = fields.Char(string='Tên khách', required=True)
    customer_phone = fields.Char(string='Số điện thoại')
    # Booking info
    booking_date = fields.Datetime(
        string='Ngày đặt',
        default=fields.Datetime.now,
    )
    preferred_date = fields.Datetime(string='Ngày hẹn (mong muốn)')
    source = fields.Selection(
        [
            ('walk_in', 'Walk-in'),
            ('phone', 'Đặt qua điện thoại'),
            ('online', 'Online (phase 2)'),
        ],
        string='Nguồn',
        default='walk_in',
        required=True,
    )
    state = fields.Selection(
        [
            ('draft', 'Nháp'),
            ('confirmed', 'Đã xác nhận'),
            ('checked_in', 'Đã check-in / Trong hàng chờ'),
            ('in_service', 'Đang phục vụ'),
            ('done', 'Hoàn thành'),
            ('paid', 'Đã thanh toán'),
            ('cancel', 'Đã hủy'),
        ],
        string='Trạng thái',
        default='draft',
        required=True,
        copy=False,
    )
    # Queue
    queue_sequence = fields.Integer(
        string='Thứ tự hàng chờ',
        default=0,
        help='Thứ tự trong queue khi đã check-in. Số nhỏ = ưu tiên trước.',
    )
    check_in_date = fields.Datetime(
        string='Thời điểm check-in',
        readonly=True,
        help='Thời điểm khách check-in (vào hàng chờ).',
    )
    estimated_wait_minutes = fields.Integer(
        string='Thời gian chờ ước tính (phút)',
        default=0,
        help='Ước tính thời gian chờ (phút) dựa trên vị trí trong queue.',
    )
    # Technician (optional)
    technician_id = fields.Many2one(
        'hr.employee',
        string='Thợ phụ trách',
        domain="[('is_technician', '=', True)]",
        ondelete='set null',
    )
    # Price & time
    amount_total = fields.Float(
        string='Tổng tiền',
        compute='_compute_amount_total',
        store=True,
        digits='Product Price',
    )
    estimated_duration = fields.Integer(
        string='Thời gian ước tính (phút)',
        compute='_compute_estimated_duration',
        store=True,
        help='Tổng thời gian ước tính các dịch vụ (phút).',
    )
    notes = fields.Text(string='Ghi chú (design, màu…)')
    # Lines
    line_ids = fields.One2many(
        'nail.booking.line',
        'booking_id',
        string='Dịch vụ',
        copy=True,
    )
    # Link POS (khi đã thanh toán)
    pos_order_id = fields.Many2one(
        'pos.order',
        string='POS Order',
        readonly=True,
        copy=False,
    )
    company_id = fields.Many2one(
        'res.company',
        string='Công ty',
        default=lambda self: self.env.company,
    )
    # For filter queue by service
    product_ids = fields.Many2many(
        'product.product',
        string='Dịch vụ',
        compute='_compute_product_ids',
        store=False,
        help='Các dịch vụ trong booking (để filter).',
    )

    @api.depends('line_ids.product_id')
    def _compute_product_ids(self):
        for rec in self:
            rec.product_ids = rec.line_ids.mapped('product_id')

    @api.depends('line_ids.price_subtotal')
    def _compute_amount_total(self):
        for rec in self:
            rec.amount_total = sum(rec.line_ids.mapped('price_subtotal'))

    @api.depends('line_ids.duration')
    def _compute_estimated_duration(self):
        for rec in self:
            rec.estimated_duration = sum(rec.line_ids.mapped('duration'))

    @api.model
    def create(self, vals):
        if vals.get('name', _('New')) == _('New'):
            vals['name'] = self.env['ir.sequence'].next_by_code('nail.booking') or _('New')
        return super().create(vals)

    def action_confirm(self):
        self.write({'state': 'confirmed'})

    def action_check_in(self):
        """Check-in: gán thứ tự, chuyển trạng thái, đưa vào queue."""
        for booking in self:
            if booking.state not in ('draft', 'confirmed'):
                raise UserError(
                    _('Chỉ booking Nháp hoặc Đã xác nhận mới được check-in.')
                )
            # Lấy thứ tự tiếp theo trong queue (cùng ngày / session)
            max_seq = self.search([
                ('state', '=', 'checked_in'),
                ('id', '!=', booking.id),
            ], order='queue_sequence desc', limit=1)
            next_seq = (max_seq.queue_sequence + 1) if max_seq else 1
            booking.write({
                'state': 'checked_in',
                'queue_sequence': next_seq,
                'check_in_date': fields.Datetime.now(),
            })
        self._update_estimated_wait()
        return True

    def action_start_service(self):
        self.filtered(lambda b: b.state == 'checked_in').write({'state': 'in_service'})

    def action_done(self):
        self.filtered(lambda b: b.state == 'in_service').write({'state': 'done'})

    def action_paid(self):
        """Đánh dấu đã thanh toán (sau khi đã tạo POS order và thanh toán)."""
        self.write({'state': 'paid'})

    def action_cancel(self):
        self.write({'state': 'cancel'})

    def action_reopen(self):
        self.write({'state': 'draft'})

    def write(self, vals):
        res = super().write(vals)
        if not self.env.context.get('skip_queue_reorder') and ('queue_sequence' in vals or 'state' in vals):
            self._update_estimated_wait()
        return res

    def _update_estimated_wait(self):
        """Cập nhật thời gian chờ ước tính theo vị trí trong queue (tất cả đang chờ)."""
        queue = self.search([('state', 'in', ['checked_in', 'in_service'])], order='queue_sequence asc')
        for i, b in enumerate(queue):
            before = queue[:i]
            total_minutes = sum(before.mapped('estimated_duration')) if before else 0
            if b.estimated_wait_minutes != total_minutes:
                b.with_context(skip_queue_reorder=True).write({'estimated_wait_minutes': total_minutes})


class NailBookingLine(models.Model):
    _name = 'nail.booking.line'
    _description = 'Booking line - Dịch vụ trong booking'

    booking_id = fields.Many2one(
        'nail.booking',
        string='Booking',
        required=True,
        ondelete='cascade',
    )
    product_id = fields.Many2one(
        'product.product',
        string='Dịch vụ',
        required=True,
        domain=[('sale_ok', '=', True)],
    )
    name = fields.Char(related='product_id.name', readonly=True)
    product_uom_qty = fields.Float(string='Số lượng', default=1.0, digits='Product Unit of Measure')
    price_unit = fields.Float(string='Đơn giá', digits='Product Price', required=True)
    duration = fields.Integer(
        string='Thời gian (phút)',
        default=30,
        help='Thời gian ước tính cho dịch vụ này (phút).',
    )
    price_subtotal = fields.Float(
        string='Thành tiền',
        compute='_compute_price_subtotal',
        store=True,
        digits='Product Price',
    )
    technician_id = fields.Many2one(
        'hr.employee',
        string='Thợ',
        domain="[('is_technician', '=', True)]",
        ondelete='set null',
    )

    @api.depends('product_uom_qty', 'price_unit')
    def _compute_price_subtotal(self):
        for line in self:
            line.price_subtotal = line.product_uom_qty * line.price_unit

    @api.onchange('product_id')
    def _onchange_product_id(self):
        if self.product_id:
            self.price_unit = self.product_id.list_price
            if hasattr(self.product_id, 'duration') and self.product_id.duration:
                self.duration = int(self.product_id.duration)
            else:
                self.duration = 30
