"""Kiểm thử Giai đoạn 3: Lưu thông tài liệu, vi phạm, bồi thường, gia hạn, thông báo (UC-07..UC-13)."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from decimal import Decimal
import time

from django.db import OperationalError, connections
from django.test import TestCase, TransactionTestCase
from django.urls import reverse
from django.utils import timezone

from library.constants import (
    HinhThucBoiThuong,
    LoaiDocGia,
    LoaiThongBao,
    LoaiViPham,
    TrangThaiBanSao,
    TrangThaiBoiThuong,
    TrangThaiDangKyThongBao,
    TrangThaiDatGiu,
    TrangThaiMuon,
    TrangThaiTaiKhoan,
    VaiTroNhanVien,
)
from library.models import (
    BanSao,
    BoiThuong,
    DangKyThongBao,
    DatGiu,
    DauTaiLieu,
    DocGia,
    LichSuMuonTra,
    NguoiDung,
    ThongBao,
    ViPham,
)
from library.services.accounts import (
    BusinessRuleError,
    create_reader,
    create_staff,
    lock_reader,
)
from library.services.catalog import add_copies, create_title, discontinue_title
from library.services.circulation import (
    approve_renewal,
    cancel_hold_by_reader,
    cancel_missing_hold,
    cancel_subscription,
    complete_compensation,
    issue_holds,
    place_hold,
    process_return,
    reject_renewal,
    subscribe_availability,
)


class Phase3CirculationTests(TestCase):
    def setUp(self):
        self.librarian = create_staff(
            ten_dang_nhap="TT301",
            ho_ten="Thủ thư Mai",
            vai_tro=VaiTroNhanVien.THU_THU,
            mat_khau_ban_dau="Staff@1234",
        )
        self.sv = create_reader(
            ma_so_sv_gv="22110301",
            ho_ten="Sinh viên An",
            khoa_don_vi="CNTT",
            loai_doc_gia=LoaiDocGia.SINH_VIEN,
            mat_khau_ban_dau="Reader@1234",
        )
        self.gv = create_reader(
            ma_so_sv_gv="GV301",
            ho_ten="Giảng viên Bảo",
            khoa_don_vi="Toán",
            loai_doc_gia=LoaiDocGia.GIANG_VIEN,
            mat_khau_ban_dau="Reader@1234",
        )
        self.title = create_title(
            ma_dau_tai_lieu="DTL301",
            ten_tai_lieu="Giải thuật nâng cao",
            tac_gia="Cormen",
            the_loai="CNTT",
            nha_xuat_ban="MIT",
            nam_xuat_ban=2022,
            gia_tai_lieu=Decimal("200000"),
        )
        self.copies = add_copies(
            self.title,
            raw_codes="BS301\nBS302",
            vi_tri_luu_tru="Kệ E1",
            ngay_nhap=timezone.localdate(),
        )

    def _login_reader(self, username: str):
        return self.client.post(
            reverse("reader_login"),
            {"ten_dang_nhap": username, "mat_khau": "Reader@1234"},
            follow=True,
        )

    def _login_staff(self, username: str = "TT301"):
        return self.client.post(
            reverse("staff_login"),
            {"ten_dang_nhap": username, "mat_khau": "Staff@1234"},
            follow=True,
        )

    def test_uc07_uc08_uc12_hold_issue_cancel_and_subscriptions(self):
        # Độc giả SV đặt giữ 2 cuốn
        h1 = place_hold(self.sv, self.title)
        h2 = place_hold(self.sv, self.title)
        self.assertEqual(h1.trang_thai, TrangThaiDatGiu.CHO_LAY)
        self.assertGreater(h1.han_den_lay, h1.thoi_diem_dat)

        # Hết bản sao -> GV không đặt giữ được (E5) và đăng ký thông báo (UC-12)
        with self.assertRaises(BusinessRuleError):
            place_hold(self.gv, self.title)

        sub = subscribe_availability(self.gv, self.title)
        self.assertEqual(sub.trang_thai, TrangThaiDangKyThongBao.DANG_DANG_KY)
        with self.assertRaises(BusinessRuleError):
            subscribe_availability(self.gv, self.title)

        # SV hủy 1 đặt giữ -> bản sao về Khả dụng & GV nhận thông báo (UC-07 A2 + UC-26 A1)
        cancel_hold_by_reader(self.sv, h2.pk)
        self.copies[1].refresh_from_db()
        self.assertEqual(self.copies[1].trang_thai, TrangThaiBanSao.KHA_DUNG)
        self.assertTrue(
            ThongBao.objects.filter(
                doc_gia=self.gv,
                loai_thong_bao=LoaiThongBao.TAI_LIEU_KHA_DUNG,
            ).exists()
        )

        # GV đặt giữ bản sao vừa hủy rồi Thủ thư giao sách (GV hạn 14 ngày; SV hạn 7 ngày - RB-04)
        h_gv = place_hold(self.gv, self.title)
        gv_loans = issue_holds(self.librarian, self.gv, [h_gv.pk])
        self.assertEqual((gv_loans[0].han_tra - gv_loans[0].ngay_muon).days, 14)
        sub.refresh_from_db()
        self.assertEqual(sub.trang_thai, TrangThaiDangKyThongBao.DA_MUON)

        sv_loans = issue_holds(self.librarian, self.sv, [h1.pk])
        self.assertEqual((sv_loans[0].han_tra - sv_loans[0].ngay_muon).days, 7)

        # UC-07 E7 & UC-12 E3: Đầu sách chỉ đọc tại thư viện bị chặn cả đặt giữ lẫn đăng ký TB
        ref_title = create_title(
            ma_dau_tai_lieu="DTL302",
            ten_tai_lieu="Từ điển quý",
            tac_gia="Viện Ngôn ngữ",
            the_loai="Tham khảo",
            nha_xuat_ban="NXB KH",
            nam_xuat_ban=2020,
            gia_tai_lieu=Decimal("500000"),
        )
        add_copies(
            ref_title,
            raw_codes="BS303",
            vi_tri_luu_tru="Phòng đọc",
            ngay_nhap=timezone.localdate(),
            trang_thai=TrangThaiBanSao.CHI_DOC_TAI_THU_VIEN,
        )
        with self.assertRaises(BusinessRuleError):
            place_hold(self.sv, ref_title)
        with self.assertRaises(BusinessRuleError):
            subscribe_availability(self.sv, ref_title)

        # UC-07 E6: Đầu sách ngừng lưu hành bị chặn
        disc_title = create_title(
            ma_dau_tai_lieu="DTL303",
            ten_tai_lieu="Ngừng lưu hành",
            tac_gia="X",
            the_loai="Khác",
            nha_xuat_ban="X",
            nam_xuat_ban=2010,
            gia_tai_lieu=Decimal("10000"),
        )
        discontinue_title(disc_title)
        with self.assertRaises(BusinessRuleError):
            place_hold(self.sv, disc_title)

    def test_uc07_quota_limit_and_uc08_ineligible_and_missing_shelf(self):
        # RB-03: SV tối đa 5 cuốn (đang mượn + chờ lấy)
        extra_titles = []
        for idx in range(1, 7):
            t = create_title(
                ma_dau_tai_lieu=f"DTLQ{idx}",
                ten_tai_lieu=f"Sách {idx}",
                tac_gia="TG",
                the_loai="CNTT",
                nha_xuat_ban="NXB",
                nam_xuat_ban=2024,
                gia_tai_lieu=Decimal("50000"),
            )
            add_copies(
                t,
                raw_codes=f"BSQ{idx}",
                vi_tri_luu_tru="Kệ Q",
                ngay_nhap=timezone.localdate(),
            )
            extra_titles.append(t)

        holds = [place_hold(self.sv, t) for t in extra_titles[:5]]
        with self.assertRaises(BusinessRuleError):
            place_hold(self.sv, extra_titles[5])

        # UC-08 E3: Sách không có trên kệ -> hủy đặt giữ, bản sao về Tạm ngưng phục vụ
        cancel_missing_hold(holds[0].pk)
        holds[0].refresh_from_db()
        self.assertEqual(holds[0].trang_thai, TrangThaiDatGiu.DA_HUY)
        self.assertEqual(holds[0].ly_do_huy, "Sách không có trên kệ")
        bs0 = BanSao.objects.get(pk="BSQ1")
        self.assertEqual(bs0.trang_thai, TrangThaiBanSao.TAM_NGUNG)

        # UC-08 E1: Nếu độc giả bị khóa quyền mượn trước lúc nhận sách -> giao bị từ chối và hủy toàn bộ Chờ lấy
        lock_reader(self.sv, ly_do_khoa="Khóa đột xuất")
        with self.assertRaises(BusinessRuleError):
            issue_holds(self.librarian, self.sv, [holds[1].pk])
        self.assertEqual(
            DatGiu.objects.filter(doc_gia=self.sv, trang_thai=TrangThaiDatGiu.CHO_LAY).count(),
            0,
        )
        self.assertEqual(BanSao.objects.get(pk="BSQ2").trang_thai, TrangThaiBanSao.KHA_DUNG)

    def test_uc09_uc11_return_overdue_over_100_days_damage_and_compensation(self):
        h1 = place_hold(self.sv, self.title)
        loan1 = issue_holds(self.librarian, self.sv, [h1.pk])[0]

        # Trả trễ 120 ngày (> 100) + hư hỏng nhẹ 5 điểm + cần sửa chữa
        return_day = loan1.han_tra + timedelta(days=120)
        res = process_return(
            self.librarian,
            loan1,
            damage_type=LoaiViPham.HU_HONG_NHE,
            damage_points=5,
            damage_description="Bong bìa nhẹ",
            needs_repair=True,
            today=return_day,
        )
        # Kiểm tra clamping so_diem_tru=100 (tránh crash CHECK 1..100) trong khi so_ngay_tre=120
        vp_late = ViPham.objects.get(
            lich_su=loan1, loai_vi_pham=LoaiViPham.TRA_TRE_HAN
        )
        self.assertEqual(vp_late.so_ngay_tre, 120)
        self.assertEqual(vp_late.so_diem_tru, 100)
        self.assertEqual(res["new_score"], 0)
        self.assertEqual(res["copy_status"], TrangThaiBanSao.TAM_NGUNG)

        self.sv.refresh_from_db()
        self.assertEqual(self.sv.diem_uy_tin, 0)
        self.assertEqual(
            self.sv.nguoi_dung.trang_thai_tai_khoan, TrangThaiTaiKhoan.KHOA_QUYEN_MUON
        )

        # Trả lặp lần 2 bị chặn
        loan1.refresh_from_db()
        with self.assertRaises(BusinessRuleError):
            process_return(self.librarian, loan1)

        # GV làm mất sách (giá 200.000 -> bồi thường 240.000), chưa trả tiền ngay
        h2 = place_hold(self.gv, self.title)
        loan2 = issue_holds(self.librarian, self.gv, [h2.pk])[0]
        res2 = process_return(
            self.librarian,
            loan2,
            damage_type=LoaiViPham.MAT_HOAC_HU_HONG_NANG,
            compensation_method=HinhThucBoiThuong.BANG_TIEN,
            paid_immediately=False,
        )
        comp = res2["compensation"]
        self.assertEqual(comp.so_tien, Decimal("240000"))
        self.assertEqual(comp.trang_thai, TrangThaiBoiThuong.CHUA_HOAN_TAT)
        self.gv.refresh_from_db()
        self.assertEqual(self.gv.diem_uy_tin, 50)
        self.assertEqual(
            self.gv.nguoi_dung.trang_thai_tai_khoan, TrangThaiTaiKhoan.KHOA_QUYEN_MUON
        )

        # Nếu tài khoản bị khóa vì lý do thủ công khác -> hoàn tất bồi thường KHÔNG được tự gỡ nhầm khóa thủ công
        DocGia.objects.filter(pk=self.gv.pk).update(ly_do_khoa="Khóa kỷ luật thủ công")
        comp, auto_unlocked = complete_compensation(self.librarian, comp)
        self.assertFalse(auto_unlocked)
        self.gv.refresh_from_db()
        self.assertEqual(
            self.gv.nguoi_dung.trang_thai_tai_khoan, TrangThaiTaiKhoan.KHOA_QUYEN_MUON
        )

        # Trường hợp đúng: khóa do bồi thường và điểm > 0 -> hoàn tất bồi thường sẽ tự mở khóa
        comp2 = BoiThuong.objects.create(
            vi_pham=ViPham.objects.create(
                lich_su=loan2,
                nhan_vien=self.librarian,
                loai_vi_pham=LoaiViPham.MAT_HOAC_HU_HONG_NANG,
                so_diem_tru=10,
            ),
            hinh_thuc=HinhThucBoiThuong.BANG_TAI_LIEU,
            so_tien=None,
            trang_thai=TrangThaiBoiThuong.CHUA_HOAN_TAT,
        )
        DocGia.objects.filter(pk=self.gv.pk).update(
            ly_do_khoa="Chưa hoàn tất nghĩa vụ bồi thường"
        )
        _, auto_unlocked2 = complete_compensation(self.librarian, comp2)
        self.assertTrue(auto_unlocked2)
        self.gv.refresh_from_db()
        self.assertEqual(
            self.gv.nguoi_dung.trang_thai_tai_khoan, TrangThaiTaiKhoan.DANG_HOAT_DONG
        )
        self.assertIsNone(self.gv.ly_do_khoa)

    def test_uc10_renewal_and_uc13_ownership_isolation(self):
        h_sv = place_hold(self.sv, self.title)
        loan_sv = issue_holds(self.librarian, self.sv, [h_sv.pk])[0]

        # Từ chối gia hạn (UC-10 A2) lưu lý do vào THONG_BAO, hạn trả không đổi
        old_due = loan_sv.han_tra
        reject_renewal(loan_sv, ly_do_tu_choi="Chưa có giấy xác nhận hợp lệ")
        loan_sv.refresh_from_db()
        self.assertEqual(loan_sv.han_tra, old_due)
        self.assertFalse(loan_sv.da_gia_han)
        self.assertTrue(
            ThongBao.objects.filter(
                doc_gia=self.sv,
                loai_thong_bao=LoaiThongBao.KET_QUA_GIA_HAN,
                noi_dung__contains="Chưa có giấy xác nhận hợp lệ",
            ).exists()
        )

        # Duyệt gia hạn hợp lệ 10 ngày -> từ chối lần thứ 2 (RB-15)
        approve_renewal(loan_sv, so_ngay_gia_han=10, ly_do_gia_han="Giấy nhập viện")
        self.assertEqual(loan_sv.han_tra, old_due + timedelta(days=10))
        self.assertTrue(loan_sv.da_gia_han)
        with self.assertRaises(BusinessRuleError):
            approve_renewal(loan_sv, so_ngay_gia_han=5, ly_do_gia_han="Xin thêm")

        # UC-13 E3: GV không được xem chi tiết lượt mượn của SV -> 403
        self._login_reader("GV301")
        resp_own = self.client.get(reverse("my_loan_history"))
        self.assertEqual(resp_own.status_code, 200)
        resp_other = self.client.get(reverse("my_loan_detail", args=[loan_sv.pk]))
        self.assertEqual(resp_other.status_code, 403)
        self.client.post(reverse("logout"))

        # SV xem được chính xác chi tiết lượt mượn của mình + hủy đăng ký thông báo (UC-12 A1)
        self._login_reader("22110301")
        resp_self = self.client.get(reverse("my_loan_detail", args=[loan_sv.pk]))
        self.assertEqual(resp_self.status_code, 200)
        self.assertContains(resp_self, "Giấy nhập viện")

    def test_return_form_range_validation_and_ui_button_labels(self):
        # 1. Nút "Đặt mượn" rút gọn ở chi tiết sách
        self._login_reader("22110301")
        resp_cat = self.client.get(reverse("catalog_detail", args=[self.title.pk]))
        self.assertEqual(resp_cat.status_code, 200)
        self.assertContains(resp_cat, "Đặt mượn")
        self.assertNotContains(resp_cat, "Đặt mượn online (giữ 24 giờ)")
        self.client.post(reverse("logout"))

        # 2. Nút "Xác nhận giao sách" ở quầy giao sách
        hold = place_hold(self.sv, self.title)
        self._login_staff("TT301")
        resp_issue = self.client.get(reverse("issue_lookup"), {"mssv": self.sv.ma_so_sv_gv})
        self.assertEqual(resp_issue.status_code, 200)
        self.assertContains(resp_issue, "Xác nhận giao sách")
        self.assertNotContains(resp_issue, "Xác nhận giao các cuốn đã chọn")

        loan1 = issue_holds(self.librarian, self.sv, [hold.pk])[0]
        url_ret = reverse("return_process", args=[loan1.pk])

        # 3. Trang trả sách dùng bố cục 2 bước & nút "Xác nhận trả sách"
        resp_get = self.client.get(url_ret)
        self.assertEqual(resp_get.status_code, 200)
        self.assertContains(resp_get, "Tài liệu nguyên vẹn")
        self.assertContains(resp_get, "Tài liệu bị hư hỏng / mất")
        self.assertContains(resp_get, "Xác nhận trả sách")
        self.assertContains(resp_get, "app.js?v=4")
        self.assertContains(resp_get, "Cần sửa chữa")
        self.assertNotContains(resp_get, "giữ bản sao ở trạng thái Tạm ngưng phục vụ")
        self.assertNotContains(resp_get, "Xác nhận tiếp nhận trả sách")

        # 4. Rào điểm trừ quá lớn (10000000) và vượt khung Nhẹ (15)
        for bad_pts in ("10000000", "15"):
            resp_bad = self.client.post(
                url_ret,
                {
                    "return_state": "damaged",
                    "damage_type": LoaiViPham.HU_HONG_NHE,
                    "damage_points": bad_pts,
                },
            )
            self.assertEqual(resp_bad.status_code, 200)
            self.assertTrue(
                "Hư hỏng nhẹ" in resp_bad.content.decode("utf-8"),
                f"Expected light-damage error for points={bad_pts}",
            )
            loan1.refresh_from_db()
            self.assertEqual(loan1.trang_thai, TrangThaiMuon.DANG_MUON)

        # 5. Rào điểm trừ dưới khung Trung bình (5 < 10)
        resp_med = self.client.post(
            url_ret,
            {
                "return_state": "damaged",
                "damage_type": LoaiViPham.HU_HONG_TRUNG_BINH,
                "damage_points": "5",
            },
        )
        self.assertEqual(resp_med.status_code, 200)
        self.assertContains(resp_med, "Hư hỏng trung bình chỉ được trừ từ 10 đến 30 điểm.")
        loan1.refresh_from_db()
        self.assertEqual(loan1.trang_thai, TrangThaiMuon.DANG_MUON)

        # 6. Chọn Nguyên vẹn bỏ qua giá trị rác và trả sạch 0 điểm trừ
        resp_intact = self.client.post(
            url_ret,
            {
                "return_state": "intact",
                "damage_type": LoaiViPham.HU_HONG_NHE,
                "damage_points": "9",
            },
        )
        self.assertEqual(resp_intact.status_code, 302)
        loan1.refresh_from_db()
        self.assertEqual(loan1.trang_thai, TrangThaiMuon.DA_TRA)
        self.sv.refresh_from_db()
        self.assertEqual(self.sv.diem_uy_tin, 100)

        # 7. Mất/hư nặng không cần nhập điểm -> tự cố định trừ 50 điểm
        hold2 = place_hold(self.sv, self.title)
        loan2 = issue_holds(self.librarian, self.sv, [hold2.pk])[0]
        resp_severe = self.client.post(
            reverse("return_process", args=[loan2.pk]),
            {
                "return_state": "damaged",
                "damage_type": LoaiViPham.MAT_HOAC_HU_HONG_NANG,
                "damage_points": "",
                "compensation_method": HinhThucBoiThuong.BANG_TIEN,
            },
        )
        self.assertEqual(resp_severe.status_code, 302)
        self.sv.refresh_from_db()
        self.assertEqual(self.sv.diem_uy_tin, 50)

    def test_issue_lookup_shows_all_pending_holds_without_search(self):
        self._login_staff("TT301")

        resp_empty = self.client.get(reverse("issue_lookup"))
        self.assertEqual(resp_empty.status_code, 200)
        self.assertContains(resp_empty, "Hiện chưa có yêu cầu đặt giữ nào đang chờ lấy.")
        html_empty = resp_empty.content.decode("utf-8")
        idx = html_empty.index('id="id_mssv"')
        tag_end = html_empty.index(">", idx)
        self.assertNotIn("required", html_empty[idx:tag_end])

        h_sv = place_hold(self.sv, self.title)
        h_gv = place_hold(self.gv, self.title)

        resp_all = self.client.get(reverse("issue_lookup"))
        self.assertEqual(resp_all.status_code, 200)
        self.assertContains(resp_all, "all-pending-holds-caption")
        self.assertContains(resp_all, self.sv.ma_so_sv_gv)
        self.assertContains(resp_all, self.gv.ma_so_sv_gv)
        self.assertContains(resp_all, h_sv.ban_sao_id)
        self.assertContains(resp_all, h_gv.ban_sao_id)
        self.assertContains(resp_all, "Xử lý giao")

        resp_sv = self.client.get(reverse("issue_lookup"), {"mssv": self.sv.ma_so_sv_gv})
        self.assertEqual(resp_sv.status_code, 200)
        self.assertContains(resp_sv, h_sv.ban_sao_id)
        self.assertContains(resp_sv, "Xác nhận giao sách")
        self.assertNotContains(resp_sv, self.gv.ma_so_sv_gv)
        self.assertNotContains(resp_sv, "all-pending-holds-caption")

        resp_missing = self.client.get(reverse("issue_lookup"), {"mssv": "KHONGTONTAI"})
        self.assertEqual(resp_missing.status_code, 200)
        self.assertContains(resp_missing, "Không tìm thấy độc giả.")
        self.assertNotContains(resp_missing, "all-pending-holds-caption")


class ConcurrentHoldRaceTests(TransactionTestCase):
    def test_concurrent_hold_on_single_available_copy(self):
        r1 = create_reader(
            ma_so_sv_gv="22110901",
            ho_ten="SV 1",
            khoa_don_vi="CNTT",
            loai_doc_gia=LoaiDocGia.SINH_VIEN,
            mat_khau_ban_dau="Reader@1234",
        )
        r2 = create_reader(
            ma_so_sv_gv="22110902",
            ho_ten="SV 2",
            khoa_don_vi="CNTT",
            loai_doc_gia=LoaiDocGia.SINH_VIEN,
            mat_khau_ban_dau="Reader@1234",
        )
        title = create_title(
            ma_dau_tai_lieu="DTLRACE1",
            ten_tai_lieu="Sách hot duy nhất 1 bản",
            tac_gia="TG",
            the_loai="CNTT",
            nha_xuat_ban="NXB",
            nam_xuat_ban=2025,
            gia_tai_lieu=Decimal("100000"),
        )
        add_copies(
            title,
            raw_codes="BSRACE1",
            vi_tri_luu_tru="Kệ R",
            ngay_nhap=timezone.localdate(),
        )

        def worker(reader):
            # Shared-cache :memory: SQLite raises SQLITE_LOCKED (ignores busy_timeout) under concurrent threads.
            try:
                for attempt in range(6):
                    try:
                        place_hold(reader, title)
                        return "OK"
                    except BusinessRuleError:
                        return "REJECTED"
                    except OperationalError as exc:
                        if "locked" not in str(exc).lower() or attempt == 5:
                            raise
                        connections.close_all()
                        time.sleep(0.02)
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(worker, [r1, r2]))

        self.assertEqual(outcomes.count("OK"), 1)
        self.assertEqual(outcomes.count("REJECTED"), 1)
        self.assertEqual(
            DatGiu.objects.filter(
                ban_sao_id="BSRACE1", trang_thai=TrangThaiDatGiu.CHO_LAY
            ).count(),
            1,
        )
