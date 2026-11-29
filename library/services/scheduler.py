"""Tác vụ định kỳ và thông báo tự động (UC-08 E2, UC-26, UC-27)."""
import calendar
from datetime import date, timedelta

from django.db import transaction
from django.utils import timezone

from library.constants import (
    NHAC_HAN_TRUOC_NGAY,
    LoaiThongBao,
    TrangThaiBanSao,
    TrangThaiDangKyThongBao,
    TrangThaiDatGiu,
    TrangThaiMuon,
    TrangThaiTaiKhoan,
)
from library.models import (
    BanSao,
    DangKyThongBao,
    DatGiu,
    DauTaiLieu,
    DocGia,
    LichSuMuonTra,
    ThongBao,
)


def add_calendar_months(start_date: date, months: int) -> date:
    """Cộng số tháng lịch, giữ ngày cuối tháng nếu tháng đích ngắn hơn."""
    month_index = start_date.month - 1 + months
    year = start_date.year + month_index // 12
    month = month_index % 12 + 1
    day = min(start_date.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def notify_copy_available(title: DauTaiLieu) -> int:
    """UC-26 A1: Tạo thông báo cho các độc giả đang đăng ký khi đầu sách có bản sao Khả dụng trở lại."""
    subs = (
        DangKyThongBao.objects.select_related("doc_gia__nguoi_dung")
        .filter(
            dau_tai_lieu=title,
            trang_thai=TrangThaiDangKyThongBao.DANG_DANG_KY,
        )
        .exclude(
            doc_gia__nguoi_dung__trang_thai_tai_khoan=TrangThaiTaiKhoan.NGUNG_HOAT_DONG
        )
    )
    now = timezone.now()
    notifications = [
        ThongBao(
            doc_gia=sub.doc_gia,
            tieu_de=f"Tài liệu khả dụng trở lại: {title.ten_tai_lieu}"[:150],
            noi_dung=(
                f"Đầu sách '{title.ten_tai_lieu}' ({title.ma_dau_tai_lieu}) hiện đã có bản sao khả dụng. "
                "Vui lòng vào mục Tra cứu để đặt mượn online (việc đăng ký thông báo không giữ chỗ trước)."
            ),
            loai_thong_bao=LoaiThongBao.TAI_LIEU_KHA_DUNG,
            thoi_gian_gui=now,
        )
        for sub in subs
    ]
    if not notifications:
        return 0
    ThongBao.objects.bulk_create(notifications)
    return len(notifications)


def cancel_expired_holds(*, now=None) -> int:
    """UC-08 E2 / RB-05: Hủy đặt giữ quá 24 giờ và trả bản sao về Khả dụng."""
    now = now or timezone.now()
    expired_ids = list(
        DatGiu.objects.filter(
            trang_thai=TrangThaiDatGiu.CHO_LAY,
            han_den_lay__lt=now,
        ).values_list("ma_dat_giu", flat=True)
    )
    cancelled_count = 0
    for hold_id in expired_ids:
        with transaction.atomic():
            updated = DatGiu.objects.filter(
                pk=hold_id,
                trang_thai=TrangThaiDatGiu.CHO_LAY,
                han_den_lay__lt=now,
            ).update(
                trang_thai=TrangThaiDatGiu.DA_HUY,
                ly_do_huy="Quá 24 giờ",
            )
            if updated == 0:
                continue
            hold = DatGiu.objects.select_related("dau_tai_lieu", "ban_sao").get(pk=hold_id)
            BanSao.objects.filter(
                pk=hold.ban_sao_id,
                trang_thai=TrangThaiBanSao.CHO_LAY,
            ).update(
                trang_thai=TrangThaiBanSao.KHA_DUNG,
                cap_nhat_luc=now,
            )
            notify_copy_available(hold.dau_tai_lieu)
            cancelled_count += 1
    return cancelled_count


def send_due_and_overdue_notifications(*, today: date | None = None) -> dict:
    """UC-26: Tạo thông báo nhắc hạn trả và quá hạn, chống trùng bằng thẻ [#LS-<id>]."""
    today = today or timezone.localdate()
    summary = {
        "nhac_han": 0,
        "qua_han": 0,
        "bo_qua_ngung": 0,
        "bo_qua_trung": 0,
        "loi": 0,
    }
    loans = LichSuMuonTra.objects.select_related(
        "doc_gia__nguoi_dung",
        "ban_sao__dau_tai_lieu",
    ).filter(trang_thai=TrangThaiMuon.DANG_MUON)

    now = timezone.now()
    for loan in loans:
        try:
            reader = loan.doc_gia
            if (
                reader.nguoi_dung.trang_thai_tai_khoan
                == TrangThaiTaiKhoan.NGUNG_HOAT_DONG
            ):
                summary["bo_qua_ngung"] += 1
                continue

            days_left = (loan.han_tra - today).days
            if days_left < 0:
                loai = LoaiThongBao.QUA_HAN
                prefix = "Quá hạn trả sách"
                noi_dung = (
                    f"Tài liệu '{loan.ban_sao.dau_tai_lieu.ten_tai_lieu}' (hạn trả "
                    f"{loan.han_tra.strftime('%d/%m/%Y')}) đã quá hạn {-days_left} ngày. "
                    "Vui lòng mang sách đến thư viện hoàn trả để hạn chế bị trừ điểm uy tín."
                )
            elif days_left <= NHAC_HAN_TRUOC_NGAY:
                loai = LoaiThongBao.NHAC_HAN_TRA
                prefix = "Nhắc hạn trả sách"
                noi_dung = (
                    f"Tài liệu '{loan.ban_sao.dau_tai_lieu.ten_tai_lieu}' sắp đến hạn trả "
                    f"vào ngày {loan.han_tra.strftime('%d/%m/%Y')} (còn {days_left} ngày)."
                )
            else:
                continue

            tag = f"[#LS-{loan.pk}]"
            if ThongBao.objects.filter(
                doc_gia=reader,
                loai_thong_bao=loai,
                tieu_de__contains=tag,
            ).exists():
                summary["bo_qua_trung"] += 1
                continue

            tieu_de = f"{prefix} {tag}: {loan.ban_sao.dau_tai_lieu.ten_tai_lieu}"[:150]
            with transaction.atomic():
                ThongBao.objects.create(
                    doc_gia=reader,
                    tieu_de=tieu_de,
                    noi_dung=noi_dung,
                    loai_thong_bao=loai,
                    thoi_gian_gui=now,
                )
            if loai == LoaiThongBao.QUA_HAN:
                summary["qua_han"] += 1
            else:
                summary["nhac_han"] += 1
        except Exception:
            summary["loi"] += 1

    return summary


def reset_reputation_points(*, today: date | None = None) -> list[dict]:
    """UC-27 / RB-11: Đặt lại điểm uy tín về 100 sau đủ 3 tháng lịch; không tự mở khóa."""
    today = today or timezone.localdate()
    readers = (
        DocGia.objects.select_related("nguoi_dung")
        .exclude(
            nguoi_dung__trang_thai_tai_khoan=TrangThaiTaiKhoan.NGUNG_HOAT_DONG
        )
        .order_by("ma_so_sv_gv")
    )
    results = []
    for reader in readers:
        due_reset_date = add_calendar_months(reader.ngay_dat_lai_diem, 3)
        if due_reset_date > today:
            continue
        try:
            old_score = reader.diem_uy_tin
            with transaction.atomic():
                updated = DocGia.objects.filter(pk=reader.pk).update(
                    diem_uy_tin=100,
                    ngay_dat_lai_diem=today,
                )
                if updated == 0:
                    continue
            results.append(
                {
                    "ma_so_sv_gv": reader.ma_so_sv_gv,
                    "diem_cu": old_score,
                    "diem_moi": 100,
                    "ngay_dat_lai": today.isoformat(),
                    "trang_thai_tai_khoan": reader.nguoi_dung.trang_thai_tai_khoan,
                }
            )
        except Exception as exc:
            results.append(
                {
                    "ma_so_sv_gv": reader.ma_so_sv_gv,
                    "loi": str(exc),
                }
            )
    return results
