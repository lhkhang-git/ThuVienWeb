"""Danh mục giá trị enum (Bảng 3.6.2.14), hằng số nghiệp vụ và bảng quyền hạn vai trò."""
from django.db import models


class LoaiTaiKhoan(models.TextChoices):
    DOC_GIA = "Độc giả", "Độc giả"
    NHAN_VIEN = "Nhân viên", "Nhân viên"


class TrangThaiTaiKhoan(models.TextChoices):
    DANG_HOAT_DONG = "Đang hoạt động", "Đang hoạt động"
    KHOA_QUYEN_MUON = "Khóa quyền mượn", "Khóa quyền mượn"
    NGUNG_HOAT_DONG = "Ngừng hoạt động", "Ngừng hoạt động"


class LoaiDocGia(models.TextChoices):
    SINH_VIEN = "Sinh viên", "Sinh viên"
    GIANG_VIEN = "Giảng viên", "Giảng viên"


class VaiTroNhanVien(models.TextChoices):
    THU_THU = "Thủ thư", "Thủ thư"
    QUAN_LY_THU_VIEN = "Quản lý thư viện", "Quản lý thư viện"
    QUAN_TRI_VIEN = "Quản trị viên", "Quản trị viên"


class TrangThaiLuuHanh(models.TextChoices):
    DANG_LUU_HANH = "Đang lưu hành", "Đang lưu hành"
    NGUNG_LUU_HANH = "Ngừng lưu hành", "Ngừng lưu hành"


class TrangThaiBanSao(models.TextChoices):
    KHA_DUNG = "Khả dụng", "Khả dụng"
    CHO_LAY = "Chờ lấy", "Chờ lấy"
    DANG_MUON = "Đang mượn", "Đang mượn"
    TAM_NGUNG = "Tạm ngưng phục vụ", "Tạm ngưng phục vụ"
    THAT_LAC = "Thất lạc", "Thất lạc"
    DA_THU_HOI = "Đã thu hồi", "Đã thu hồi"
    CHI_DOC_TAI_THU_VIEN = "Chỉ đọc tại thư viện", "Chỉ đọc tại thư viện"


class TrangThaiDatGiu(models.TextChoices):
    CHO_LAY = "Chờ lấy", "Chờ lấy"
    DA_GIAO = "Đã giao", "Đã giao"
    DA_HUY = "Đã hủy", "Đã hủy"


class TrangThaiMuon(models.TextChoices):
    DANG_MUON = "Đang mượn", "Đang mượn"
    DA_TRA = "Đã trả", "Đã trả"


class LoaiViPham(models.TextChoices):
    TRA_TRE_HAN = "Trả trễ hạn", "Trả trễ hạn"
    HU_HONG_NHE = "Hư hỏng nhẹ", "Hư hỏng nhẹ"
    HU_HONG_TRUNG_BINH = "Hư hỏng trung bình", "Hư hỏng trung bình"
    MAT_HOAC_HU_HONG_NANG = (
        "Mất hoặc hư hỏng không thể sử dụng",
        "Mất hoặc hư hỏng không thể sử dụng",
    )


class HinhThucBoiThuong(models.TextChoices):
    BANG_TIEN = "Bằng tiền", "Bằng tiền"
    BANG_TAI_LIEU = "Bằng tài liệu thay thế", "Bằng tài liệu thay thế"


class TrangThaiBoiThuong(models.TextChoices):
    CHUA_HOAN_TAT = "Chưa hoàn tất", "Chưa hoàn tất"
    DA_HOAN_TAT = "Đã hoàn tất", "Đã hoàn tất"


class LoaiThongBao(models.TextChoices):
    NHAC_HAN_TRA = "Nhắc hạn trả", "Nhắc hạn trả"
    QUA_HAN = "Quá hạn", "Quá hạn"
    TAI_LIEU_KHA_DUNG = "Tài liệu khả dụng trở lại", "Tài liệu khả dụng trở lại"
    KET_QUA_GIA_HAN = "Kết quả gia hạn", "Kết quả gia hạn"
    KHOA_MO_KHOA = "Khóa hoặc mở khóa quyền mượn", "Khóa hoặc mở khóa quyền mượn"


class TrangThaiThongBao(models.TextChoices):
    CHUA_DOC = "Chưa đọc", "Chưa đọc"
    DA_DOC = "Đã đọc", "Đã đọc"


class TrangThaiDangKyThongBao(models.TextChoices):
    DANG_DANG_KY = "Đang đăng ký", "Đang đăng ký"
    DA_HUY = "Đã hủy", "Đã hủy"
    DA_MUON = "Đã mượn", "Đã mượn"


class LoaiKiemKe(models.TextChoices):
    DINH_KY = "Định kỳ", "Định kỳ"
    DOT_XUAT = "Đột xuất", "Đột xuất"


class TrangThaiBienBan(models.TextChoices):
    DANG_KIEM_KE = "Đang kiểm kê", "Đang kiểm kê"
    DA_LAP_BIEN_BAN = "Đã lập biên bản", "Đã lập biên bản"


