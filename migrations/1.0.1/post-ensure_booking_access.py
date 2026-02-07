# -*- coding: utf-8 -*-
"""Tạo quyền truy cập cho nail.booking, nail.booking.line, nail.checkin.wizard.

post_init_hook chỉ chạy khi cài mới, không chạy khi upgrade.
Migration này chạy khi upgrade để đảm bảo menu Booking/Check-in/Queue hiển thị.
"""

from odoo import api, SUPERUSER_ID


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    group_user = env.ref('base.group_user')
    Access = env['ir.model.access'].sudo()

    def ensure_access(name, model_name, group, perm_read=1, perm_write=1, perm_create=1, perm_unlink=1):
        model = env['ir.model']._get(model_name)
        if not model:
            return
        exists = Access.search([('name', '=', name), ('group_id', '=', group.id)], limit=1)
        if exists:
            return
        Access.create({
            'name': name,
            'model_id': model.id,
            'group_id': group.id,
            'perm_read': perm_read,
            'perm_write': perm_write,
            'perm_create': perm_create,
            'perm_unlink': perm_unlink,
        })

    ensure_access('access_nail_booking', 'nail.booking', group_user)
    ensure_access('access_nail_booking_line', 'nail.booking.line', group_user)
    ensure_access('access_nail_checkin_wizard', 'nail.checkin.wizard', group_user)
