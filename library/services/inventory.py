"""Dịch vụ kiểm kê tài liệu (UC-22, RB-17)."""
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.utils import timezone

from library.constants import (
    KetQuaKiemKe,
    TrangThaiBanSao,
    TrangThaiBienBan,
)
from library.models import BanSao, BienBanKiemKe, ChiTietKiemKe, NhanVien
from library.services.accounts import BusinessRuleError

EXPECTED_AUDIT_STATUSES = (
    TrangThaiBanSao.KHA_DUNG,
    TrangThaiBanSao.CHI_DOC_TAI_THU_VIEN,
    TrangThaiBanSao.TAM_NGUNG,
    TrangThaiBanSao.THAT_LAC,
)

FULL_SCOPE_KEYWORDS = {"toàn bộ kho", "toan bo kho", "tất cả", "all"}


def get_scope_copies(pham_vi: str):
    scope = (pham_vi or "").strip()
    qs = BanSao.objects.select_related("dau_tai_lieu").filter(
        trang_thai__in=EXPECTED_AUDIT_STATUSES
    )
    if scope.lower() not in FULL_SCOPE_KEYWORDS:
        qs = qs.filter(vi_tri_luu_tru__icontains=scope)
    return qs.order_by("ma_ban_sao")


def start_inventory(
    staff: NhanVien,
    *,
    loai_kiem_ke: str,
    pham_vi: str,
) -> BienBanKiemKe:
    """UC-22 Bước 3-5: Khởi tạo đợt kiểm kê Đang kiểm kê (chưa thay đổi bản sao)."""
    scope = (pham_vi or "").strip()
    if not scope:
        raise BusinessRuleError("Vui lòng nhập phạm vi kiểm kê.")
    if not get_scope_copies(scope).exists():
        raise BusinessRuleError("Phạm vi kiểm kê không có bản sao.")

    return BienBanKiemKe.objects.create(
        nhan_vien=staff,
        loai_kiem_ke=loai_kiem_ke,
        pham_vi=scope,
        ngay_kiem_ke=timezone.now(),
        tong_so_kiem=0,
        so_khop=0,
        so_that_lac=0,
        so_sai_lech=0,
        trang_thai=TrangThaiBienBan.DANG_KIEM_KE,
    )


def scan_inventory_copy(
    audit: BienBanKiemKe,
    *,
    ma_ban_sao: str,
    sai_lech: bool = False,
    ghi_chu: str = "",
) -> ChiTietKiemKe:
    """UC-22 Bước 6-7, A1, A2, E2, E3: Ghi nhận quét kiểm kê tạm vào CHI_TIET_KIEM_KE."""
    if audit.trang_thai != TrangThaiBienBan.DANG_KIEM_KE:
        raise BusinessRuleError("Biên bản kiểm kê đã được xác nhận, không thể quét thêm.")

    code = (ma_ban_sao or "").strip()
    if not code:
        raise BusinessRuleError("Vui lòng nhập hoặc quét mã bản sao.")

    copy = get_scope_copies(audit.pham_vi).filter(pk=code).first()
    if copy is None:
        raise BusinessRuleError("Mã không hợp lệ hoặc ngoài phạm vi kiểm kê.")

    if ChiTietKiemKe.objects.filter(bien_ban=audit, ban_sao=copy).exists():
        raise BusinessRuleError("Mã đã được kiểm.")

    note = (ghi_chu or "").strip() or None
    if copy.trang_thai == TrangThaiBanSao.THAT_LAC:
        ket_qua = KetQuaKiemKe.KHOP
        found_note = "Đã tìm thấy bản sao thất lạc — đề xuất chuyển về Khả dụng."
        note = f"{found_note} {note}".strip() if note else found_note
    elif sai_lech:
        ket_qua = KetQuaKiemKe.SAI_LECH
        if not note:
            note = "Sai lệch tình trạng — đề xuất chuyển sang Tạm ngưng phục vụ."
    else:
        ket_qua = KetQuaKiemKe.KHOP

    try:
        return ChiTietKiemKe.objects.create(
            bien_ban=audit,
            ban_sao=copy,
            ket_qua=ket_qua,
            ghi_chu=note,
        )
    except IntegrityError as exc:
        raise BusinessRuleError("Mã đã được kiểm.") from exc


