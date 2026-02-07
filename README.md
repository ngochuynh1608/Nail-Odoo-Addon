# POS Commission Nail - Module Odoo 18

Module quản lý hoa hồng cho thợ nail trong POS (Point of Sale) - Odoo 18.

## 📋 Mục lục

1. [Tổng quan](#tổng-quan)
2. [Thiết kế Data Model](#thiết-kế-data-model)
3. [Danh sách File](#danh-sách-file)
4. [Hướng dẫn Cài đặt](#hướng-dẫn-cài-đặt)
5. [Hướng dẫn Sử dụng](#hướng-dẫn-sử-dụng)
6. [Hướng dẫn Test](#hướng-dẫn-test)
7. [Cấu trúc Code](#cấu-trúc-code)

---

## 📖 Tổng quan

Module này bổ sung tính năng quản lý hoa hồng cho thợ nail trong POS:

- **Gán thợ** cho từng dịch vụ trong order
- **Tính commission** tự động theo rule
- **Hỗ trợ tip** (có thể tính commission trên tip)
- **Báo cáo** commission theo ngày/thợ/sản phẩm

---

## 🗄️ Thiết kế Data Model

### 1. Extend `hr.employee`

**Fields mới:**
- `is_technician` (Boolean): Đánh dấu nhân viên là thợ nail
- `total_commission` (Float, computed): Tổng hoa hồng đã nhận

### 2. Extend `pos.order.line`

**Fields mới:**
- `technician_id` (Many2one → hr.employee): Thợ được gán
- `technician_name` (Char, related): Tên thợ
- `tip_amount` (Float): Tiền tip
- `commission_rate` (Float, computed): Tỷ lệ hoa hồng (%)
- `commission_amount` (Float, computed): Số tiền hoa hồng
- `commission_rule_id` (Many2one → pos.commission.rule): Rule được áp dụng

### 3. Extend `pos.config`

**Fields mới:**
- `require_technician` (Boolean): Bắt buộc chọn thợ trước khi thanh toán
- `commission_include_tip` (Boolean): Tính commission trên tip
- `commission_rounding` (Selection): Cách làm tròn (none/round/floor/ceil)

### 4. Model `pos.commission.rule`

**Fields:**
- `name` (Char): Tên rule
- `active` (Boolean): Kích hoạt
- `sequence` (Integer): Thứ tự ưu tiên
- `product_id` (Many2one → product.product): Áp dụng cho sản phẩm cụ thể
- `category_id` (Many2one → product.category): Áp dụng cho danh mục
- `commission_type` (Selection): percent/fixed
- `value` (Float): Giá trị (% hoặc số tiền)
- `technician_override_ids` (One2many): Override theo từng thợ

**Constraint:** Phải có ít nhất `product_id` hoặc `category_id`

### 5. Model `pos.commission.rule.technician`

**Fields:**
- `rule_id` (Many2one → pos.commission.rule)
- `technician_id` (Many2one → hr.employee)
- `commission_type` (Selection): percent/fixed
- `value` (Float)

**Constraint:** Unique (rule_id, technician_id)

### 6. Model `pos.technician.commission`

**Fields:**
- `order_id` (Many2one → pos.order)
- `line_id` (Many2one → pos.order.line)
- `technician_id` (Many2one → hr.employee)
- `date_order` (Date)
- `product_id` (Many2one → product.product)
- `base_amount` (Float): Số tiền cơ sở
- `tip_amount` (Float): Tip
- `commission_base` (Float, computed): Cơ sở tính commission
- `commission_rate` (Float): Tỷ lệ (%)
- `commission_amount` (Float): Số tiền hoa hồng
- `rule_id` (Many2one → pos.commission.rule)
- `state` (Selection): Trạng thái order

**Mục đích:** Lưu trữ commission records để báo cáo

---

## 📁 Danh sách File

```
pos_commission_nail/
├── __init__.py
├── __manifest__.py
├── README.md
├── models/
│   ├── __init__.py
│   ├── hr_employee.py          # Extend hr.employee
│   ├── pos_config.py            # Extend pos.config
│   ├── pos_order.py             # Extend pos.order & pos.order.line
│   ├── pos_session.py           # Load technicians vào POS
│   ├── pos_commission_rule.py   # Model commission rules
│   └── pos_technician_commission.py  # Model commission records
├── views/
│   ├── hr_employee_views.xml
│   ├── pos_config_views.xml
│   ├── pos_commission_rule_views.xml
│   ├── pos_order_views.xml
│   ├── pos_technician_commission_views.xml
│   └── menu_views.xml
├── security/
│   └── ir.model.access.csv
└── static/
    └── src/
        ├── js/
        │   ├── pos_store.js         # POS frontend logic
        │   └── technician_popup.js # Popup chọn thợ
        ├── xml/
        │   ├── orderline_technician.xml  # UI orderline
        │   └── technician_popup.xml     # Popup template
        └── css/
            └── pos_commission.css
```

---

## 🚀 Hướng dẫn Cài đặt

### Bước 1: Copy module vào custom_addons

Module đã có trong `custom_addons/pos_commission_nail`

### Bước 2: Cập nhật addons path (nếu cần)

Đảm bảo `custom_addons` trong addons path của Odoo.

### Bước 3: Upgrade module list

1. Vào **Apps** menu
2. Bỏ filter "Apps"
3. Tìm "POS Commission Nail"
4. Click **Upgrade** (nếu đã cài) hoặc **Install**

### Bước 4: Cấu hình

#### 4.1. Tạo thợ (Technicians)

1. Vào **Employees** → Chọn nhân viên
2. Đánh dấu **"Là thợ"** (`is_technician = True`)
3. Lưu

#### 4.2. Cấu hình POS

1. Vào **Point of Sale** → **Configuration** → **Point of Sale**
2. Chọn POS config
3. Tab **Commission Settings**:
   - ✅ **Yêu cầu chọn thợ**: Bật nếu muốn bắt buộc chọn thợ
   - ✅ **Tính hoa hồng trên tip**: Bật nếu muốn tính commission trên tip
   - **Cách làm tròn hoa hồng**: Chọn round/floor/ceil/none

#### 4.3. Tạo Commission Rules

1. Vào **Point of Sale** → **Nail Commission** → **Commission Rules**
2. Click **Create**
3. Điền thông tin:
   - **Tên rule**: VD "Manicure 50%"
   - **Sản phẩm** hoặc **Danh mục**: Chọn sản phẩm/danh mục
   - **Loại hoa hồng**: Phần trăm (%) hoặc Cố định
   - **Giá trị**: VD 50 (nếu %)
4. (Optional) Tab **Override theo thợ**: Thêm override cho thợ cụ thể
5. Lưu

---

## 📖 Hướng dẫn Sử dụng

### Trong POS Frontend

#### B1: Chọn thợ mặc định

1. Mở POS session
2. Click nút **"Chọn Thợ"** (màu xanh ở trên)
3. Chọn thợ từ popup
4. Thợ này sẽ tự động gán cho các dịch vụ mới thêm vào

#### B2: Thêm dịch vụ

1. Click sản phẩm dịch vụ (type = service)
2. Nếu order đã có thợ mặc định → tự gán
3. Nếu chưa có và `require_technician = True` → popup bắt chọn thợ

#### B3: Đổi thợ cho line

1. Click nút **"Sửa"** (icon edit) trên orderline
2. Chọn thợ mới từ popup

#### B4: Thanh toán

1. Click **Payment**
2. Nếu `require_technician = True` và có line thiếu thợ → hiện warning
3. Sau khi payment thành công → commission records được tạo tự động

### Trong Backend

#### Xem Commission Reports

1. Vào **Point of Sale** → **Nail Commission** → **Commission Reports**
2. Filter theo:
   - Date range
   - Technician
   - Product
   - POS Config
3. Xem Tree/Pivot/Graph views

---

## 🧪 Hướng dẫn Test

### Test Scenario 1: Chọn thợ → Add dịch vụ → Pay → Commission đúng

**Bước:**
1. Tạo 2 thợ: "Thợ A", "Thợ B" (is_technician = True)
2. Tạo rule: "Manicure 50%" cho sản phẩm "Manicure" (50%)
3. Mở POS session
4. Chọn thợ mặc định = "Thợ A"
5. Add sản phẩm "Manicure" (100,000đ)
6. Verify: Line có technician = "Thợ A"
7. Payment
8. Verify backend:
   - `pos.order.line.commission_amount = 50,000đ`
   - `pos.technician.commission` record được tạo với `commission_amount = 50,000đ`

**Kết quả mong đợi:** ✅ Commission = 50,000đ (50% của 100,000đ)

---

### Test Scenario 2: Line 1 thợ A, Line 2 thợ B → Commission tách đúng

**Bước:**
1. Tạo 2 thợ: "Thợ A", "Thợ B"
2. Tạo rule: "Manicure 50%" cho "Manicure"
3. Mở POS
4. Add "Manicure" (100,000đ) → Gán "Thợ A"
5. Add "Manicure" (100,000đ) → Gán "Thợ B"
6. Payment
7. Verify backend:
   - 2 commission records:
     - Record 1: technician = "Thợ A", commission = 50,000đ
     - Record 2: technician = "Thợ B", commission = 50,000đ

**Kết quả mong đợi:** ✅ 2 records, mỗi thợ 50,000đ

---

### Test Scenario 3: Thiếu thợ (require=true) → Không cho pay

**Bước:**
1. Cấu hình POS: `require_technician = True`
2. Mở POS
3. Add "Manicure" (không chọn thợ)
4. Click Payment
5. Verify: Popup warning "Vui lòng chọn thợ cho các dịch vụ sau: Manicure"

**Kết quả mong đợi:** ✅ Không cho payment, hiện warning

---

### Test Scenario 4: Tip include/exclude → Commission thay đổi đúng

**Bước:**
1. Tạo rule: "Manicure 50%"
2. Test A: `commission_include_tip = False`
   - Add "Manicure" (100,000đ), tip = 10,000đ
   - Payment
   - Verify: commission = 50,000đ (50% của 100,000đ, không tính tip)
3. Test B: `commission_include_tip = True`
   - Add "Manicure" (100,000đ), tip = 10,000đ
   - Payment
   - Verify: commission = 55,000đ (50% của 110,000đ, có tính tip)

**Kết quả mong đợi:** ✅ Commission thay đổi theo config

---

### Test Scenario 5: Override theo technician

**Bước:**
1. Tạo rule: "Manicure 50%"
2. Thêm override: "Thợ A" → 60%
3. Mở POS
4. Add "Manicure" (100,000đ) → Gán "Thợ A"
5. Payment
6. Verify: commission = 60,000đ (60% thay vì 50%)

**Kết quả mong đợi:** ✅ Commission dùng override

---

### Test Scenario 6: Rule theo category

**Bước:**
1. Tạo category "Nail Services"
2. Tạo rule: Category "Nail Services" → 40%
3. Tạo sản phẩm "Pedicure" thuộc category "Nail Services"
4. Mở POS
5. Add "Pedicure" (100,000đ) → Gán thợ
6. Payment
7. Verify: commission = 40,000đ

**Kết quả mong đợi:** ✅ Rule áp dụng theo category

---

## 💻 Cấu trúc Code

### Backend Logic Flow

```
1. POS Order Payment
   ↓
2. action_pos_order_paid()
   ↓
3. _validate_technician_required()  # Check nếu require_technician = True
   ↓
4. _create_commission_records()      # Tạo commission records
   ↓
5. pos.technician.commission.create_from_order_line()
   ↓
6. Tính commission:
   - Tìm rule (product → category)
   - Apply override nếu có
   - Tính amount (percent/fixed)
   - Rounding
   - Tạo record
```

### Frontend Logic Flow

```
1. POS Load
   ↓
2. pos.session._loader_params_hr_employee()  # Load technicians
   ↓
3. User click "Chọn Thợ"
   ↓
4. TechnicianSelectionPopup
   ↓
5. order.set_default_technician()
   ↓
6. User add product (service)
   ↓
7. addProductToCurrentOrder()
   ↓
8. Auto assign default_technician hoặc popup chọn
   ↓
9. User click Payment
   ↓
10. validateOrder()  # Check require_technician
    ↓
11. Sync to backend → Tính commission
```

### Commission Calculation

```python
# Ưu tiên rule:
1. Product rule
2. Category rule
3. Default (0% nếu không có rule)

# Tính commission:
if rule:
    if override_technician:
        use override value
    else:
        use rule value
    if type == 'percent':
        amount = base_amount * (value / 100)
    else:  # fixed
        amount = value
else:
    amount = 0  # Cần rule để tính

# Rounding:
if rounding == 'round':
    amount = round(amount)
elif rounding == 'floor':
    amount = floor(amount)
elif rounding == 'ceil':
    amount = ceil(amount)
```

---

## 🔧 Troubleshooting

### Commission không được tính

- **Kiểm tra:** Order line có `technician_id` không?
- **Kiểm tra:** Có rule phù hợp không? (product hoặc category)
- **Kiểm tra:** Rule có `active = True` không?

### Popup chọn thợ không hiện

- **Kiểm tra:** `pos.session._loader_params_hr_employee()` có load technicians không?
- **Kiểm tra:** Có thợ nào có `is_technician = True` không?

### Validation không chặn payment

- **Kiểm tra:** `pos.config.require_technician = True` chưa?
- **Kiểm tra:** Frontend `validateOrder()` có được gọi không?

---

## 📝 Notes

- Module này **không sửa core**, chỉ extend models
- Tương thích Odoo 18
- Commission được tính ở **backend** (không tin frontend)
- Commission records được tạo **sau khi payment thành công**

---

## 📞 Support

Nếu có vấn đề, kiểm tra:
1. Logs: `odoo.log`
2. Browser console (F12) cho frontend errors
3. Odoo debug mode

---

**Version:** 18.0.1.0.0  
**License:** LGPL-3  
**Author:** Your Company
