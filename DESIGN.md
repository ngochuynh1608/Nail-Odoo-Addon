# POS Commission Nail - Thiết kế & Tài liệu Kỹ thuật

## 1. Thiết kế Data Model

### 1.1. Extend `hr.employee`

**Mục đích:** Đánh dấu nhân viên là thợ nail và theo dõi commission

**Fields:**
```python
is_technician = fields.Boolean(
    string='Là thợ',
    default=False,
    help='Đánh dấu nhân viên này là thợ nail để hiển thị trong POS'
)

total_commission = fields.Float(
    string='Tổng hoa hồng',
    compute='_compute_commission_totals',
    store=False,
    help='Tổng hoa hồng đã nhận (từ commission records)'
)
```

**Computed Logic:**
- Tính từ `pos.technician.commission` records
- Filter theo date range nếu có context

---

### 1.2. Extend `pos.order.line`

**Mục đích:** Lưu thông tin technician và commission cho mỗi line

**Fields:**
```python
# Technician
technician_id = Many2one('hr.employee', domain=[('is_technician', '=', True)])
technician_name = Char (related='technician_id.name', store=True)

# Tip
tip_amount = Float(default=0.0)

# Commission (computed)
commission_rate = Float(computed, store=True)  # Tỷ lệ (%)
commission_amount = Float(computed, store=True)  # Số tiền
commission_rule_id = Many2one('pos.commission.rule', computed, store=True)
```

**Computed Logic:**

1. **`_compute_commission_rule`**: Tìm rule phù hợp
   - Search rules: `product_id` hoặc `category_id` match
   - Order by `sequence` (nhỏ hơn = ưu tiên cao hơn)
   - Return rule đầu tiên match

2. **`_compute_commission_rate`**: Tính rate từ rule hoặc default
   - Nếu có rule:
     - Check override theo technician
     - Nếu có override → dùng override value
     - Nếu không → dùng rule value
   - Nếu không có rule → 0%

3. **`_compute_commission_amount`**: Tính số tiền commission
   - Base amount = `price_subtotal_incl`
   - Nếu `commission_include_tip = True` → base += `tip_amount`
   - Nếu có rule → dùng `rule.get_commission_value()`
   - Nếu không → `base_amount * (commission_rate / 100)`
   - Apply rounding theo config

---

### 1.3. Extend `pos.config`

**Mục đích:** Cấu hình commission settings

**Fields:**
```python
require_technician = Boolean(
    default=False,
    help='Bắt buộc chọn thợ cho từng dịch vụ nail trước khi thanh toán'
)

commission_include_tip = Boolean(
    default=False,
    help='Nếu bật, commission sẽ được tính trên cả tip'
)

commission_rounding = Selection([
    ('none', 'Không làm tròn'),
    ('round', 'Làm tròn'),
    ('floor', 'Làm tròn xuống'),
    ('ceil', 'Làm tròn lên'),
], default='round')
```

---

### 1.4. Model `pos.commission.rule`

**Mục đích:** Định nghĩa rules tính commission

**Fields:**
```python
name = Char(required=True)
active = Boolean(default=True)
sequence = Integer(default=10)  # Ưu tiên

# Điều kiện
product_id = Many2one('product.product')
category_id = Many2one('product.category')

# Commission
commission_type = Selection([('percent', '%'), ('fixed', 'Cố định')])
value = Float(required=True)

# Override
technician_override_ids = One2many('pos.commission.rule.technician')
```

**Constraints:**
- Phải có ít nhất `product_id` hoặc `category_id`

**Methods:**
- `_match_product(product)`: Check rule match với product
- `get_commission_value(product, technician, base_amount)`: Tính commission

**Logic tìm rule:**
1. Search rules có `product_id` hoặc `category_id` match
2. Order by `sequence` (ASC)
3. Return rule đầu tiên match

---

### 1.5. Model `pos.commission.rule.technician`

**Mục đích:** Override rule cho thợ cụ thể

**Fields:**
```python
rule_id = Many2one('pos.commission.rule', required=True)
technician_id = Many2one('hr.employee', required=True, domain=[('is_technician', '=', True)])
commission_type = Selection([('percent', '%'), ('fixed', 'Cố định')])
value = Float(required=True)
```

**Constraints:**
- Unique `(rule_id, technician_id)`

---

### 1.6. Model `pos.technician.commission`

**Mục đích:** Lưu commission records để báo cáo

