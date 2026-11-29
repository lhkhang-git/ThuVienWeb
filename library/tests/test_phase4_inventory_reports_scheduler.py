"""Kiểm thử Giai đoạn 4: Kiểm kê (UC-22), Báo cáo (UC-25), Tác vụ định kỳ (UC-08 E2, UC-26, UC-27)."""
from datetime import date, timedelta
from decimal import Decimal
from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from library.constants import (
    KetQuaKiemKe,
    LoaiDocGia,
    LoaiKiemKe,
    LoaiThongBao,
    TrangThaiBanSao,
    TrangThaiBienBan,
    TrangThaiDatGiu,
    TrangThaiTaiKhoan,
    VaiTroNhanVien,
)
from library.models import (
    BanSao,
    BienBanKiemKe,
    ChiTietKiemKe,
    DatGiu,
    DocGia,
    NguoiDung,
    ThongBao,
)
from library.services.accounts import (
    BusinessRuleError,
    create_reader,
    create_staff,
    lock_reader,
)
from library.services.catalog import add_copies, create_title
from library.services.circulation import issue_holds, place_hold, subscribe_availability
from library.services.inventory import (
    cancel_inventory,
    confirm_inventory,
    scan_inventory_copy,
    start_inventory,
)
from library.services.scheduler import (
    cancel_expired_holds,
    reset_reputation_points,
    send_due_and_overdue_notifications,
)


