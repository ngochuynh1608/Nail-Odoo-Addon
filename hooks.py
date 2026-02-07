# -*- coding: utf-8 -*-
import logging
import odoo

_logger = logging.getLogger(__name__)


def post_init_hook(env):
    """Tạo ir.model.access cho nail.payroll, nail.booking, ... và menus.

    Các model được đăng ký từ Python; ir.model có thể chưa có trong idref
    khi load CSV, nên tạo access qua hook. Menus được tạo trong Python để
    tránh lỗi RelaxNG khi load XML (Odoo 18).
    """
    group_user = env.ref('base.group_user')
    group_system = env.ref('base.group_system')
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

    ensure_access('access_nail_payroll', 'nail.payroll', group_user)
    ensure_access('access_nail_payroll_line', 'nail.payroll.line', group_user)
    ensure_access('access_nail_payroll_wizard', 'nail.payroll.wizard', group_user)
    ensure_access('access_nail_payroll_system', 'nail.payroll', group_system)
    ensure_access('access_nail_payroll_line_system', 'nail.payroll.line', group_system)
    ensure_access('access_nail_payroll_wizard_system', 'nail.payroll.wizard', group_system)

    ensure_access('access_nail_booking', 'nail.booking', group_user)
    ensure_access('access_nail_booking_line', 'nail.booking.line', group_user)
    ensure_access('access_nail_checkin_wizard', 'nail.checkin.wizard', group_user)

    _create_menus(env)


def _create_menus(env):
    """Tạo action Self Check-in và tất cả menus Nail Management (tránh RelaxNG XML)."""
    try:
        _create_menus_impl(env)
    except Exception as e:
        _logger.exception("pos_commission_nail: _create_menus failed: %s", e)
        raise


