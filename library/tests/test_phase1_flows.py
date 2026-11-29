"""Kiểm thử toàn bộ luồng Giai đoạn 1: seed_admin, UC-01..UC-05, UC-23, UC-24, RBAC."""
from datetime import timedelta
from decimal import Decimal
from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from library.constants import (
    HinhThucBoiThuong,
    LoaiDocGia,
    LoaiTaiKhoan,
    LoaiThongBao,
    LoaiViPham,
    TrangThaiBanSao,
    TrangThaiBoiThuong,
    TrangThaiDatGiu,
    TrangThaiMuon,
    TrangThaiTaiKhoan,
    VaiTroNhanVien,
)
from library.models import (
    BanSao,
    BoiThuong,
    DatGiu,
    DauTaiLieu,
    DocGia,
    LichSuMuonTra,
    NguoiDung,
    NhanVien,
    ThongBao,
    ViPham,
)
from library.services.accounts import (
    BusinessRuleError,
    create_reader,
    create_staff,
    lock_reader,
    unlock_reader,
)


class Phase1FlowsTests(TestCase):
    def setUp(self):
        self.admin_staff = create_staff(
            ten_dang_nhap="admin",
            ho_ten="Quản trị viên",
            vai_tro=VaiTroNhanVien.QUAN_TRI_VIEN,
            mat_khau_ban_dau="Admin@1234",
        )
        self.librarian_staff = create_staff(
            ten_dang_nhap="TT001",
            ho_ten="Thủ thư Lan",
            vai_tro=VaiTroNhanVien.THU_THU,
            mat_khau_ban_dau="Staff@1234",
        )
        self.manager_staff = create_staff(
            ten_dang_nhap="QL001",
            ho_ten="Quản lý Hùng",
            vai_tro=VaiTroNhanVien.QUAN_LY_THU_VIEN,
            mat_khau_ban_dau="Staff@1234",
        )
        self.reader = create_reader(
            ma_so_sv_gv="22110099",
            ho_ten="Sinh viên Minh",
            khoa_don_vi="Khoa học Máy tính",
            loai_doc_gia=LoaiDocGia.SINH_VIEN,
            mat_khau_ban_dau="Reader@1234",
        )

    def _login_staff(self, username: str, password: str = "Staff@1234"):
        return self.client.post(
            reverse("staff_login"),
            {"ten_dang_nhap": username, "mat_khau": password},
            follow=True,
        )

    def _login_reader(self, username: str, password: str = "Reader@1234"):
        return self.client.post(
            reverse("reader_login"),
            {"ten_dang_nhap": username, "mat_khau": password},
            follow=True,
        )

    def test_seed_admin_is_idempotent(self):
        out1 = StringIO()
        call_command("seed_admin", username="seedadmin", stdout=out1)
        self.assertTrue(
            NguoiDung.objects.filter(
                loai_tai_khoan=LoaiTaiKhoan.NHAN_VIEN, ten_dang_nhap="seedadmin"
            ).exists()
        )
        out2 = StringIO()
        call_command("seed_admin", username="seedadmin", stdout=out2)
        self.assertIn("đã tồn tại", out2.getvalue())

    def test_uc02_dual_portal_same_username_and_status_checks(self):
        create_staff(
            ten_dang_nhap="GV777",
            ho_ten="Thầy Nam (Nhân viên)",
            vai_tro=VaiTroNhanVien.THU_THU,
            mat_khau_ban_dau="StaffPass1",
        )
        dual_reader = create_reader(
            ma_so_sv_gv="GV777",
            ho_ten="Thầy Nam (Độc giả)",
            khoa_don_vi="CNTT",
            loai_doc_gia=LoaiDocGia.GIANG_VIEN,
            mat_khau_ban_dau="ReaderPass1",
        )

        # Wrong portal credentials rejected with generic error
        resp_wrong = self._login_reader("GV777", "StaffPass1")
        self.assertContains(resp_wrong, "Tên đăng nhập hoặc mật khẩu không đúng")

        # Reader portal signs into reader account
        resp_r = self._login_reader("GV777", "ReaderPass1")
        self.assertContains(resp_r, "Thầy Nam (Độc giả)")
        self.client.post(reverse("logout"))

        # Staff portal signs into staff account
        resp_s = self._login_staff("GV777", "StaffPass1")
        self.assertContains(resp_s, "Thầy Nam (Nhân viên)")
        self.client.post(reverse("logout"))
        resp_login = self.client.get(reverse("reader_login"))
        for resp in (resp_login, resp_r, resp_s):
            for leaked in ("DA1 1.4.2", "Đồ án CS1", "(UC-", "(RB-"):
                self.assertNotContains(resp, leaked)

        # Locked reader still signs in with warning
        lock_reader(dual_reader, ly_do_khoa="Kiểm tra khóa")
        resp_locked = self._login_reader("GV777", "ReaderPass1")
        self.assertContains(resp_locked, "Tài khoản đang bị khóa quyền mượn")
        self.client.post(reverse("logout"))

        # Deactivated user cannot sign in and active session gets flushed immediately
        self._login_staff("TT001")
        resp_ok = self.client.get(reverse("dashboard"))
        self.assertEqual(resp_ok.status_code, 200)

        NguoiDung.objects.filter(pk=self.librarian_staff.pk).update(
            trang_thai_tai_khoan=TrangThaiTaiKhoan.NGUNG_HOAT_DONG
        )
        resp_kicked = self.client.get(reverse("dashboard"))
        self.assertEqual(resp_kicked.status_code, 302)
        self.assertIn("/login/", resp_kicked.url)

        resp_blocked = self._login_staff("TT001", "Staff@1234")
        self.assertContains(resp_blocked, "Ngừng hoạt động")

    def test_uc03_logout_and_expired_session(self):
        # Anonymous POST to logout redirects cleanly (UC-03 E1)
        resp_anon = self.client.post(reverse("logout"))
        self.assertEqual(resp_anon.status_code, 302)
        self.assertEqual(resp_anon.url, reverse("reader_login"))

        self._login_staff("admin", "Admin@1234")
        resp_out = self.client.post(reverse("logout"))
        self.assertEqual(resp_out.status_code, 302)
        self.assertEqual(resp_out.url, reverse("staff_login"))
        self.assertEqual(self.client.get(reverse("dashboard")).status_code, 302)

    def test_uc04_change_password(self):
        self._login_reader("22110099", "Reader@1234")

        # Short password fails
        resp_short = self.client.post(
            reverse("change_password"),
            {
                "mat_khau_hien_tai": "Reader@1234",
                "mat_khau_moi": "123",
                "xac_nhan_mat_khau": "123",
            },
        )
        self.assertEqual(resp_short.status_code, 200)
        self.assertContains(resp_short, "ít nhất 8 ký tự")

        # Wrong current password fails
        resp_bad = self.client.post(
            reverse("change_password"),
            {
                "mat_khau_hien_tai": "WrongPass!",
                "mat_khau_moi": "NewPass@123",
                "xac_nhan_mat_khau": "NewPass@123",
            },
            follow=True,
        )
        self.assertContains(resp_bad, "Mật khẩu hiện tại không đúng")

        # Valid change invalidates old password
        resp_good = self.client.post(
            reverse("change_password"),
            {
                "mat_khau_hien_tai": "Reader@1234",
                "mat_khau_moi": "NewPass@123",
                "xac_nhan_mat_khau": "NewPass@123",
            },
            follow=True,
        )
        self.assertContains(resp_good, "Đổi mật khẩu thành công")
        self.client.post(reverse("logout"))

        self.assertContains(
            self._login_reader("22110099", "Reader@1234"),
            "Tên đăng nhập hoặc mật khẩu không đúng",
        )
        self.assertContains(
            self._login_reader("22110099", "NewPass@123"),
            "Đăng nhập thành công",
        )

    def test_uc01_uc05_rbac_and_lock_unlock_rules_rb12_rb14(self):
        # Reader and Library Manager get 403 on reader management
        self._login_reader("22110099")
        self.assertEqual(self.client.get(reverse("reader_list")).status_code, 403)
        self.client.post(reverse("logout"))

        self._login_staff("QL001")
        self.assertEqual(self.client.get(reverse("reader_list")).status_code, 403)
        self.client.post(reverse("logout"))

        # Librarian creates a reader via HTTP view
        self._login_staff("TT001")
        resp_create = self.client.post(
            reverse("reader_create"),
            {
                "ma_so_sv_gv": "22110055",
                "ho_ten": "Lê Văn Bình",
                "loai_doc_gia": LoaiDocGia.SINH_VIEN,
                "khoa_don_vi": "Toán - Tin",
                "so_dien_thoai": "0901234567",
                "mat_khau_ban_dau": "Pass@2026",
            },
            follow=True,
        )
        self.assertContains(resp_create, "Tạo tài khoản độc giả")
        new_reader = DocGia.objects.get(ma_so_sv_gv="22110055")
        self.assertEqual(new_reader.diem_uy_tin, 100)

        # Update reader profile
        resp_upd = self.client.post(
            reverse("reader_update", args=[new_reader.pk]),
            {
                "ho_ten": "Lê Văn Bình (Đã sửa)",
                "loai_doc_gia": LoaiDocGia.GIANG_VIEN,
                "khoa_don_vi": "CNTT",
                "so_dien_thoai": "",
            },
            follow=True,
        )
        self.assertContains(resp_upd, "Cập nhật hồ sơ độc giả thành công")

        # Lock reader via view + verify notification created
        self.client.post(
            reverse("reader_lock", args=[new_reader.pk]),
            {"ly_do_khoa": "Quá hạn chưa xử lý"},
            follow=True,
        )
        new_reader.refresh_from_db()
        self.assertEqual(
            new_reader.nguoi_dung.trang_thai_tai_khoan,
            TrangThaiTaiKhoan.KHOA_QUYEN_MUON,
        )
        self.assertTrue(
            ThongBao.objects.filter(
                doc_gia=new_reader, loai_thong_bao=LoaiThongBao.KHOA_MO_KHOA
            ).exists()
        )

        # RB-12: score == 0 blocks unlock
        DocGia.objects.filter(pk=new_reader.pk).update(diem_uy_tin=0)
        resp_rb12 = self.client.post(
            reverse("reader_unlock", args=[new_reader.pk]),
            follow=True,
        )
        self.assertContains(resp_rb12, "điểm uy tín bằng 0")
        new_reader.refresh_from_db()
        self.assertEqual(
            new_reader.nguoi_dung.trang_thai_tai_khoan,
            TrangThaiTaiKhoan.KHOA_QUYEN_MUON,
        )

        # RB-14: unpaid compensation blocks unlock even when score > 0
        DocGia.objects.filter(pk=new_reader.pk).update(diem_uy_tin=50)
        book = DauTaiLieu.objects.create(
            ma_dau_tai_lieu="DTL100",
            ten_tai_lieu="Lập trình Python",
            tac_gia="A",
            the_loai="CNTT",
            nha_xuat_ban="NXB",
            nam_xuat_ban=2025,
            gia_tai_lieu=Decimal("100000"),
        )
        copy = BanSao.objects.create(
            ma_ban_sao="BS100",
            dau_tai_lieu=book,
            vi_tri_luu_tru="Kệ B2",
            ngay_nhap=timezone.localdate(),
        )
        dg = DatGiu.objects.create(
            doc_gia=new_reader,
            dau_tai_lieu=book,
            ban_sao=copy,
            han_den_lay=timezone.now() + timedelta(hours=24),
            trang_thai=TrangThaiDatGiu.DA_GIAO,
        )
        ls = LichSuMuonTra.objects.create(
            dat_giu=dg,
            doc_gia=new_reader,
            ban_sao=copy,
            nhan_vien_giao=self.librarian_staff,
            nhan_vien_nhan_tra=self.librarian_staff,
            ngay_muon=timezone.localdate(),
            han_tra=timezone.localdate(),
            ngay_tra_thuc_te=timezone.localdate(),
            trang_thai=TrangThaiMuon.DA_TRA,
        )
        vp = ViPham.objects.create(
            lich_su=ls,
            nhan_vien=self.librarian_staff,
            loai_vi_pham=LoaiViPham.MAT_HOAC_HU_HONG_NANG,
            so_diem_tru=50,
        )
        comp = BoiThuong.objects.create(
            vi_pham=vp,
            hinh_thuc=HinhThucBoiThuong.BANG_TIEN,
            so_tien=Decimal("120000"),
            trang_thai=TrangThaiBoiThuong.CHUA_HOAN_TAT,
        )

        resp_rb14 = self.client.post(
            reverse("reader_unlock", args=[new_reader.pk]),
            follow=True,
        )
        self.assertContains(resp_rb14, "nghĩa vụ bồi thường chưa hoàn tất")

        # Complete compensation -> unlock succeeds
        comp.trang_thai = TrangThaiBoiThuong.DA_HOAN_TAT
        comp.ngay_xac_nhan = timezone.now()
        comp.nhan_vien_xac_nhan = self.librarian_staff
        comp.save()

        new_reader.refresh_from_db()
        unlock_reader(new_reader)
        new_reader.refresh_from_db()
        self.assertEqual(
            new_reader.nguoi_dung.trang_thai_tai_khoan,
            TrangThaiTaiKhoan.DANG_HOAT_DONG,
        )
        self.assertIsNone(new_reader.ly_do_khoa)

        # Reset reader password via view
        self.client.post(
            reverse("reader_reset_password", args=[new_reader.pk]),
            {"mat_khau_moi": "ResetPass@9"},
            follow=True,
        )
        self.client.post(reverse("logout"))
        self.assertContains(
            self._login_reader("22110055", "ResetPass@9"),
            "Đăng nhập thành công",
        )

    def test_uc23_uc24_staff_management_and_rb18(self):
        # Non-admin staff receives 403 on staff management and role matrix
        self._login_staff("TT001")
        self.assertEqual(self.client.get(reverse("staff_list")).status_code, 403)
        self.assertEqual(self.client.get(reverse("role_matrix")).status_code, 403)
        self.client.post(reverse("logout"))

        # Admin signs in
        self._login_staff("admin", "Admin@1234")

        # UC-24 role matrix & detail permissions render
        resp_matrix = self.client.get(reverse("role_matrix"))
        self.assertEqual(resp_matrix.status_code, 200)
        self.assertContains(resp_matrix, "Quản trị viên")
        self.assertContains(resp_matrix, "Thủ thư")

        # RB-18: cannot self-change role or self-deactivate
        resp_self_role = self.client.post(
            reverse("staff_change_role", args=[self.admin_staff.pk]),
            {"vai_tro": VaiTroNhanVien.THU_THU},
            follow=True,
        )
        self.assertContains(resp_self_role, "không được tự đổi vai trò")

        resp_self_deact = self.client.post(
            reverse("staff_deactivate", args=[self.admin_staff.pk]),
            follow=True,
        )
        self.assertContains(resp_self_deact, "không được tự vô hiệu hóa")

        # Create a 2nd admin via view
        resp_add = self.client.post(
            reverse("staff_create"),
            {
                "ten_dang_nhap": "ADM002",
                "ho_ten": "Admin Phụ",
                "vai_tro": VaiTroNhanVien.QUAN_TRI_VIEN,
                "so_dien_thoai": "",
                "mat_khau_ban_dau": "Admin2@123",
            },
            follow=True,
        )
        self.assertContains(resp_add, "ADM002")
        adm2 = NhanVien.objects.get(nguoi_dung__ten_dang_nhap="ADM002")

        # Since there are 2 active admins, demoting ADM002 works
        self.client.post(
            reverse("staff_change_role", args=[adm2.pk]),
            {"vai_tro": VaiTroNhanVien.THU_THU},
            follow=True,
        )
        adm2.refresh_from_db()
        self.assertEqual(adm2.vai_tro, VaiTroNhanVien.THU_THU)

        # Deactivating TT001 works & reset password fails afterwards
        self.client.post(reverse("staff_deactivate", args=[self.librarian_staff.pk]))
        self.librarian_staff.refresh_from_db()
        self.assertEqual(
            self.librarian_staff.nguoi_dung.trang_thai_tai_khoan,
            TrangThaiTaiKhoan.NGUNG_HOAT_DONG,
        )
        # Deactivated user cannot change role either
        resp_dead_role = self.client.post(
            reverse("staff_change_role", args=[self.librarian_staff.pk]),
            {"vai_tro": VaiTroNhanVien.QUAN_LY_THU_VIEN},
            follow=True,
        )
        self.assertContains(resp_dead_role, "Ngừng hoạt động")

        # RB-18: cannot demote or deactivate the sole remaining active Admin
        from library.services.accounts import change_staff_role, deactivate_staff

        with self.assertRaises(BusinessRuleError):
            change_staff_role(
                adm2.nguoi_dung,
                self.admin_staff,
                vai_tro_moi=VaiTroNhanVien.THU_THU,
            )
        with self.assertRaises(BusinessRuleError):
            deactivate_staff(adm2.nguoi_dung, self.admin_staff)

    def test_seed_demo_is_idempotent(self):
        out1 = StringIO()
        call_command("seed_demo", stdout=out1)
        self.assertIn("Nhân viên: +2", out1.getvalue())
        self.assertIn("Độc giả: +3", out1.getvalue())
        self.assertIn("Đầu sách: +6", out1.getvalue())
        self.assertIn("Bản sao: +14", out1.getvalue())

        staff_tt = NguoiDung.objects.get(
            loai_tai_khoan=LoaiTaiKhoan.NHAN_VIEN, ten_dang_nhap="thuthu01"
        )
        staff_ql = NguoiDung.objects.get(
            loai_tai_khoan=LoaiTaiKhoan.NHAN_VIEN, ten_dang_nhap="quanly01"
        )
        self.assertEqual(staff_tt.nhan_vien.vai_tro, VaiTroNhanVien.THU_THU)
        self.assertEqual(staff_ql.nhan_vien.vai_tro, VaiTroNhanVien.QUAN_LY_THU_VIEN)
        self.assertTrue(staff_tt.check_password("Test@1234"))
        self.assertTrue(staff_ql.check_password("Test@1234"))

        for code in ("22110001", "22110002", "GV0001"):
            reader_user = NguoiDung.objects.get(
                loai_tai_khoan=LoaiTaiKhoan.DOC_GIA, ten_dang_nhap=code
            )
            self.assertTrue(reader_user.check_password("Test@1234"))

        demo_codes = ["CNTT-001", "CNTT-002", "CNTT-003", "KTE-001", "TOAN-001", "TC-001"]
        self.assertEqual(
            DauTaiLieu.objects.filter(ma_dau_tai_lieu__in=demo_codes).count(), 6
        )
        self.assertEqual(
            BanSao.objects.filter(dau_tai_lieu_id__in=demo_codes).count(), 14
        )
        tc_statuses = set(
            BanSao.objects.filter(dau_tai_lieu_id="TC-001").values_list(
                "trang_thai", flat=True
            )
        )
        self.assertEqual(tc_statuses, {TrangThaiBanSao.CHI_DOC_TAI_THU_VIEN})

        # Chạy lại lần 2 không lỗi và không tạo trùng
        out2 = StringIO()
        call_command("seed_demo", stdout=out2)
        self.assertIn("Nhân viên: +0", out2.getvalue())
        self.assertIn("Độc giả: +0", out2.getvalue())
        self.assertIn("Đầu sách: +0", out2.getvalue())
        self.assertIn("Bản sao: +0", out2.getvalue())
        self.assertEqual(
            BanSao.objects.filter(dau_tai_lieu_id__in=demo_codes).count(), 14
        )