class Phase4InventoryReportsSchedulerTests(TestCase):
    def setUp(self):
        self.admin = create_staff(
            ten_dang_nhap="admin4",
            ho_ten="Admin",
            vai_tro=VaiTroNhanVien.QUAN_TRI_VIEN,
            mat_khau_ban_dau="Admin@1234",
        )
        self.librarian = create_staff(
            ten_dang_nhap="TT401",
            ho_ten="Thủ thư 4",
            vai_tro=VaiTroNhanVien.THU_THU,
            mat_khau_ban_dau="Staff@1234",
        )
        self.manager = create_staff(
            ten_dang_nhap="QL401",
            ho_ten="Quản lý 4",
            vai_tro=VaiTroNhanVien.QUAN_LY_THU_VIEN,
            mat_khau_ban_dau="Staff@1234",
        )
        self.reader = create_reader(
            ma_so_sv_gv="22110401",
            ho_ten="Độc giả Bốn",
            khoa_don_vi="CNTT",
            loai_doc_gia=LoaiDocGia.SINH_VIEN,
            mat_khau_ban_dau="Reader@1234",
        )
        self.title = create_title(
            ma_dau_tai_lieu="DTL401",
            ten_tai_lieu="Kiểm thử phần mềm",
            tac_gia="Myers",
            the_loai="CNTT",
            nha_xuat_ban="Wiley",
            nam_xuat_ban=2024,
            gia_tai_lieu=Decimal("150000"),
        )
        add_copies(
            self.title,
            raw_codes="BS401\nBS402\nBS403\nBS404\nBS405",
            vi_tri_luu_tru="Khu A - Kệ 1",
            ngay_nhap=timezone.localdate(),
        )
        # BS404 đã thất lạc từ trước; BS405 đang thất lạc nhưng quét thấy lại
        BanSao.objects.filter(pk__in=["BS404", "BS405"]).update(
            trang_thai=TrangThaiBanSao.THAT_LAC
        )

    def _login_staff(self, username: str, password: str = "Staff@1234"):
        return self.client.post(
            reverse("staff_login"),
            {"ten_dang_nhap": username, "mat_khau": password},
            follow=True,
        )

    def test_uc22_inventory_cancel_draft_and_confirm_rb17(self):
        # Phạm vi không có bản sao bị từ chối (E1)
        with self.assertRaises(BusinessRuleError):
            start_inventory(
                self.manager, loai_kiem_ke=LoaiKiemKe.DINH_KY, pham_vi="Kệ không tồn tại"
            )

        # Thử khởi tạo rồi HỦY (A3) -> tuyệt đối không đổi trạng thái bản sao nào
        draft_cancel = start_inventory(
            self.manager, loai_kiem_ke=LoaiKiemKe.DOT_XUAT, pham_vi="Khu A"
        )
        scan_inventory_copy(draft_cancel, ma_ban_sao="BS401")
        cancel_inventory(draft_cancel)
        self.assertFalse(BienBanKiemKe.objects.filter(pk=draft_cancel.pk).exists())
        self.assertEqual(BanSao.objects.get(pk="BS402").trang_thai, TrangThaiBanSao.KHA_DUNG)

        # Đợt kiểm kê chính thức
        audit = start_inventory(
            self.manager, loai_kiem_ke=LoaiKiemKe.DINH_KY, pham_vi="Khu A"
        )
        # BS401 khớp
        scan_inventory_copy(audit, ma_ban_sao="BS401")
        # Quét trùng bị từ chối (E3), mã không tồn tại bị từ chối (E2)
        with self.assertRaises(BusinessRuleError):
            scan_inventory_copy(audit, ma_ban_sao="BS401")
        with self.assertRaises(BusinessRuleError):
            scan_inventory_copy(audit, ma_ban_sao="NO_SUCH_COPY")
        # BS402 sai lệch tình trạng (A1)
        scan_inventory_copy(
            audit, ma_ban_sao="BS402", sai_lech=True, ghi_chu="Rách bìa"
        )
        # BS405 trước đây Thất lạc nhưng quét thấy (A2) -> Khớp kèm ghi chú đã tìm thấy
        scan_inventory_copy(audit, ma_ban_sao="BS405")

        # Chưa xác nhận thì BS403 vẫn Khả dụng (không sửa sớm trước Bước 12)
        self.assertEqual(BanSao.objects.get(pk="BS403").trang_thai, TrangThaiBanSao.KHA_DUNG)

        # Chốt biên bản: BS403 không quét -> chuyển Thất lạc; BS404 thất lạc từ trước KHÔNG tính mới
        finalized = confirm_inventory(audit)
        self.assertEqual(finalized.trang_thai, TrangThaiBienBan.DA_LAP_BIEN_BAN)
        self.assertEqual(finalized.so_khop, 2)  # BS401 + BS405
        self.assertEqual(finalized.so_that_lac, 1)  # BS403 mới
        self.assertEqual(finalized.so_sai_lech, 1)  # BS402
        self.assertEqual(
            finalized.tong_so_kiem,
            finalized.so_khop + finalized.so_that_lac + finalized.so_sai_lech,
        )
        bs405_detail = ChiTietKiemKe.objects.get(bien_ban=finalized, ban_sao_id="BS405")
        self.assertEqual(bs405_detail.ket_qua, KetQuaKiemKe.KHOP)
        self.assertIn("Đã tìm thấy", bs405_detail.ghi_chu)
        self.assertEqual(BanSao.objects.get(pk="BS403").trang_thai, TrangThaiBanSao.THAT_LAC)
        self.assertFalse(
            ChiTietKiemKe.objects.filter(bien_ban=finalized, ban_sao_id="BS404").exists()
        )

    def test_uc25_reports_rbac_and_validation(self):
        # Quản lý thư viện chỉ xem BC-01, BC-02; BC-03/BC-04 bị 403 (E2)
        self._login_staff("QL401")
        self.assertEqual(
            self.client.get(reverse("reports"), {"loai": "BC-01"}).status_code, 200
        )
        self.assertEqual(
            self.client.get(reverse("reports"), {"loai": "BC-02"}).status_code, 200
        )
        self.assertEqual(
            self.client.get(reverse("reports"), {"loai": "BC-03"}).status_code, 403
        )
        self.assertEqual(
            self.client.get(reverse("reports"), {"loai": "BC-04"}).status_code, 403
        )
        self.client.post(reverse("logout"))

        # Thủ thư không xem được bất kỳ báo cáo nào (403)
        self._login_staff("TT401")
        self.assertEqual(self.client.get(reverse("reports")).status_code, 403)
        self.client.post(reverse("logout"))

        # Admin xem cả 4 báo cáo; kiểm tra lỗi ngày bắt đầu > ngày kết thúc (E1)
        self._login_staff("admin4", "Admin@1234")
        for code in ("BC-01", "BC-02", "BC-03", "BC-04"):
            self.assertEqual(
                self.client.get(reverse("reports"), {"loai": code}).status_code, 200
            )
        resp_bad_date = self.client.get(
            reverse("reports"),
            {"loai": "BC-03", "tu_ngay": "2026-12-31", "den_ngay": "2026-01-01"},
        )
        self.assertContains(resp_bad_date, "Ngày bắt đầu không được sau ngày kết thúc")

    def test_scheduler_commands_cancel_holds_notify_dedup_and_reset_points(self):
        # 1. Đặt giữ hết hạn > 24h bị hủy và báo cho người đăng ký (UC-08 E2 + UC-26 A1)
        sub_reader = create_reader(
            ma_so_sv_gv="22110499",
            ho_ten="Độc giả Đợi",
            khoa_don_vi="CNTT",
            loai_doc_gia=LoaiDocGia.SINH_VIEN,
            mat_khau_ban_dau="Reader@1234",
        )
        BanSao.objects.filter(pk__in=["BS402", "BS403"]).update(
            trang_thai=TrangThaiBanSao.TAM_NGUNG
        )
        h = place_hold(self.reader, self.title)  # chiếm BS401 duy nhất Khả dụng
        subscribe_availability(sub_reader, self.title)

        DatGiu.objects.filter(pk=h.pk).update(
            han_den_lay=timezone.now() - timedelta(minutes=5)
        )
        out_cancel = StringIO()
        call_command("cancel_expired_holds", stdout=out_cancel)
        self.assertIn("Đã hủy 1 yêu cầu đặt giữ quá 24 giờ", out_cancel.getvalue())
        h.refresh_from_db()
        self.assertEqual(h.trang_thai, TrangThaiDatGiu.DA_HUY)
        self.assertEqual(BanSao.objects.get(pk="BS401").trang_thai, TrangThaiBanSao.KHA_DUNG)
        self.assertTrue(
            ThongBao.objects.filter(
                doc_gia=sub_reader, loai_thong_bao=LoaiThongBao.TAI_LIEU_KHA_DUNG
            ).exists()
        )

        # 2. Nhắc hạn & Quá hạn chống trùng (UC-26 E2, E3)
        h_due = place_hold(self.reader, self.title)
        loan_due = issue_holds(self.librarian, self.reader, [h_due.pk])[0]
        today = timezone.localdate()
        # Còn 2 ngày tới hạn -> tạo Nhắc hạn trả; chạy lại lần 2 -> bỏ qua trùng
        type(loan_due).objects.filter(pk=loan_due.pk).update(
            han_tra=today + timedelta(days=2)
        )
        r1 = send_due_and_overdue_notifications(today=today)
        self.assertEqual(r1["nhac_han"], 1)
        r2 = send_due_and_overdue_notifications(today=today)
        self.assertEqual(r2["nhac_han"], 0)
        self.assertEqual(r2["bo_qua_trung"], 1)

        # Quá hạn -> tạo Quá hạn; chạy command trực tiếp + kiểm tra skip tài khoản Ngừng hoạt động
        type(loan_due).objects.filter(pk=loan_due.pk).update(
            han_tra=today - timedelta(days=1)
        )
        out_notif = StringIO()
        call_command("send_notifications", stdout=out_notif)
        self.assertIn("1 thông báo quá hạn", out_notif.getvalue())
        self.assertEqual(
            send_due_and_overdue_notifications(today=today)["bo_qua_trung"], 1
        )

        # 3. Reset điểm uy tín sau 3 tháng lịch (UC-27, RB-11): không tự mở khóa
        lock_reader(self.reader, ly_do_khoa="Điểm uy tín bằng 0")
        DocGia.objects.filter(pk=self.reader.pk).update(
            diem_uy_tin=0,
            ngay_dat_lai_diem=date(2026, 1, 31),
        )
        # 28/02/2026 + 3 tháng lịch -> chưa đủ nếu xét ngày 29/04; đủ từ 30/04/2026
        self.assertEqual(len(reset_reputation_points(today=date(2026, 4, 29))), 0)
        logs = reset_reputation_points(today=date(2026, 4, 30))
        self.assertTrue(any(item["ma_so_sv_gv"] == "22110401" for item in logs))
        self.reader.refresh_from_db()
        self.assertEqual(self.reader.diem_uy_tin, 100)
        # Vẫn giữ nguyên Khóa quyền mượn (A1)
        self.assertEqual(
            self.reader.nguoi_dung.trang_thai_tai_khoan,
            TrangThaiTaiKhoan.KHOA_QUYEN_MUON,
        )
        # Tài khoản Ngừng hoạt động bị bỏ qua
        NguoiDung.objects.filter(pk=sub_reader.pk).update(
            trang_thai_tai_khoan=TrangThaiTaiKhoan.NGUNG_HOAT_DONG
        )
        DocGia.objects.filter(pk=sub_reader.pk).update(
            diem_uy_tin=10, ngay_dat_lai_diem=date(2025, 1, 1)
        )
        reset_reputation_points(today=date(2026, 5, 1))
        sub_reader.refresh_from_db()
        self.assertEqual(sub_reader.diem_uy_tin, 10)
