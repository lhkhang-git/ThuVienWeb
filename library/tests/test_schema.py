"""Kiểm thử lược đồ 13 bảng chính xác (không thêm cột) và các ràng buộc CSDL (DA1 1.4.2)."""
from datetime import timedelta
from decimal import Decimal

from django.db import IntegrityError, connection, transaction
from django.db.models import ProtectedError
from django.test import TestCase
from django.utils import timezone

from library.constants import (
    KetQuaKiemKe,
    LoaiDocGia,
    LoaiKiemKe,
    LoaiTaiKhoan,
    LoaiViPham,
    TrangThaiBienBan,
    TrangThaiDangKyThongBao,
    TrangThaiDatGiu,
    TrangThaiLuuHanh,
    TrangThaiMuon,
    TrangThaiTaiKhoan,
    VaiTroNhanVien,
)
from library.models import (
    BanSao,
    BienBanKiemKe,
    ChiTietKiemKe,
    DangKyThongBao,
    DatGiu,
    DauTaiLieu,
    DocGia,
    LichSuMuonTra,
    NguoiDung,
    NhanVien,
    ViPham,
)


EXPECTED_TABLES = {
    "NGUOI_DUNG": [
        "ma_nguoi_dung",
        "loai_tai_khoan",
        "ten_dang_nhap",
        "mat_khau_bam",
        "ho_ten",
        "so_dien_thoai",
        "trang_thai_tai_khoan",
        "ngay_tao",
        "dang_nhap_gan_nhat",
    ],
    "DOC_GIA": [
        "ma_nguoi_dung",
        "ma_so_sv_gv",
        "loai_doc_gia",
        "khoa_don_vi",
        "diem_uy_tin",
        "ngay_dat_lai_diem",
        "ly_do_khoa",
    ],
    "NHAN_VIEN": [
        "ma_nguoi_dung",
        "vai_tro",
        "ngay_gan_vai_tro",
    ],
    "DAU_TAI_LIEU": [
        "ma_dau_tai_lieu",
        "ten_tai_lieu",
        "tac_gia",
        "the_loai",
        "nha_xuat_ban",
        "nam_xuat_ban",
        "isbn",
        "so_trang",
        "kich_thuoc",
        "gia_tai_lieu",
        "mo_ta",
        "trang_thai_luu_hanh",
    ],
    "BAN_SAO": [
        "ma_ban_sao",
        "ma_dau_tai_lieu",
        "vi_tri_luu_tru",
        "ngay_nhap",
        "trang_thai",
        "ghi_chu",
        "ly_do_thu_hoi",
        "ngay_thu_hoi",
        "cap_nhat_luc",
    ],
    "DAT_GIU": [
        "ma_dat_giu",
        "ma_doc_gia",
        "ma_dau_tai_lieu",
        "ma_ban_sao",
        "thoi_diem_dat",
        "han_den_lay",
        "trang_thai",
        "ly_do_huy",
    ],
    "LICH_SU_MUON_TRA": [
        "ma_lich_su",
        "ma_dat_giu",
        "ma_doc_gia",
        "ma_ban_sao",
        "ma_nhan_vien_giao",
        "ma_nhan_vien_nhan_tra",
        "ngay_muon",
        "han_tra",
        "ngay_tra_thuc_te",
        "trang_thai",
        "da_gia_han",
        "so_ngay_gia_han",
        "ly_do_gia_han",
    ],
    "VI_PHAM": [
        "ma_vi_pham",
        "ma_lich_su",
        "ma_nhan_vien",
        "loai_vi_pham",
        "so_ngay_tre",
        "so_diem_tru",
        "ngay_ghi_nhan",
        "mo_ta",
    ],
    "BOI_THUONG": [
        "ma_boi_thuong",
        "ma_vi_pham",
        "hinh_thuc",
        "so_tien",
        "trang_thai",
        "ngay_xac_nhan",
        "ma_nhan_vien_xac_nhan",
    ],
    "THONG_BAO": [
        "ma_thong_bao",
        "ma_doc_gia",
        "tieu_de",
        "noi_dung",
        "loai_thong_bao",
        "thoi_gian_gui",
        "trang_thai",
    ],
    "DANG_KY_THONG_BAO": [
        "ma_dang_ky",
        "ma_doc_gia",
        "ma_dau_tai_lieu",
        "ngay_dang_ky",
        "trang_thai",
    ],
    "BIEN_BAN_KIEM_KE": [
        "ma_bien_ban",
        "ma_nhan_vien",
        "loai_kiem_ke",
        "pham_vi",
        "ngay_kiem_ke",
        "tong_so_kiem",
        "so_khop",
        "so_that_lac",
        "so_sai_lech",
        "trang_thai",
    ],
    "CHI_TIET_KIEM_KE": [
        "ma_bien_ban",
        "ma_ban_sao",
        "ket_qua",
        "ghi_chu",
    ],
}


