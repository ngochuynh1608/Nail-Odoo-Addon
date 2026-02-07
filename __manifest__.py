# -*- coding: utf-8 -*-
{
    'name': 'POS Commission Nail',
    'version': '18.0.1.0.3',
    'license': 'LGPL-3',
    'summary': 'POS Commission Management cho Nail Salon - Quản lý thợ và hoa hồng',
    'description': '''
        Module POS Commission cho tiệm Nail Salon - Odoo 18
        
        Tính năng chính:
        ================
        
        1. Quản lý Thợ (Technician)
        ---------------------------
        - Gán thợ cho từng dịch vụ trong order
        - Chọn thợ mặc định cho order
        - Override thợ theo từng line
        - Validate bắt buộc chọn thợ (nếu cấu hình)
        
        2. Commission Rules
        ------------------
        - Tạo rule hoa hồng theo sản phẩm hoặc danh mục
        - Hỗ trợ 2 loại: Phần trăm (%) hoặc Cố định
        - Override rule theo từng thợ
        - Ưu tiên rule: Product > Category > Default
        
        3. Tính Commission
        -------------------
        - Tự động tính commission khi payment thành công
        - Hỗ trợ tính commission trên tip (tùy cấu hình)
        - Làm tròn commission (round/floor/ceil/none)
        - Lưu commission records để báo cáo
        
        4. Báo cáo
        ----------
        - Báo cáo commission theo ngày/thợ/sản phẩm
        - Pivot và Graph views
        - Filter theo date range, technician, session
        
        5. POS Frontend
        --------------
        - Nút "Chọn thợ" trong POS
        - Popup chọn technician
        - Hiển thị technician trên mỗi orderline
        - Validate trước khi payment
    ''',
    'author': 'Your Company',
    'category': 'Point of Sale',
    'depends': [
        'point_of_sale',
        'hr',
        'pos_hr',
    ],
    'data': [
        'security/ir.model.access.csv',
        'data/booking_sequence.xml',
        'views/hr_employee_views.xml',
        'views/pos_config_views.xml',
        'views/pos_commission_rule_views.xml',
        'views/pos_order_views.xml',
        'views/pos_technician_commission_views.xml',
        'views/nail_booking_views.xml',
        'views/nail_queue_views.xml',
        'views/self_checkin_templates.xml',
        'wizard/nail_checkin_wizard_views.xml',
        'views/nail_payroll_views.xml',
        'views/menu_views.xml',
    ],
    'assets': {
        'point_of_sale._assets_pos': [
            'pos_commission_nail/static/src/js/pos_store.js',
            'pos_commission_nail/static/src/js/order_summary.js',
            'pos_commission_nail/static/src/js/payment_screen.js',
            'pos_commission_nail/static/src/js/technician_popup.js',
            'pos_commission_nail/static/src/js/tip_popup.js',
            'pos_commission_nail/static/src/xml/order_summary.xml',
            'pos_commission_nail/static/src/xml/orderline_technician.xml',
            'pos_commission_nail/static/src/xml/technician_popup.xml',
            'pos_commission_nail/static/src/xml/tip_popup.xml',
            'pos_commission_nail/static/src/xml/payment_screen.xml',
            'pos_commission_nail/static/src/xml/pos_receipt.xml',
            'pos_commission_nail/static/src/css/pos_commission.css',
        ],
        'point_of_sale.customer_display_assets': [
            'pos_commission_nail/static/src/customer_display/tip_buttons.js',
            'pos_commission_nail/static/src/customer_display/customer_display.js',
            'pos_commission_nail/static/src/customer_display/tip_buttons.xml',
            'pos_commission_nail/static/src/customer_display/customer_display.xml',
        ],
    },
    'installable': True,
    'application': True,
    'auto_install': False,
    'post_init_hook': 'post_init_hook',
}