**Fields:**
```python
# Relations
order_id = Many2one('pos.order', required=True)
line_id = Many2one('pos.order.line', required=True)
technician_id = Many2one('hr.employee', required=True)
pos_config_id = Many2one('pos.config', related='order_id.config_id', store=True)

# Dates
date = Datetime(related='order_id.date_order', store=True)
date_order = Date(related='order_id.date_order', store=True)

# Product
product_id = Many2one('product.product', related='line_id.product_id', store=True)
product_name = Char(related='line_id.product_id.name', store=True)

# Amounts
base_amount = Float(required=True)  # price_subtotal_incl
tip_amount = Float(default=0.0)
commission_base = Float(computed, store=True)  # base + tip (nếu config bật)
commission_rate = Float  # Tỷ lệ (%)
commission_amount = Float(required=True)  # Số tiền hoa hồng

# Rule
rule_id = Many2one('pos.commission.rule')

# State
state = Selection(related='order_id.state', store=True)
```

**Methods:**
- `create_from_order_line(line, rule_result)`: Tạo record từ order line

**Logic tạo record:**
1. Tính `base_amount = line.price_subtotal_incl`
2. Tính `commission_base` (có thể + tip nếu config bật)
3. Tính `commission_amount` từ `rule_result` hoặc `commission_rate`
4. Apply rounding
5. Xóa record cũ nếu có (tránh duplicate)
6. Create record

---

## 2. Danh sách File

### 2.1. Backend (Python)

```
models/
├── __init__.py
├── hr_employee.py              # Extend hr.employee
├── pos_config.py               # Extend pos.config
├── pos_order.py                # Extend pos.order & pos.order.line
├── pos_session.py               # Load technicians vào POS
├── pos_commission_rule.py      # Model commission rules
└── pos_technician_commission.py # Model commission records
```

### 2.2. Backend (XML Views)

```
views/
├── hr_employee_views.xml
├── pos_config_views.xml
├── pos_commission_rule_views.xml
├── pos_order_views.xml
├── pos_technician_commission_views.xml
└── menu_views.xml
```

### 2.3. Security

```
security/
└── ir.model.access.csv
```

### 2.4. Frontend (JS/OWL)

```
static/src/
├── js/
│   ├── pos_store.js            # POS store patches
│   └── technician_popup.js     # Popup component
├── xml/
│   ├── orderline_technician.xml # Orderline template
│   └── technician_popup.xml     # Popup template
└── css/
    └── pos_commission.css
```

### 2.5. Documentation

```
├── __init__.py
├── __manifest__.py
├── README.md
└── DESIGN.md (this file)
```

---

## 3. Code Chính

### 3.1. Backend - Commission Calculation

**File:** `models/pos_order.py`

```python
@api.depends('price_subtotal_incl', 'tip_amount', 'commission_rate', 
             'commission_rule_id', 'technician_id', 'order_id.config_id')
def _compute_commission_amount(self):
    """Tính commission amount"""
    for line in self:
        if not line.technician_id:
            line.commission_amount = 0.0
            continue
        
        config = line.order_id.config_id
        
        # Tính base amount (có thể bao gồm tip)
        base_amount = line.price_subtotal_incl
        if config.commission_include_tip and line.tip_amount:
            base_amount += line.tip_amount
        
        # Tính commission
        if line.commission_rule_id:
            # Dùng rule
            rule_result = line.commission_rule_id.get_commission_value(
                line.product_id,
                line.technician_id,
                base_amount
            )
            commission_amount = rule_result['amount']
        else:
            # Dùng rate
            commission_amount = base_amount * (line.commission_rate / 100.0)
        
        # Rounding
        if config.commission_rounding == 'round':
            commission_amount = round(commission_amount)
        elif config.commission_rounding == 'floor':
            import math
            commission_amount = math.floor(commission_amount)
        elif config.commission_rounding == 'ceil':
            import math
            commission_amount = math.ceil(commission_amount)
        
        line.commission_amount = commission_amount
```

### 3.2. Backend - Create Commission Records

**File:** `models/pos_order.py`

```python
def _create_commission_records(self):
    """Tạo commission records cho tất cả lines có technician"""
    Commission = self.env['pos.technician.commission']
    
    for order in self:
        for line in order.lines:
            if not line.technician_id:
                continue
            
            # Tìm rule nếu có
            rule_result = None
            if line.commission_rule_id:
                base_amount = line.price_subtotal_incl
                if order.config_id.commission_include_tip and line.tip_amount:
                    base_amount += line.tip_amount
                
                rule_result = line.commission_rule_id.get_commission_value(
                    line.product_id,
                    line.technician_id,
                    base_amount
                )
            
            # Tạo commission record
            Commission.create_from_order_line(line, rule_result)
```

