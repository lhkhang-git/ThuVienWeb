"""Lệnh quản trị tạo dữ liệu mẫu idempotent gồm tài khoản test và đầu sách mới."""
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.utils import timezone

from library.constants import (
    LoaiDocGia,
    LoaiTaiKhoan,
    TrangThaiBanSao,
    TrangThaiLuuHanh,
    VaiTroNhanVien,
)
from library.models import BanSao, DauTaiLieu, DocGia, NguoiDung
from library.services.accounts import create_reader, create_staff
from library.services.catalog import add_copies, create_title

DEMO_STAFF = (
    {
        "ten_dang_nhap": "thuthu01",
        "ho_ten": "Nguyễn Thị Minh Anh",
        "vai_tro": VaiTroNhanVien.THU_THU,
        "mat_khau_ban_dau": "Test@1234",
        "so_dien_thoai": "0901234561",
    },
    {
        "ten_dang_nhap": "quanly01",
        "ho_ten": "Trần Quốc Bảo",
        "vai_tro": VaiTroNhanVien.QUAN_LY_THU_VIEN,
        "mat_khau_ban_dau": "Test@1234",
        "so_dien_thoai": "0901234562",
    },
)

DEMO_READERS = (
    {
        "ma_so_sv_gv": "22110001",
        "ho_ten": "Lê Hoàng Nam",
        "khoa_don_vi": "Khoa Công nghệ Thông tin",
        "loai_doc_gia": LoaiDocGia.SINH_VIEN,
        "mat_khau_ban_dau": "Test@1234",
        "so_dien_thoai": "0912345671",
    },
    {
        "ma_so_sv_gv": "22110002",
        "ho_ten": "Phạm Thu Hà",
        "khoa_don_vi": "Khoa Kinh tế",
        "loai_doc_gia": LoaiDocGia.SINH_VIEN,
        "mat_khau_ban_dau": "Test@1234",
        "so_dien_thoai": "0912345672",
    },
    {
        "ma_so_sv_gv": "GV0001",
        "ho_ten": "TS. Võ Minh Tuấn",
        "khoa_don_vi": "Khoa Công nghệ Thông tin",
        "loai_doc_gia": LoaiDocGia.GIANG_VIEN,
        "mat_khau_ban_dau": "Test@1234",
        "so_dien_thoai": "0912345673",
    },
)

DEMO_TITLES = (
    {
        "ma_dau_tai_lieu": "CNTT-001",
        "ten_tai_lieu": "Nhập môn Cấu trúc Dữ liệu và Giải thuật",
        "tac_gia": "Nguyễn Trung Trực",
        "the_loai": "Công nghệ thông tin",
        "nha_xuat_ban": "NXB ĐHQG TP.HCM",
        "nam_xuat_ban": 2024,
        "gia_tai_lieu": Decimal("145000"),
        "isbn": "9786047390011",
        "so_trang": 420,
        "kich_thuoc": "16x24 cm",
        "vi_tri_luu_tru": "Kệ A1 - Tầng 2",
        "trang_thai_ban_sao": TrangThaiBanSao.KHA_DUNG,
        "copies": ("CNTT-001-01", "CNTT-001-02", "CNTT-001-03"),
    },
    {
        "ma_dau_tai_lieu": "CNTT-002",
        "ten_tai_lieu": "Hệ quản trị Cơ sở Dữ liệu",
        "tac_gia": "Đỗ Phúc",
        "the_loai": "Công nghệ thông tin",
        "nha_xuat_ban": "NXB Giáo dục",
        "nam_xuat_ban": 2023,
        "gia_tai_lieu": Decimal("160000"),
        "isbn": "9786047390028",
        "so_trang": 380,
        "kich_thuoc": "16x24 cm",
        "vi_tri_luu_tru": "Kệ A1 - Tầng 2",
        "trang_thai_ban_sao": TrangThaiBanSao.KHA_DUNG,
        "copies": ("CNTT-002-01", "CNTT-002-02", "CNTT-002-03"),
    },
    {
        "ma_dau_tai_lieu": "CNTT-003",
        "ten_tai_lieu": "Lập trình Web với Python và Django",
        "tac_gia": "Trần Văn Hưng",
        "the_loai": "Công nghệ thông tin",
        "nha_xuat_ban": "NXB Khoa học & Kỹ thuật",
        "nam_xuat_ban": 2025,
        "gia_tai_lieu": Decimal("185000"),
        "isbn": "9786047390035",
        "so_trang": 456,
        "kich_thuoc": "16x24 cm",
        "vi_tri_luu_tru": "Kệ A2 - Tầng 2",
        "trang_thai_ban_sao": TrangThaiBanSao.KHA_DUNG,
        "copies": ("CNTT-003-01", "CNTT-003-02"),
    },
    {
        "ma_dau_tai_lieu": "KTE-001",
        "ten_tai_lieu": "Nguyên lý Kinh tế học Vi mô",
        "tac_gia": "N. Gregory Mankiw",
        "the_loai": "Kinh tế",
        "nha_xuat_ban": "NXB Hồng Đức",
        "nam_xuat_ban": 2023,
        "gia_tai_lieu": Decimal("210000"),
        "isbn": "9786047390042",
        "so_trang": 512,
        "kich_thuoc": "16x24 cm",
        "vi_tri_luu_tru": "Kệ B1 - Tầng 2",
        "trang_thai_ban_sao": TrangThaiBanSao.KHA_DUNG,
        "copies": ("KTE-001-01", "KTE-001-02", "KTE-001-03"),
    },
    {
        "ma_dau_tai_lieu": "TOAN-001",
        "ten_tai_lieu": "Giải tích 1 cho Sinh viên Kỹ thuật",
        "tac_gia": "Nguyễn Đình Trí",
        "the_loai": "Toán học",
        "nha_xuat_ban": "NXB Giáo dục",
        "nam_xuat_ban": 2022,
        "gia_tai_lieu": Decimal("125000"),
        "isbn": "9786047390059",
        "so_trang": 340,
        "kich_thuoc": "14.5x20.5 cm",
        "vi_tri_luu_tru": "Kệ C1 - Tầng 1",
        "trang_thai_ban_sao": TrangThaiBanSao.KHA_DUNG,
        "copies": ("TOAN-001-01",),
    },
    {
        "ma_dau_tai_lieu": "TC-001",
        "ten_tai_lieu": "Từ điển Thuật ngữ Tin học Anh – Việt",
        "tac_gia": "Hội Tin học Việt Nam",
        "the_loai": "Tra cứu",
        "nha_xuat_ban": "NXB Bách Khoa",
        "nam_xuat_ban": 2024,
        "gia_tai_lieu": Decimal("290000"),
        "isbn": "9786047390066",
        "so_trang": 680,
        "kich_thuoc": "19x27 cm",
        "vi_tri_luu_tru": "Phòng Đọc - Kệ R1",
        "trang_thai_ban_sao": TrangThaiBanSao.CHI_DOC_TAI_THU_VIEN,
        "copies": ("TC-001-01", "TC-001-02"),
    },
)