def confirm_inventory(audit: BienBanKiemKe) -> BienBanKiemKe:
    """UC-22 Bước 8-13 & RB-17: Chốt biên bản và chuyển bản sao chưa quét (chưa thất lạc trước đó) sang Thất lạc."""
    if audit.trang_thai != TrangThaiBienBan.DANG_KIEM_KE:
        raise BusinessRuleError("Đợt kiểm kê này đã được lập biên bản trước đó.")

    now = timezone.now()
    with transaction.atomic():
        locked = BienBanKiemKe.objects.get(pk=audit.pk)
        if locked.trang_thai != TrangThaiBienBan.DANG_KIEM_KE:
            raise BusinessRuleError("Đợt kiểm kê này đã được lập biên bản trước đó.")

        scanned_pks = set(
            ChiTietKiemKe.objects.filter(bien_ban=locked).values_list(
                "ban_sao_id", flat=True
            )
        )
        unscanned = get_scope_copies(locked.pham_vi).exclude(pk__in=scanned_pks)

        newly_lost_pks = []
        new_details = []
        for copy in unscanned:
            # Bước 9: bản sao đã Thất lạc từ trước và không quét thấy thì giữ nguyên, không tính mới
            if copy.trang_thai == TrangThaiBanSao.THAT_LAC:
                continue
            newly_lost_pks.append(copy.pk)
            new_details.append(
                ChiTietKiemKe(
                    bien_ban=locked,
                    ban_sao=copy,
                    ket_qua=KetQuaKiemKe.THAT_LAC,
                    ghi_chu="Không quét thấy khi kiểm kê.",
                )
            )

        if new_details:
            ChiTietKiemKe.objects.bulk_create(new_details)
            BanSao.objects.filter(pk__in=newly_lost_pks).update(
                trang_thai=TrangThaiBanSao.THAT_LAC,
                cap_nhat_luc=now,
            )

        counts = ChiTietKiemKe.objects.filter(bien_ban=locked).aggregate(
            so_khop=Count("ban_sao_id", filter=Q(ket_qua=KetQuaKiemKe.KHOP)),
            so_that_lac=Count("ban_sao_id", filter=Q(ket_qua=KetQuaKiemKe.THAT_LAC)),
            so_sai_lech=Count("ban_sao_id", filter=Q(ket_qua=KetQuaKiemKe.SAI_LECH)),
        )
        so_khop = counts["so_khop"] or 0
        so_that_lac = counts["so_that_lac"] or 0
        so_sai_lech = counts["so_sai_lech"] or 0

        locked.so_khop = so_khop
        locked.so_that_lac = so_that_lac
        locked.so_sai_lech = so_sai_lech
        locked.tong_so_kiem = so_khop + so_that_lac + so_sai_lech
        locked.trang_thai = TrangThaiBienBan.DA_LAP_BIEN_BAN
        locked.save(
            update_fields=[
                "tong_so_kiem",
                "so_khop",
                "so_that_lac",
                "so_sai_lech",
                "trang_thai",
            ]
        )
        return locked


def cancel_inventory(audit: BienBanKiemKe) -> None:
    """UC-22 A3: Hủy đợt kiểm kê nháp mà không thay đổi bất kỳ trạng thái bản sao nào."""
    if audit.trang_thai != TrangThaiBienBan.DANG_KIEM_KE:
        raise BusinessRuleError("Không thể hủy biên bản kiểm kê đã chốt.")
    with transaction.atomic():
        ChiTietKiemKe.objects.filter(bien_ban=audit).delete()
        audit.delete()
