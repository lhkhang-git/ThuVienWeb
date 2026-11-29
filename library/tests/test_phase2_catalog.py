"""Kiểm thử Giai đoạn 2: Quản lý đầu tài liệu, bản sao và tra cứu (UC-06, UC-14..UC-21)."""
from datetime import date, timedelta
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from library.constants import (
    LoaiDocGia,
    TrangThaiBanSao,
    TrangThaiLuuHanh,
    VaiTroNhanVien,
)
from library.models import BanSao, DauTaiLieu
from library.services.accounts import (
    BusinessRuleError,
    create_reader,
    create_staff,
    lock_reader,
)
from library.services.catalog import (
    add_copies,
    create_title,
    discontinue_title,
    retire_copy,
    update_copy,
    update_title,
)


class Phase2CatalogTests(TestCase):
    def setUp(self):
        self.admin_staff = create_staff(
            ten_dang_nhap="admin2",
            ho_ten="Admin",
            vai_tro=VaiTroNhanVien.QUAN_TRI_VIEN,
            mat_khau_ban_dau="Admin@1234",
        )
        self.librarian_staff = create_staff(
            ten_dang_nhap="TT002",
            ho_ten="Thủ thư",
            vai_tro=VaiTroNhanVien.THU_THU,
            mat_khau_ban_dau="Staff@1234",
        )
        self.manager_staff = create_staff(
            ten_dang_nhap="QL002",
            ho_ten="Quản lý thư viện",
            vai_tro=VaiTroNhanVien.QUAN_LY_THU_VIEN,
            mat_khau_ban_dau="Staff@1234",
        )
        self.reader = create_reader(
            ma_so_sv_gv="22110111",
            ho_ten="Độc giả Hoa",
            khoa_don_vi="CNTT",
            loai_doc_gia=LoaiDocGia.SINH_VIEN,
            mat_khau_ban_dau="Reader@1234",
        )

    def _login_staff(self, username: str, password: str = "Staff@1234"):
        return self.client.post(
            reverse("staff_login"),
            {"ten_dang_nhap": username, "mat_khau": password},
            follow=True,
        )

    def _login_reader(self, username: str = "22110111", password: str = "Reader@1234"):
        return self.client.post(
            reverse("reader_login"),
            {"ten_dang_nhap": username, "mat_khau": password},
            follow=True,
        )

    def test_phase2_rbac_matrix(self):
        # Reader (including locked) -> /tra-cuu/ OK, /tai-lieu/ & /ban-sao/ 403
        lock_reader(self.reader, ly_do_khoa="Kiểm tra tra cứu khi bị khóa")
        self._login_reader()
        self.assertEqual(self.client.get(reverse("catalog_search")).status_code, 200)
        self.assertEqual(self.client.get(reverse("title_list")).status_code, 403)
        self.assertEqual(self.client.get(reverse("copy_list")).status_code, 403)
        self.client.post(reverse("logout"))

        # Librarian -> /tra-cuu/ OK, /tai-lieu/ & /ban-sao/ 403
        self._login_staff("TT002")
        self.assertEqual(self.client.get(reverse("catalog_search")).status_code, 200)
        self.assertEqual(self.client.get(reverse("title_list")).status_code, 403)
        self.assertEqual(self.client.get(reverse("copy_list")).status_code, 403)
        self.client.post(reverse("logout"))

        # Library Manager -> /tai-lieu/ & /ban-sao/ OK, /tra-cuu/ 403 (theo Bảng 3.2.1 & UC-06)
        self._login_staff("QL002")
        self.assertEqual(self.client.get(reverse("title_list")).status_code, 200)
        self.assertEqual(self.client.get(reverse("copy_list")).status_code, 200)
        self.assertEqual(self.client.get(reverse("catalog_search")).status_code, 403)
        self.client.post(reverse("logout"))

        # Admin -> allowed on both
        self._login_staff("admin2", "Admin@1234")
        self.assertEqual(self.client.get(reverse("catalog_search")).status_code, 200)
        self.assertEqual(self.client.get(reverse("title_list")).status_code, 200)
        self.assertEqual(self.client.get(reverse("copy_list")).status_code, 200)

    def test_uc14_uc15_uc16_uc17_title_lifecycle(self):
        self._login_staff("QL002")

        # UC-14 create 2 titles without ISBN (blank -> None)
        resp = self.client.post(
            reverse("title_create"),
            {
                "ma_dau_tai_lieu": "DTL010",
                "ten_tai_lieu": "Lập trình Web Django",
                "tac_gia": "Nguyễn Văn An",
                "the_loai": "Công nghệ Web",
                "nha_xuat_ban": "NXB Giáo dục",
                "nam_xuat_ban": 2025,
                "gia_tai_lieu": 150000,
                "isbn": "",
                "so_trang": 320,
                "kich_thuoc": "16 x 24 cm",
                "mo_ta": "Giáo trình web",
            },
            follow=True,
        )
        self.assertContains(resp, "Thêm đầu tài liệu")
        t1 = DauTaiLieu.objects.get(pk="DTL010")
        self.assertIsNone(t1.isbn)
        self.assertEqual(t1.trang_thai_luu_hanh, TrangThaiLuuHanh.DANG_LUU_HANH)

        t2 = create_title(
            ma_dau_tai_lieu="DTL011",
            ten_tai_lieu="Cơ sở dữ liệu",
            tac_gia="Trần Bình",
            the_loai="Cơ sở dữ liệu",
            nha_xuat_ban="NXB ĐHQG",
            nam_xuat_ban=2024,
            gia_tai_lieu=110000,
            isbn="978-604-9999",
        )

        # Duplicate PK / duplicate ISBN rejected
        with self.assertRaises(BusinessRuleError):
            create_title(
                ma_dau_tai_lieu="DTL010",
                ten_tai_lieu="Trùng mã",
                tac_gia="A",
                the_loai="A",
                nha_xuat_ban="A",
                nam_xuat_ban=2024,
                gia_tai_lieu=50000,
            )
        with self.assertRaises(BusinessRuleError):
            create_title(
                ma_dau_tai_lieu="DTL012",
                ten_tai_lieu="Trùng ISBN",
                tac_gia="A",
                the_loai="A",
                nha_xuat_ban="A",
                nam_xuat_ban=2024,
                gia_tai_lieu=50000,
                isbn="978-604-9999",
            )

        # UC-15 update fails on duplicate ISBN of t2, succeeds otherwise
        resp_dup_isbn = self.client.post(
            reverse("title_update", args=["DTL010"]),
            {
                "ten_tai_lieu": "Lập trình Web Django",
                "tac_gia": "Nguyễn Văn An",
                "the_loai": "Công nghệ Web",
                "nha_xuat_ban": "NXB Giáo dục",
                "nam_xuat_ban": 2025,
                "gia_tai_lieu": 150000,
                "isbn": "978-604-9999",
            },
            follow=True,
        )
        self.assertContains(resp_dup_isbn, "ISBN đã tồn tại")

        update_title(
            t1,
            ten_tai_lieu="Lập trình Web Django 6",
            tac_gia="Nguyễn Văn An",
            the_loai="Công nghệ Web",
            nha_xuat_ban="NXB Giáo dục",
            nam_xuat_ban=2026,
            gia_tai_lieu=160000,
            isbn="978-604-1111",
        )
        t1.refresh_from_db()
        self.assertEqual(t1.ten_tai_lieu, "Lập trình Web Django 6")
        self.assertEqual(t1.trang_thai_luu_hanh, TrangThaiLuuHanh.DANG_LUU_HANH)

        # UC-16 exact code search + combined criteria
        resp_search = self.client.get(
            reverse("title_list"),
            {"ma": "DTL010", "trang_thai": TrangThaiLuuHanh.DANG_LUU_HANH},
        )
        self.assertContains(resp_search, "Lập trình Web Django 6")
        self.assertNotContains(resp_search, "Cơ sở dữ liệu")

        # UC-17 discontinue blocked if copy is Chờ lấy or Đang mượn
        copy = add_copies(
            t1,
            raw_codes="BS010",
            vi_tri_luu_tru="Kệ C1",
            ngay_nhap=date(2026, 11, 1),
        )[0]
        BanSao.objects.filter(pk=copy.pk).update(trang_thai=TrangThaiBanSao.CHO_LAY)
        resp_hold = self.client.post(
            reverse("title_discontinue", args=[t1.pk]), follow=True
        )
        self.assertContains(resp_hold, "đang chờ độc giả đến lấy")

        BanSao.objects.filter(pk=copy.pk).update(trang_thai=TrangThaiBanSao.DANG_MUON)
        resp_loan = self.client.post(
            reverse("title_discontinue", args=[t1.pk]), follow=True
        )
        self.assertContains(resp_loan, "đang được mượn")

        # Free copy -> discontinue succeeds -> second call rejected
        BanSao.objects.filter(pk=copy.pk).update(trang_thai=TrangThaiBanSao.KHA_DUNG)
        resp_disc = self.client.post(
            reverse("title_discontinue", args=[t1.pk]), follow=True
        )
        self.assertContains(resp_disc, "Ngừng lưu hành")
        t1.refresh_from_db()
        self.assertEqual(t1.trang_thai_luu_hanh, TrangThaiLuuHanh.NGUNG_LUU_HANH)

        with self.assertRaises(BusinessRuleError):
            discontinue_title(t1)

        # Adding copy to discontinued title is blocked (UC-18 E2)
        with self.assertRaises(BusinessRuleError):
            add_copies(
                t1,
                raw_codes="BS011",
                vi_tri_luu_tru="Kệ C1",
                ngay_nhap=date(2026, 11, 1),
            )

    def test_uc18_uc19_uc20_uc21_copies_optimistic_lock_and_retire(self):
        self._login_staff("QL002")
        title = create_title(
            ma_dau_tai_lieu="DTL020",
            ten_tai_lieu="Hệ điều hành",
            tac_gia="Tanenbaum",
            the_loai="Hệ thống",
            nha_xuat_ban="Pearson",
            nam_xuat_ban=2023,
            gia_tai_lieu=200000,
        )

        # UC-18 batch add via HTTP + Chỉ đọc tại thư viện (A4)
        resp_batch = self.client.post(
            reverse("copy_create", args=[title.pk]),
            {
                "ma_ban_sao_list": "BS020\nBS021, BS022",
                "vi_tri_luu_tru": "Kệ D1",
                "ngay_nhap": "2026-11-15",
                "trang_thai": TrangThaiBanSao.KHA_DUNG,
                "ghi_chu": "Bản mới",
            },
            follow=True,
        )
        self.assertContains(resp_batch, "Đã thêm 3 bản sao mới")
        self.assertEqual(title.ban_sao_set.count(), 3)

        # Batch containing 1 duplicate code aborts ENTIRE batch (UC-18 E4)
        resp_dup = self.client.post(
            reverse("copy_create", args=[title.pk]),
            {
                "ma_ban_sao_list": "BS099\nBS021",
                "vi_tri_luu_tru": "Kệ D1",
                "ngay_nhap": "2026-11-15",
                "trang_thai": TrangThaiBanSao.KHA_DUNG,
            },
            follow=True,
        )
        self.assertContains(resp_dup, "Mã bản sao đã tồn tại")
        self.assertFalse(BanSao.objects.filter(pk="BS099").exists())

        reading_copy = add_copies(
            title,
            raw_codes="BS023",
            vi_tri_luu_tru="Phòng đọc 1 - Kệ R1",
            ngay_nhap=date(2026, 11, 15),
            trang_thai=TrangThaiBanSao.CHI_DOC_TAI_THU_VIEN,
        )[0]
        self.assertEqual(reading_copy.trang_thai, TrangThaiBanSao.CHI_DOC_TAI_THU_VIEN)

        # UC-19 manual update + E6 optimistic lock
        copy20 = BanSao.objects.get(pk="BS020")
        stale_ts = copy20.cap_nhat_luc.isoformat()
        copy20_updated = update_copy(
            copy20,
            vi_tri_luu_tru="Kệ D2",
            trang_thai=TrangThaiBanSao.TAM_NGUNG,
            ghi_chu="Bong gáy",
            expected_updated_at=stale_ts,
        )
        self.assertEqual(copy20_updated.trang_thai, TrangThaiBanSao.TAM_NGUNG)

        # Stale timestamp is rejected (UC-19 E6 & UC-21 E5)
        with self.assertRaises(BusinessRuleError):
            update_copy(
                copy20_updated,
                vi_tri_luu_tru="Kệ D3",
                trang_thai=TrangThaiBanSao.KHA_DUNG,
                ghi_chu="",
                expected_updated_at=stale_ts,
            )
        with self.assertRaises(BusinessRuleError):
            retire_copy(
                copy20_updated,
                ly_do_thu_hoi="Hư hỏng",
                expected_updated_at=stale_ts,
            )

        # Reject manual selection of Cho lay / Dang muon / Da thu hoi (UC-19 E4)
        for forbidden in (
            TrangThaiBanSao.CHO_LAY,
            TrangThaiBanSao.DANG_MUON,
            TrangThaiBanSao.DA_THU_HOI,
        ):
            with self.assertRaises(BusinessRuleError):
                update_copy(
                    copy20_updated,
                    vi_tri_luu_tru="Kệ D2",
                    trang_thai=forbidden,
                    ghi_chu="",
                    expected_updated_at=copy20_updated.cap_nhat_luc.isoformat(),
                )

        # UC-19 E5 & UC-21 E4: In-transaction copy allows location/note edit but blocks status change or retire
        BanSao.objects.filter(pk="BS021").update(trang_thai=TrangThaiBanSao.DANG_MUON)
        copy21 = BanSao.objects.get(pk="BS021")
        with self.assertRaises(BusinessRuleError):
            update_copy(
                copy21,
                vi_tri_luu_tru="Kệ D9",
                trang_thai=TrangThaiBanSao.KHA_DUNG,
                ghi_chu="Test",
                expected_updated_at=copy21.cap_nhat_luc.isoformat(),
            )
        with self.assertRaises(BusinessRuleError):
            retire_copy(
                copy21,
                ly_do_thu_hoi="Mất",
                expected_updated_at=copy21.cap_nhat_luc.isoformat(),
            )
        copy21_loc = update_copy(
            copy21,
            vi_tri_luu_tru="Kệ D9",
            trang_thai=None,
            ghi_chu="Chỉnh vị trí khi đang mượn",
            expected_updated_at=copy21.cap_nhat_luc.isoformat(),
        )
        self.assertEqual(copy21_loc.vi_tri_luu_tru, "Kệ D9")
        self.assertEqual(copy21_loc.trang_thai, TrangThaiBanSao.DANG_MUON)

        # UC-21 retire valid copy -> blocks further update or second retire
        resp_retire = self.client.post(
            reverse("copy_retire", args=[copy20_updated.pk]),
            {
                "ly_do_thu_hoi": "Hư hỏng nặng",
                "cap_nhat_luc": copy20_updated.cap_nhat_luc.isoformat(),
            },
            follow=True,
        )
        self.assertContains(resp_retire, "Đã thu hồi bản sao")
        copy20_updated.refresh_from_db()
        self.assertEqual(copy20_updated.trang_thai, TrangThaiBanSao.DA_THU_HOI)
        self.assertEqual(copy20_updated.ly_do_thu_hoi, "Hư hỏng nặng")
        self.assertIsNotNone(copy20_updated.ngay_thu_hoi)

        with self.assertRaises(BusinessRuleError):
            update_copy(
                copy20_updated,
                vi_tri_luu_tru="Kệ D2",
                trang_thai=TrangThaiBanSao.KHA_DUNG,
                ghi_chu="",
                expected_updated_at=copy20_updated.cap_nhat_luc.isoformat(),
            )
        with self.assertRaises(BusinessRuleError):
            retire_copy(
                copy20_updated,
                ly_do_thu_hoi="Thu hồi lại",
                expected_updated_at=copy20_updated.cap_nhat_luc.isoformat(),
            )

        # UC-20 filter & pagination (create 20 more copies -> total 24 -> page 2 exists)
        bulk_codes = "\n".join(f"BSP{i:02d}" for i in range(1, 21))
        add_copies(
            title,
            raw_codes=bulk_codes,
            vi_tri_luu_tru="Kệ Z9",
            ngay_nhap=timezone.localdate(),
        )
        resp_p2 = self.client.get(reverse("copy_list"), {"page": 2})
        self.assertEqual(resp_p2.status_code, 200)
        self.assertContains(resp_p2, "Trang 2 / 2")

        resp_filt = self.client.get(
            reverse("copy_list"),
            {"trang_thai": TrangThaiBanSao.DA_THU_HOI},
        )
        self.assertContains(resp_filt, "BS020")
        self.assertNotContains(resp_filt, "BS022")

    def test_uc06_reader_privacy_vs_staff_visibility(self):
        active = create_title(
            ma_dau_tai_lieu="DTL030",
            ten_tai_lieu="Mạng máy tính",
            tac_gia="Kurose",
            the_loai="Mạng",
            nha_xuat_ban="Pearson",
            nam_xuat_ban=2024,
            gia_tai_lieu=180000,
        )
        add_copies(
            active,
            raw_codes="SECRET_COPY_01",
            vi_tri_luu_tru="Kệ Mật",
            ngay_nhap=timezone.localdate(),
            trang_thai=TrangThaiBanSao.KHA_DUNG,
        )
        add_copies(
            active,
            raw_codes="SECRET_READ_02",
            vi_tri_luu_tru="Phòng đọc Tầng 3",
            ngay_nhap=timezone.localdate(),
            trang_thai=TrangThaiBanSao.CHI_DOC_TAI_THU_VIEN,
        )

        discontinued = create_title(
            ma_dau_tai_lieu="DTL031",
            ten_tai_lieu="Sách cũ đã ngừng",
            tac_gia="Tác giả cũ",
            the_loai="Mạng",
            nha_xuat_ban="NXB Cũ",
            nam_xuat_ban=2000,
            gia_tai_lieu=50000,
        )
        discontinue_title(discontinued)

        # Reader view: hides discontinued title in search, hides ma_ban_sao & normal shelf in detail
        self._login_reader()
        resp_s = self.client.get(reverse("catalog_search"), {"the_loai": "Mạng"})
        self.assertContains(resp_s, "Mạng máy tính")
        self.assertContains(resp_s, "1 khả dụng")
        self.assertNotContains(resp_s, "Sách cũ đã ngừng")

        resp_d = self.client.get(reverse("catalog_detail", args=["DTL030"]))
        self.assertContains(resp_d, "Mạng máy tính")
        self.assertContains(resp_d, "Phòng đọc Tầng 3")
        self.assertNotContains(resp_d, "SECRET_COPY_01")
        self.assertNotContains(resp_d, "SECRET_READ_02")
        self.assertNotContains(resp_d, "Kệ Mật")

        resp_disc_d = self.client.get(reverse("catalog_detail", args=["DTL031"]))
        self.assertContains(resp_disc_d, "không còn lưu hành")
        self.client.post(reverse("logout"))

        # Librarian counter assistance view: sees copy codes and locations
        self._login_staff("TT002")
        resp_lib = self.client.get(reverse("catalog_detail", args=["DTL030"]))
        self.assertContains(resp_lib, "SECRET_COPY_01")
        self.assertContains(resp_lib, "Kệ Mật")

    def test_book_cover_visuals_and_search_cards(self):
        tech = create_title(
            ma_dau_tai_lieu="CVR-TECH1",
            ten_tai_lieu="Cấu trúc dữ liệu",
            tac_gia="TG1",
            the_loai="Công nghệ thông tin",
            nha_xuat_ban="NXB",
            nam_xuat_ban=2024,
            gia_tai_lieu=100000,
        )
        econ = create_title(
            ma_dau_tai_lieu="CVR-ECON1",
            ten_tai_lieu="Kinh tế học",
            tac_gia="TG2",
            the_loai="Kinh tế",
            nha_xuat_ban="NXB",
            nam_xuat_ban=2024,
            gia_tai_lieu=100000,
        )
        math = create_title(
            ma_dau_tai_lieu="CVR-MATH1",
            ten_tai_lieu="Giải tích 1",
            tac_gia="TG3",
            the_loai="Toán học",
            nha_xuat_ban="NXB",
            nam_xuat_ban=2024,
            gia_tai_lieu=100000,
        )
        ref = create_title(
            ma_dau_tai_lieu="CVR-REF1",
            ten_tai_lieu="Từ điển Thuật ngữ Tin học",
            tac_gia="TG4",
            the_loai="Tra cứu",
            nha_xuat_ban="NXB",
            nam_xuat_ban=2024,
            gia_tai_lieu=100000,
        )
        generic = create_title(
            ma_dau_tai_lieu="CVR-GEN1",
            ten_tai_lieu="Tuyển tập Văn học",
            tac_gia="TG5",
            the_loai="Văn học",
            nha_xuat_ban="NXB",
            nam_xuat_ban=2024,
            gia_tai_lieu=100000,
        )

        self.assertIn(tech.cover_tone, range(6))
        self.assertEqual(tech.cover_icon, "ic-cat-tech")
        self.assertEqual(econ.cover_icon, "ic-cat-econ")
        self.assertEqual(math.cover_icon, "ic-cat-math")
        self.assertEqual(ref.cover_icon, "ic-cat-ref")
        self.assertEqual(generic.cover_icon, "ic-book")

        self._login_reader()
        resp = self.client.get(reverse("catalog_search"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "app-book-cover")
        self.assertContains(resp, f"app-cover-{tech.cover_tone}")
        self.assertContains(resp, "#ic-cat-tech")
        self.assertContains(resp, "#ic-cat-ref")
        self.assertContains(resp, "app.css?v=5")