def _create_menus_impl(env):
    env = env(context=dict(env.context, lang=None))
    Imd = env['ir.model.data'].sudo()
    Menu = env['ir.ui.menu'].sudo()

    def ref(xmlid, raise_if_not_found=True):
        if '.' not in xmlid:
            xmlid = 'pos_commission_nail.' + xmlid
        return env.ref(xmlid, raise_if_not_found=raise_if_not_found)

    def menu_get_or_create(xml_id, values):
        try:
            return ref(xml_id)
        except Exception:
            pass
        rec = Menu.create(values)
        Imd.create({
            'name': xml_id,
            'module': 'pos_commission_nail',
            'model': 'ir.ui.menu',
            'res_id': rec.id,
            'noupdate': True,
        })
        return rec

    group_user = ref('base.group_user')
    group_pos_manager = ref('point_of_sale.group_pos_manager')
    group_pos_user = ref('point_of_sale.group_pos_user')
    groups_all = group_user | group_pos_manager | group_pos_user

    if not Imd.search([('module', '=', 'pos_commission_nail'), ('name', '=', 'action_nail_self_checkin_page')], limit=1):
        act = env['ir.actions.act_url'].sudo().create({
            'name': 'Self Check-in (Tablet)',
            'url': '/nail/self_checkin',
            'target': 'new',
        })
        Imd.create({
            'name': 'action_nail_self_checkin_page',
            'module': 'pos_commission_nail',
            'model': 'ir.actions.act_url',
            'res_id': act.id,
            'noupdate': True,
        })

    root = menu_get_or_create('menu_nail_management_root', {
        'name': 'Nail Management',
        'sequence': 85,
        'groups_id': [odoo.Command.set(groups_all.ids)],
    })

    menu_get_or_create('menu_nail_booking', {
        'name': 'Booking / Đặt lịch',
        'parent_id': root.id,
        'action': '%s,%s' % (ref('action_nail_booking_list')._name, ref('action_nail_booking_list').id),
        'sequence': 1,
        'groups_id': [odoo.Command.set(groups_all.ids)],
    })
    menu_get_or_create('menu_nail_booking_popup', {
        'name': 'Thêm booking',
        'parent_id': root.id,
        'action': '%s,%s' % (ref('action_nail_booking_form_popup')._name, ref('action_nail_booking_form_popup').id),
        'sequence': 2,
        'groups_id': [odoo.Command.set(groups_all.ids)],
    })
    menu_get_or_create('menu_nail_checkin', {
        'name': 'Check-in tại quầy',
        'parent_id': root.id,
        'action': '%s,%s' % (ref('action_nail_checkin_wizard')._name, ref('action_nail_checkin_wizard').id),
        'sequence': 3,
        'groups_id': [odoo.Command.set(groups_all.ids)],
    })
    menu_get_or_create('menu_nail_self_checkin', {
        'name': 'Self Check-in (Tablet)',
        'parent_id': root.id,
        'action': '%s,%s' % (ref('action_nail_self_checkin_page')._name, ref('action_nail_self_checkin_page').id),
        'sequence': 35,
        'groups_id': [odoo.Command.set(groups_all.ids)],
    })
    menu_get_or_create('menu_nail_queue_board', {
        'name': 'Bảng hàng chờ (Queue)',
        'parent_id': root.id,
        'action': '%s,%s' % (ref('action_nail_queue_board')._name, ref('action_nail_queue_board').id),
        'sequence': 4,
        'groups_id': [odoo.Command.set(groups_all.ids)],
    })
    menu_get_or_create('menu_nail_technicians', {
        'name': 'Quản lý thợ',
        'parent_id': root.id,
        'action': '%s,%s' % (ref('action_nail_technicians')._name, ref('action_nail_technicians').id),
        'sequence': 10,
        'groups_id': [odoo.Command.set(groups_all.ids)],
    })

    menu_commission = menu_get_or_create('menu_nail_commission', {
        'name': 'Nail Commission',
        'parent_id': root.id,
        'sequence': 20,
        'groups_id': [odoo.Command.set(groups_all.ids)],
    })
    menu_get_or_create('menu_pos_commission_rules', {
        'name': 'Commission Rules',
        'parent_id': menu_commission.id,
        'action': '%s,%s' % (ref('action_pos_commission_rule')._name, ref('action_pos_commission_rule').id),
        'sequence': 10,
        'groups_id': [odoo.Command.set((group_user | group_pos_manager).ids)],
    })
    menu_get_or_create('menu_pos_technician_commission', {
        'name': 'Commission Reports',
        'parent_id': menu_commission.id,
        'action': '%s,%s' % (ref('action_pos_technician_commission')._name, ref('action_pos_technician_commission').id),
        'sequence': 20,
        'groups_id': [odoo.Command.set(groups_all.ids)],
    })

    menu_reports = menu_get_or_create('menu_nail_reports', {
        'name': 'Báo cáo',
        'parent_id': root.id,
        'sequence': 40,
        'groups_id': [odoo.Command.set(groups_all.ids)],
    })
    menu_get_or_create('menu_nail_general_reports', {
        'name': 'Báo cáo tổng hợp',
        'parent_id': menu_reports.id,
        'action': '%s,%s' % (ref('action_pos_technician_commission')._name, ref('action_pos_technician_commission').id),
        'sequence': 10,
        'groups_id': [odoo.Command.set(groups_all.ids)],
    })
    menu_get_or_create('menu_nail_payroll', {
        'name': 'Bảng lương',
        'parent_id': root.id,
        'action': '%s,%s' % (ref('action_nail_payroll_list')._name, ref('action_nail_payroll_list').id),
        'sequence': 30,
        'groups_id': [odoo.Command.set([group_user.id])],
    })
    menu_get_or_create('menu_nail_payroll_wizard', {
        'name': 'Tạo bảng lương',
        'parent_id': root.id,
        'action': '%s,%s' % (ref('action_nail_payroll_wizard')._name, ref('action_nail_payroll_wizard').id),
        'sequence': 31,
        'groups_id': [odoo.Command.set([group_user.id])],
    })

    env.registry.clear_cache()