class Command(BaseCommand):
    help = "Tạo tài khoản test và các đầu sách mẫu (idempotent, không ghi đè dữ liệu sẵn có)."

    def handle(self, *args, **options):
        today = timezone.localdate()
        staff_created = staff_skipped = 0
        reader_created = reader_skipped = 0
        title_created = title_skipped = 0
        copy_created = copy_skipped = 0

        for spec in DEMO_STAFF:
            if NguoiDung.objects.filter(
                loai_tai_khoan=LoaiTaiKhoan.NHAN_VIEN,
                ten_dang_nhap=spec["ten_dang_nhap"],
            ).exists():
                staff_skipped += 1
            else:
                create_staff(**spec)
                staff_created += 1

        for spec in DEMO_READERS:
            code = spec["ma_so_sv_gv"]
            if (
                NguoiDung.objects.filter(
                    loai_tai_khoan=LoaiTaiKhoan.DOC_GIA,
                    ten_dang_nhap=code,
                ).exists()
                or DocGia.objects.filter(ma_so_sv_gv=code).exists()
            ):
                reader_skipped += 1
            else:
                create_reader(**spec)
                reader_created += 1

        for spec in DEMO_TITLES:
            copy_codes = spec["copies"]
            title = DauTaiLieu.objects.filter(
                ma_dau_tai_lieu=spec["ma_dau_tai_lieu"]
            ).first()
            if title is None:
                if DauTaiLieu.objects.filter(isbn=spec["isbn"]).exists():
                    title_skipped += 1
                    copy_skipped += len(copy_codes)
                    continue
                title = create_title(
                    ma_dau_tai_lieu=spec["ma_dau_tai_lieu"],
                    ten_tai_lieu=spec["ten_tai_lieu"],
                    tac_gia=spec["tac_gia"],
                    the_loai=spec["the_loai"],
                    nha_xuat_ban=spec["nha_xuat_ban"],
                    nam_xuat_ban=spec["nam_xuat_ban"],
                    gia_tai_lieu=spec["gia_tai_lieu"],
                    isbn=spec["isbn"],
                    so_trang=spec["so_trang"],
                    kich_thuoc=spec["kich_thuoc"],
                )
                title_created += 1
            else:
                title_skipped += 1

            existing_codes = set(
                BanSao.objects.filter(ma_ban_sao__in=copy_codes).values_list(
                    "ma_ban_sao", flat=True
                )
            )
            missing_codes = [c for c in copy_codes if c not in existing_codes]
            copy_skipped += len(copy_codes) - len(missing_codes)

            if not missing_codes:
                continue
            if title.trang_thai_luu_hanh != TrangThaiLuuHanh.DANG_LUU_HANH:
                copy_skipped += len(missing_codes)
                continue

            add_copies(
                title,
                raw_codes=",".join(missing_codes),
                vi_tri_luu_tru=spec["vi_tri_luu_tru"],
                ngay_nhap=today,
                trang_thai=spec["trang_thai_ban_sao"],
            )
            copy_created += len(missing_codes)

        self.stdout.write(
            self.style.SUCCESS(
                f"Hoàn tất seed_demo — Nhân viên: +{staff_created} (bỏ qua {staff_skipped}) | "
                f"Độc giả: +{reader_created} (bỏ qua {reader_skipped}) | "
                f"Đầu sách: +{title_created} (bỏ qua {title_skipped}) | "
                f"Bản sao: +{copy_created} (bỏ qua {copy_skipped})."
            )
        )