### 3.3. Frontend - Load Technicians

**File:** `models/pos_session.py`

```python
def _pos_ui_models_to_load(self):
    """Load technicians vào POS frontend"""
    result = super()._pos_ui_models_to_load()
    result.append('hr.employee')
    return result

def _loader_params_hr_employee(self):
    """Load chỉ các technician"""
    return {
        'search_params': {
            'domain': [('is_technician', '=', True)],
            'fields': ['id', 'name', 'barcode'],
        },
    }
```

### 3.4. Frontend - Validate Before Payment

**File:** `static/src/js/pos_store.js`

```javascript
async validateOrder(isForceValidate) {
    if (!this.requireTechnician) {
        return await super.validateOrder(...arguments);
    }

    const order = this.get_order();
    if (!order) {
        return await super.validateOrder(...arguments);
    }

    // Kiểm tra lines thiếu technician
    const linesWithoutTech = order.get_orderlines().filter(line => {
        return this._is_service_product(line.product) && !line.technician_id;
    });

    if (linesWithoutTech.length > 0) {
        const productNames = linesWithoutTech.map(line => line.product.display_name).join(', ');
        await this.popup.add("ErrorPopup", {
            title: 'Thiếu thợ',
            body: `Vui lòng chọn thợ cho các dịch vụ sau:\n${productNames}`,
        });
        return false;
    }

    return await super.validateOrder(...arguments);
}
```

---

## 4. Hướng dẫn Cài đặt & Test

Xem file `README.md` để biết chi tiết.

### Tóm tắt:

1. **Cài đặt:**
   - Copy module vào `custom_addons`
   - Upgrade module list
   - Install "POS Commission Nail"

2. **Cấu hình:**
   - Tạo thợ: Employees → Đánh dấu "Là thợ"
   - Cấu hình POS: Commission Settings
   - Tạo rules: Commission Rules

3. **Test:**
   - Test Scenario 1: Chọn thợ → Add dịch vụ → Pay → Commission đúng
   - Test Scenario 2: Line 1 thợ A, Line 2 thợ B → Commission tách đúng
   - Test Scenario 3: Thiếu thợ (require=true) → Không cho pay
   - Test Scenario 4: Tip include/exclude → Commission thay đổi đúng
   - Test Scenario 5: Override theo technician
   - Test Scenario 6: Rule theo category

---

## 5. Luồng Nghiệp vụ

### 5.1. Chọn thợ (B1)

1. User click nút "Chọn Thợ" trong POS
2. Popup hiện danh sách technicians
3. User chọn thợ → Set `order.default_technician_id`
4. Tự động gán cho các line service mới

### 5.2. Chọn dịch vụ (B2)

1. User add product (type = service)
2. Nếu `order.default_technician_id` → Auto assign
3. Nếu không và `require_technician = True` → Popup bắt chọn
4. User có thể override thợ cho từng line

### 5.3. Thanh toán (B3)

1. User click Payment
2. Frontend validate: Check `require_technician`
3. Nếu thiếu → Warning popup
4. Nếu OK → Payment
5. Backend: `action_pos_order_paid()`
   - Validate technician required
   - Create commission records

### 5.4. Tính commission (B4)

1. Sau payment thành công
2. Backend: `_create_commission_records()`
3. Với mỗi line có technician:
   - Tìm rule (product → category)
   - Tính commission (rule hoặc rate)
   - Apply rounding
   - Create `pos.technician.commission` record

---

## 6. Yêu cầu Kỹ thuật

✅ **Không sửa core:** Chỉ extend models  
✅ **Extension đúng chuẩn:** Dùng `_inherit`  
✅ **Odoo 18 compatible:** Dùng OWL cho frontend  
✅ **Security:** Có `ir.model.access.csv`  
✅ **Views:** Tree, Form, Search, Pivot, Graph  
✅ **Frontend:** Patch POS models, không sửa core  

---

## 7. Migration Notes

### Từ v16/v17 lên v18:

- Frontend: Chuyển từ legacy JS sang OWL
- Models: Không thay đổi (tương thích)
- Views: Cập nhật XML syntax nếu cần

---

**Version:** 18.0.1.0.0  
**Last Updated:** 2026-01-23
