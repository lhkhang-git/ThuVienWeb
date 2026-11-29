# Hệ thống Quản lý Thư viện Trường Đại học (Đồ án CS1)

Ứng dụng web quản lý thư viện đại học xây dựng bằng Python/Django và SQLite theo đúng đặc tả trong báo cáo (`13` bảng CSDL nghiệp vụ, `27` ca sử dụng `UC-01..UC-27`, `21` ràng buộc nghiệp vụ `RB-01..RB-21`).

## 1. Công nghệ & Yêu cầu môi trường

- **Python:** đã kiểm chứng trên `Python 3.15.2`
- **Framework:** `Django 6.1.3` (`requirements.txt`: `Django>=5.2,<6.2`)
- **CSDL:** `SQLite 3` (`3.53.4`), bật `WAL`, `foreign_keys = ON`, `busy_timeout = 5000`
- **Giao diện:** `Bootstrap 5.3.3` (CDN), phông `Be Vietnam Pro`, CSS/JS nội bộ (`app.css`, `app.js`) và `24` icon SVG `<symbol>`

## 2. Cấu trúc thư mục bàn giao

```text
ThuVienWeb/
├── config/                     # Cấu hình Django (settings.py, urls.py, wsgi.py, asgi.py)
├── library/                    # Ứng dụng chính
│   ├── models.py               # 13 bảng CSDL khớp Mục 3.6.2 (không thêm cột)
│   ├── constants.py            # Enum trạng thái & bảng phân quyền 4 vai trò
│   ├── auth.py                 # Xác thực 2 cổng, CurrentUserMiddleware, RBAC
│   ├── forms.py, urls.py       # Biểu mẫu & định tuyến URL
│   ├── services/               # Nghiệp vụ: accounts, catalog, circulation, inventory, reports, scheduler
│   ├── views/                  # 6 nhóm view theo phân hệ
│   ├── templates/ & static/    # Giao diện Bootstrap 5 & thanh taskbar dọc
│   ├── management/commands/    # seed_admin, seed_demo và 3 lệnh định kỳ
│   └── tests/                  # 5 tệp kiểm thử tự động (24 ca kiểm thử)
├── docs/
│   ├── wireframes/             # 6 ảnh phác thảo giao diện (Mục 3.7)
│   └── screenshots/            # 7 ảnh chụp màn hình web thực tế (Mục 4.2)
├── manage.py
├── requirements.txt
└── README.md
```

## 3. Hướng dẫn cài đặt và chạy nhanh

Chạy lần lượt các lệnh sau tại thư mục gốc `ThuVienWeb/`:

```powershell
# 1. Cài đặt phụ thuộc
pip install -r requirements.txt

# 2. Khởi tạo 13 bảng nghiệp vụ + bảng session vào db.sqlite3
python manage.py migrate

# 3. Tạo tài khoản Quản trị viên đầu tiên (idempotent)
python manage.py seed_admin

# 4. (Tùy chọn) Nạp tài khoản mẫu & 6 đầu sách / 14 bản sao để test nhanh
python manage.py seed_demo

# 5. Chạy máy chủ phát triển
python manage.py runserver
```

Truy cập trên trình duyệt:
- **Cổng Độc giả:** `http://127.0.0.1:8000/login/`
- **Cổng Nhân viên:** `http://127.0.0.1:8000/staff/login/`

## 4. Tài khoản thử nghiệm (chỉ dùng cho test / demo)

| Vai trò | Cổng đăng nhập | Tên đăng nhập | Mật khẩu | Ghi chú |
|---|---|---|---|---|
| Quản trị viên | `/staff/login/` | `admin` | `Admin@1234` | Tạo bởi `seed_admin` |
| Thủ thư | `/staff/login/` | `thuthu01` | `Test@1234` | Tạo bởi `seed_demo` |
| Quản lý thư viện | `/staff/login/` | `quanly01` | `Test@1234` | Tạo bởi `seed_demo` |
| Độc giả (Sinh viên) | `/login/` | `22110001` | `Test@1234` | Tạo bởi `seed_demo` |
| Độc giả (Sinh viên) | `/login/` | `22110002` | `Test@1234` | Tạo bởi `seed_demo` |
| Độc giả (Giảng viên) | `/login/` | `GV0001` | `Test@1234` | Tạo bởi `seed_demo` |

## 5. Kiểm thử, lệnh định kỳ và biến môi trường

```powershell
# Chạy toàn bộ bộ kiểm thử tự động (24 ca)
python manage.py test library -v 2

# Kiểm tra tính nhất quán giữa models và migrations
python manage.py makemigrations --check --dry-run

# 3 lệnh vận hành định kỳ (dùng với Task Scheduler / cron)
python manage.py cancel_expired_holds      # Hủy đặt giữ Chờ lấy quá 24 giờ
python manage.py send_notifications        # Gửi thông báo nhắc hạn (trước 2 ngày) & quá hạn
python manage.py reset_reputation_points   # Đặt lại điểm uy tín về 100 sau mỗi 3 tháng lịch
```

**Biến môi trường tùy chọn (`config/settings.py`):**
- `DJANGO_SECRET_KEY`: khóa bí mật của Django (nên đặt giá trị riêng khi triển khai thực tế).
- `DJANGO_DEBUG`: mặc định `"1"` khi chạy cục bộ; đặt `"0"` khi triển khai production.
- `DJANGO_DB_PATH`: đường dẫn tùy chỉnh tới tệp SQLite (mặc định `db.sqlite3` tại thư mục gốc).