class KetQuaKiemKe(models.TextChoices):
    KHOP = "Khớp", "Khớp"
    THAT_LAC = "Thất lạc", "Thất lạc"
    SAI_LECH = "Sai lệch tình trạng", "Sai lệch tình trạng"


# Hằng số nghiệp vụ (Bảng 3.6.2.15 và các mặc định kỹ thuật đã chốt từ DA1 1.4.2)
HAN_MUC_SINH_VIEN = 5
HAN_MUC_GIANG_VIEN = 10
HAN_MUON_SINH_VIEN = 7
HAN_MUON_GIANG_VIEN = 14
GIO_GIU_SACH = 24
NHAC_HAN_TRUOC_NGAY = 2
DO_DAI_MAT_KHAU_TOI_THIEU = 8

# Bảng quyền hạn theo vai trò (phục vụ màn hình Phân quyền)
ROLE_PERMISSIONS = [
    {
        "vai_tro": VaiTroNhanVien.QUAN_TRI_VIEN,
        "nhom": "Nhân viên",
        "quyen_han": [
            "Đăng nhập tại cổng nhân viên (/staff/login/) và đổi mật khẩu cá nhân.",
            "Tạo tài khoản nhân viên, đổi vai trò, vô hiệu hóa, cấp lại mật khẩu.",
            "Xem danh sách nhân viên và bảng quyền hạn từng vai trò.",
            "Xem cả bốn loại báo cáo thống kê BC-01..BC-04.",
            "Thực hiện thay toàn bộ nghiệp vụ của Thủ thư và Quản lý thư viện khi cần.",
        ],
        "han_che": [
            "Không tự đổi vai trò hoặc tự vô hiệu hóa tài khoản của chính mình.",
            "Hệ thống luôn phải còn ít nhất một Quản trị viên đang hoạt động.",
            "Không xóa vật lý dữ liệu lịch sử phát sinh.",
            "Không thực hiện các chức năng riêng của Độc giả (đặt giữ, đăng ký thông báo, xem lịch sử mượn cá nhân).",
        ],
    },
    {
        "vai_tro": VaiTroNhanVien.THU_THU,
        "nhom": "Nhân viên",
        "quyen_han": [
            "Đăng nhập tại cổng nhân viên và đổi mật khẩu cá nhân.",
            "Tạo tài khoản độc giả tại quầy, cập nhật hồ sơ, khóa/mở khóa quyền mượn, cấp lại mật khẩu.",
            "Tra cứu tài liệu hỗ trợ độc giả tại quầy.",
            "Xác nhận giao sách đã đặt giữ, tiếp nhận trả sách, duyệt/từ chối gia hạn, xử lý vi phạm và bồi thường.",
        ],
        "han_che": [
            "Không thêm, sửa, ngừng lưu hành đầu tài liệu hoặc thêm, sửa, thu hồi bản sao.",
            "Không kiểm kê kho tài liệu và không xem báo cáo thống kê.",
            "Không quản lý tài khoản nhân viên hay phân quyền.",
            "Không mở khóa quyền mượn khi điểm uy tín bằng 0 hoặc chưa hoàn tất bồi thường.",
        ],
    },
    {
        "vai_tro": VaiTroNhanVien.QUAN_LY_THU_VIEN,
        "nhom": "Nhân viên",
        "quyen_han": [
            "Đăng nhập tại cổng nhân viên và đổi mật khẩu cá nhân.",
            "Thêm, cập nhật, tìm kiếm, ngừng lưu hành đầu tài liệu.",
            "Thêm, cập nhật, tìm kiếm, thu hồi bản sao vật lý.",
            "Lập và xác nhận biên bản kiểm kê tài liệu.",
            "Xem báo cáo Tình trạng tài nguyên (BC-01) và Kết quả kiểm kê (BC-02).",
        ],
        "han_che": [
            "Không giao sách, nhận trả sách, gia hạn hoặc xử lý vi phạm/bồi thường.",
            "Không tạo hoặc quản lý tài khoản độc giả và nhân viên.",
            "Không xem báo cáo mượn – trả/vi phạm (BC-03) và báo cáo tài khoản (BC-04).",
        ],
    },
    {
        "vai_tro": LoaiTaiKhoan.DOC_GIA,
        "nhom": "Độc giả (tham chiếu)",
        "quyen_han": [
            "Đăng nhập tại cổng Độc giả (/login/) bằng MSSV/MSGV và đổi mật khẩu cá nhân.",
            "Tra cứu đầu sách in và số bản sao khả dụng.",
            "Đặt mượn online giữ 24 giờ, đăng ký nhận thông báo có sách, xem lịch sử mượn – trả và điểm uy tín của chính mình.",
        ],
        "han_che": [
            "Không tự đăng ký tài khoản (do Thủ thư cấp tại quầy).",
            "Không xem lịch sử, thông báo hay thông tin của độc giả khác.",
            "Khi bị khóa quyền mượn chỉ được tra cứu và xem thông tin, không đặt mượn.",
            "Không xem mã bản sao, vị trí kệ lưu thông thường, báo cáo thống kê hoặc màn hình quản trị.",
        ],
    },
]