class SchemaExactnessTests(TestCase):
    def test_exact_13_tables_and_columns(self):
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name;"
            )
            all_tables = {row[0] for row in cursor.fetchall()}

            for auth_table in ("auth_user", "auth_group", "django_admin_log", "django_content_type"):
                self.assertNotIn(auth_table, all_tables)

            for table_name, expected_cols in EXPECTED_TABLES.items():
                self.assertIn(table_name, all_tables)
                cursor.execute(f'PRAGMA table_info("{table_name}");')
                actual_cols = [row[1] for row in cursor.fetchall()]
                self.assertEqual(
                    len(actual_cols),
                    len(expected_cols),
                    f"Số lượng cột của bảng {table_name} lệch so với DA1 1.4.2",
                )
                self.assertEqual(
                    set(actual_cols),
                    set(expected_cols),
                    f"Tập cột của bảng {table_name} lệch so với DA1 1.4.2",
                )

    def test_sqlite_pragmas_enabled(self):
        with connection.cursor() as cursor:
            cursor.execute("PRAGMA foreign_keys;")
            self.assertEqual(cursor.fetchone()[0], 1)

    def test_rb01_same_username_across_portals_only(self):
        u_reader = NguoiDung(
            loai_tai_khoan=LoaiTaiKhoan.DOC_GIA,
            ten_dang_nhap="GV100",
            ho_ten="Nguyen Van A",
        )
        u_reader.set_password("Secret123")
        u_reader.save()

        u_staff = NguoiDung(
            loai_tai_khoan=LoaiTaiKhoan.NHAN_VIEN,
            ten_dang_nhap="GV100",
            ho_ten="Nguyen Van A",
        )
        u_staff.set_password("Secret456")
        u_staff.save()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                dup = NguoiDung(
                    loai_tai_khoan=LoaiTaiKhoan.DOC_GIA,
                    ten_dang_nhap="GV100",
                    ho_ten="Duplicate",
                )
                dup.set_password("Secret789")
                dup.save()

    def test_rb10_rb15_rb21_and_partial_unique_constraints(self):
        u_r = NguoiDung(
            loai_tai_khoan=LoaiTaiKhoan.DOC_GIA,
            ten_dang_nhap="22110001",
            ho_ten="Tran Thi B",
        )
        u_r.set_password("Password1")
        u_r.save()
        reader = DocGia.objects.create(
            nguoi_dung=u_r,
            ma_so_sv_gv="22110001",
            loai_doc_gia=LoaiDocGia.SINH_VIEN,
            khoa_don_vi="CNTT",
        )

        u_s = NguoiDung(
            loai_tai_khoan=LoaiTaiKhoan.NHAN_VIEN,
            ten_dang_nhap="NV001",
            ho_ten="Thu Thu 1",
        )
        u_s.set_password("Password1")
        u_s.save()
        staff = NhanVien.objects.create(
            nguoi_dung=u_s,
            vai_tro=VaiTroNhanVien.THU_THU,
        )

        # RB-10 check constraint
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                DocGia.objects.filter(pk=reader.pk).update(diem_uy_tin=101)

        # RB-21: nhiều đầu sách không có ISBN ("" -> None) vẫn lưu được
        b1 = DauTaiLieu.objects.create(
            ma_dau_tai_lieu="DTL001",
            ten_tai_lieu="Cấu trúc dữ liệu",
            tac_gia="Nguyễn Văn X",
            the_loai="CNTT",
            nha_xuat_ban="NXB ĐHQG",
            nam_xuat_ban=2024,
            isbn="",
            gia_tai_lieu=Decimal("120000"),
            trang_thai_luu_hanh=TrangThaiLuuHanh.DANG_LUU_HANH,
        )
        b2 = DauTaiLieu.objects.create(
            ma_dau_tai_lieu="DTL002",
            ten_tai_lieu="Giải thuật",
            tac_gia="Lê Thị Y",
            the_loai="CNTT",
            nha_xuat_ban="NXB ĐHQG",
            nam_xuat_ban=2023,
            isbn="  ",
            gia_tai_lieu=Decimal("150000"),
        )
        self.assertIsNone(b1.isbn)
        self.assertIsNone(b2.isbn)

        # Duplicate non-empty ISBN fails
        DauTaiLieu.objects.filter(pk=b1.pk).update(isbn="978-604-0001")
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                DauTaiLieu.objects.create(
                    ma_dau_tai_lieu="DTL003",
                    ten_tai_lieu="Trùng ISBN",
                    tac_gia="Z",
                    the_loai="CNTT",
                    nha_xuat_ban="NXB",
                    nam_xuat_ban=2024,
                    isbn="978-604-0001",
                    gia_tai_lieu=Decimal("90000"),
                )

        copy1 = BanSao.objects.create(
            ma_ban_sao="BS001",
            dau_tai_lieu=b1,
            vi_tri_luu_tru="Kệ A1",
            ngay_nhap=timezone.localdate(),
        )

        # RB-08 partial unique on DAT_GIU(Chờ lấy)
        now = timezone.now()
        dg1 = DatGiu.objects.create(
            doc_gia=reader,
            dau_tai_lieu=b1,
            ban_sao=copy1,
            han_den_lay=now + timedelta(hours=24),
            trang_thai=TrangThaiDatGiu.CHO_LAY,
        )
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                DatGiu.objects.create(
                    doc_gia=reader,
                    dau_tai_lieu=b1,
                    ban_sao=copy1,
                    han_den_lay=now + timedelta(hours=24),
                    trang_thai=TrangThaiDatGiu.CHO_LAY,
                )

        # Historical canceled holds are allowed on same copy
        dg_cancelled = DatGiu.objects.create(
            doc_gia=reader,
            dau_tai_lieu=b1,
            ban_sao=copy1,
            han_den_lay=now + timedelta(hours=24),
            trang_thai=TrangThaiDatGiu.DA_HUY,
            ly_do_huy="Độc giả hủy",
        )

        # RB-08 partial unique on LICH_SU_MUON_TRA(Đang mượn) + RB-15 extension check
        today = timezone.localdate()
        ls1 = LichSuMuonTra.objects.create(
            dat_giu=dg1,
            doc_gia=reader,
            ban_sao=copy1,
            nhan_vien_giao=staff,
            ngay_muon=today,
            han_tra=today + timedelta(days=7),
            trang_thai=TrangThaiMuon.DANG_MUON,
        )
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                LichSuMuonTra.objects.create(
                    dat_giu=dg_cancelled,
                    doc_gia=reader,
                    ban_sao=copy1,
                    nhan_vien_giao=staff,
                    ngay_muon=today,
                    han_tra=today + timedelta(days=7),
                    trang_thai=TrangThaiMuon.DANG_MUON,
                )
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                LichSuMuonTra.objects.filter(pk=ls1.pk).update(so_ngay_gia_han=16)

        # VI_PHAM so_diem_tru CHECK 1..100
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                ViPham.objects.create(
                    lich_su=ls1,
                    nhan_vien=staff,
                    loai_vi_pham=LoaiViPham.TRA_TRE_HAN,
                    so_ngay_tre=120,
                    so_diem_tru=120,
                )

        # RB-16 partial unique on DANG_KY_THONG_BAO
        DangKyThongBao.objects.create(
            doc_gia=reader,
            dau_tai_lieu=b1,
            trang_thai=TrangThaiDangKyThongBao.DANG_DANG_KY,
        )
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                DangKyThongBao.objects.create(
                    doc_gia=reader,
                    dau_tai_lieu=b1,
                    trang_thai=TrangThaiDangKyThongBao.DANG_DANG_KY,
                )

        # CompositePrimaryKey on CHI_TIET_KIEM_KE
        bb = BienBanKiemKe.objects.create(
            nhan_vien=staff,
            loai_kiem_ke=LoaiKiemKe.DINH_KY,
            pham_vi="Toàn kho",
            tong_so_kiem=1,
            so_khop=1,
            so_that_lac=0,
            so_sai_lech=0,
            trang_thai=TrangThaiBienBan.DANG_KIEM_KE,
        )
        ct = ChiTietKiemKe.objects.create(
            bien_ban=bb,
            ban_sao=copy1,
            ket_qua=KetQuaKiemKe.KHOP,
        )
        self.assertEqual(ct.pk, (bb.pk, copy1.pk))

        # PROTECT blocks physical deletion
        with self.assertRaises(ProtectedError):
            b1.delete()
