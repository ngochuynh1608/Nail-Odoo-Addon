# -*- coding: utf-8 -*-

import json
from odoo import http
from odoo.http import request


class SelfCheckinController(http.Controller):
    """Màn hình self check-in cho tablet/kiosk – khách tự check-in, không cần đăng nhập."""

    @http.route('/nail/self_checkin', type='http', auth='public', website=False, csrf=False)
    def page(self, **kw):
        """Trang self check-in: 3 bước (SĐT, Tên/Email, Chọn dịch vụ) rồi hiển thị số thứ tự."""
        products = request.env['product.product'].sudo().search([
            ('sale_ok', '=', True),
        ], order='name')
        products_data = [{'id': p.id, 'name': p.name, 'price': p.list_price} for p in products]
        return request.render('pos_commission_nail.self_checkin_page', {
            'products': products,
            'products_json': json.dumps(products_data),
        })

    @http.route('/nail/self_checkin/submit', type='json', auth='public', csrf=False)
    def submit(self, phone=None, name=None, email=None, product_ids=None, **kw):
        """Tạo booking walk-in, check-in, trả về số thứ tự trong ngày."""
        if request.jsonrequest and 'params' in request.jsonrequest:
            params = request.jsonrequest['params']
            phone = params.get('phone', '')
            name = params.get('name', '')
            email = params.get('email', '')
            product_ids = params.get('product_ids') or []
        product_ids = product_ids or []
        name = (name or '').strip() or 'Khách self check-in'
        phone = (phone or '').strip() if isinstance(phone, str) else ''
        Booking = request.env['nail.booking'].sudo()
        Line = request.env['nail.booking.line'].sudo()
        booking = Booking.create({
            'customer_name': name,
            'customer_phone': phone or '',
            'source': 'walk_in',
            'state': 'draft',
        })
        for pid in product_ids:
            product = request.env['product.product'].sudo().browse(int(pid))
            if product.exists() and product.sale_ok:
                Line.create({
                    'booking_id': booking.id,
                    'product_id': product.id,
                    'price_unit': product.list_price,
                    'duration': getattr(product, 'duration', 30) or 30,
                })
        booking.action_check_in()
        return {
            'queue_number': booking.queue_sequence,
            'booking_name': booking.name,
            'estimated_wait_minutes': booking.estimated_wait_minutes,
        }
