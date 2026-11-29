"""Dịch vụ nghiệp vụ quản lý đầu tài liệu và bản sao (UC-14..UC-21)."""
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
import re

from django.db import IntegrityError, transaction
from django.utils import timezone

from library.constants import TrangThaiBanSao, TrangThaiLuuHanh
from library.models import BanSao, DauTaiLieu
from library.services.accounts import BusinessRuleError

MANUAL_COPY_STATUSES = (
    TrangThaiBanSao.KHA_DUNG,
    TrangThaiBanSao.TAM_NGUNG,
    TrangThaiBanSao.THAT_LAC,
    TrangThaiBanSao.CHI_DOC_TAI_THU_VIEN,
)

LOCKED_TRANSACTION_COPY_STATUSES = (
    TrangThaiBanSao.CHO_LAY,
    TrangThaiBanSao.DANG_MUON,
)

ADDABLE_COPY_STATUSES = (
    TrangThaiBanSao.KHA_DUNG,
    TrangThaiBanSao.CHI_DOC_TAI_THU_VIEN,
)


def _validate_code(raw_code: str, label: str) -> str:
    code = (raw_code or "").strip()
    if not code:
        raise BusinessRuleError(f"Vui lòng nhập {label}.")
    if len(code) > 20:
        raise BusinessRuleError(f"{label} tối đa 20 ký tự.")
    if any(ch.isspace() for ch in code) or "/" in code:
        raise BusinessRuleError(f"{label} không được chứa khoảng trắng hoặc ký tự '/'.")
    return code


def _normalize_title_fields(
    *,
    ten_tai_lieu: str,
    tac_gia: str,
    the_loai: str,
    nha_xuat_ban: str,
    nam_xuat_ban,
    gia_tai_lieu,
    isbn: str | None = None,
    so_trang=None,
    kich_thuoc: str | None = None,
    mo_ta: str | None = None,
) -> dict:
    title_name = (ten_tai_lieu or "").strip()
    author = (tac_gia or "").strip()
    category = (the_loai or "").strip()
    publisher = (nha_xuat_ban or "").strip()

    if not title_name or not author or not category or not publisher:
        raise BusinessRuleError("Vui lòng nhập đầy đủ các trường bắt buộc của đầu tài liệu.")

    try:
        pub_year = int(nam_xuat_ban)
    except (TypeError, ValueError) as exc:
        raise BusinessRuleError("Năm xuất bản phải là số nguyên.") from exc
    if pub_year <= 0:
        raise BusinessRuleError("Năm xuất bản phải lớn hơn 0.")

    try:
        price = Decimal(str(gia_tai_lieu))
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise BusinessRuleError("Giá tài liệu phải là số hợp lệ.") from exc
    if price < 0:
        raise BusinessRuleError("Giá tài liệu không được âm.")

    pages = None
    if so_trang not in (None, ""):
        try:
            pages = int(so_trang)
        except (TypeError, ValueError) as exc:
            raise BusinessRuleError("Số trang phải là số nguyên dương.") from exc
        if pages <= 0:
            raise BusinessRuleError("Số trang phải lớn hơn 0.")

    clean_isbn = (isbn or "").strip() or None
    if clean_isbn and len(clean_isbn) > 20:
        raise BusinessRuleError("ISBN tối đa 20 ký tự.")

    return {
        "ten_tai_lieu": title_name,
        "tac_gia": author,
        "the_loai": category,
        "nha_xuat_ban": publisher,
        "nam_xuat_ban": pub_year,
        "gia_tai_lieu": price,
        "isbn": clean_isbn,
        "so_trang": pages,
        "kich_thuoc": (kich_thuoc or "").strip() or None,
        "mo_ta": (mo_ta or "").strip() or None,
    }


def create_title(
    *,
    ma_dau_tai_lieu: str,
    ten_tai_lieu: str,
    tac_gia: str,
    the_loai: str,
    nha_xuat_ban: str,
    nam_xuat_ban,
    gia_tai_lieu,
    isbn: str | None = None,
    so_trang=None,
    kich_thuoc: str | None = None,
    mo_ta: str | None = None,
) -> DauTaiLieu:
    """UC-14: Thêm đầu tài liệu mới với trạng thái Đang lưu hành."""
    code = _validate_code(ma_dau_tai_lieu, "mã đầu tài liệu")
    fields = _normalize_title_fields(
        ten_tai_lieu=ten_tai_lieu,
        tac_gia=tac_gia,
        the_loai=the_loai,
        nha_xuat_ban=nha_xuat_ban,
        nam_xuat_ban=nam_xuat_ban,
        gia_tai_lieu=gia_tai_lieu,
        isbn=isbn,
        so_trang=so_trang,
        kich_thuoc=kich_thuoc,
        mo_ta=mo_ta,
    )

    if DauTaiLieu.objects.filter(ma_dau_tai_lieu=code).exists():
        raise BusinessRuleError("Tài liệu đã tồn tại.")
    if fields["isbn"] and DauTaiLieu.objects.filter(isbn=fields["isbn"]).exists():
        raise BusinessRuleError("Tài liệu đã tồn tại.")

    try:
        return DauTaiLieu.objects.create(
            ma_dau_tai_lieu=code,
            trang_thai_luu_hanh=TrangThaiLuuHanh.DANG_LUU_HANH,
            **fields,
        )
    except IntegrityError as exc:
        raise BusinessRuleError("Tài liệu đã tồn tại.") from exc


def update_title(
    title: DauTaiLieu,
    *,
    ten_tai_lieu: str,
    tac_gia: str,
    the_loai: str,
    nha_xuat_ban: str,
    nam_xuat_ban,
    gia_tai_lieu,
    isbn: str | None = None,
    so_trang=None,
    kich_thuoc: str | None = None,
    mo_ta: str | None = None,
) -> DauTaiLieu:
    """UC-15: Cập nhật thông tin mô tả đầu tài liệu (giữ nguyên mã và trạng thái lưu hành)."""
    fields = _normalize_title_fields(
        ten_tai_lieu=ten_tai_lieu,
        tac_gia=tac_gia,
        the_loai=the_loai,
        nha_xuat_ban=nha_xuat_ban,
        nam_xuat_ban=nam_xuat_ban,
        gia_tai_lieu=gia_tai_lieu,
        isbn=isbn,
        so_trang=so_trang,
        kich_thuoc=kich_thuoc,
        mo_ta=mo_ta,
    )

    if (
        fields["isbn"]
        and DauTaiLieu.objects.filter(isbn=fields["isbn"])
        .exclude(pk=title.pk)
        .exists()
    ):
        raise BusinessRuleError("ISBN đã tồn tại.")

    try:
        for attr, val in fields.items():
            setattr(title, attr, val)
        title.save(update_fields=list(fields.keys()))
        return title
    except IntegrityError as exc:
        raise BusinessRuleError("ISBN đã tồn tại.") from exc


def discontinue_title(title: DauTaiLieu) -> DauTaiLieu:
    """UC-17: Ngừng lưu hành đầu tài liệu (chặn nếu còn bản sao Đang mượn hoặc Chờ lấy)."""
    with transaction.atomic():
        locked = DauTaiLieu.objects.get(pk=title.pk)
        if locked.trang_thai_luu_hanh == TrangThaiLuuHanh.NGUNG_LUU_HANH:
            raise BusinessRuleError("Tài liệu đã ngừng lưu hành.")
        if locked.ban_sao_set.filter(trang_thai=TrangThaiBanSao.DANG_MUON).exists():
            raise BusinessRuleError(
                "Không thể ngừng lưu hành: còn bản sao đang được mượn."
            )
        if locked.ban_sao_set.filter(trang_thai=TrangThaiBanSao.CHO_LAY).exists():
            raise BusinessRuleError(
                "Không thể ngừng lưu hành: còn bản sao đang chờ độc giả đến lấy."
            )

        locked.trang_thai_luu_hanh = TrangThaiLuuHanh.NGUNG_LUU_HANH
        locked.save(update_fields=["trang_thai_luu_hanh"])
        return locked


def _parse_batch_codes(raw_codes: str) -> list[str]:
    parts = [p.strip() for p in re.split(r"[\r\n,]+", raw_codes or "") if p.strip()]
    if not parts:
        raise BusinessRuleError("Vui lòng nhập ít nhất một mã bản sao.")

    seen = set()
    codes = []
    for raw in parts:
        code = _validate_code(raw, f"mã bản sao '{raw}'")
        if code in seen:
            raise BusinessRuleError(f"Mã bản sao '{code}' bị lặp trong danh sách nhập.")
        seen.add(code)
        codes.append(code)
    return codes


def add_copies(
    title: DauTaiLieu,
    *,
    raw_codes: str,
    vi_tri_luu_tru: str,
    ngay_nhap: date,
    trang_thai: str = TrangThaiBanSao.KHA_DUNG,
    ghi_chu: str | None = None,
) -> list[BanSao]:
    """UC-18: Thêm một hoặc nhiều bản sao (all-or-nothing theo UC-18 E4)."""
    if title.trang_thai_luu_hanh != TrangThaiLuuHanh.DANG_LUU_HANH:
        raise BusinessRuleError(
            "Không thể thêm bản sao cho tài liệu đã ngừng lưu hành."
        )
    if trang_thai not in ADDABLE_COPY_STATUSES:
        raise BusinessRuleError(
            "Trạng thái khởi tạo bản sao chỉ được chọn Khả dụng hoặc Chỉ đọc tại thư viện."
        )

    location = (vi_tri_luu_tru or "").strip()
    if not location:
        raise BusinessRuleError("Vui lòng nhập vị trí lưu trữ.")
    if not ngay_nhap:
        raise BusinessRuleError("Vui lòng nhập ngày nhập bản sao.")

    codes = _parse_batch_codes(raw_codes)
    existing = list(
        BanSao.objects.filter(ma_ban_sao__in=codes).values_list("ma_ban_sao", flat=True)
    )
    if existing:
        raise BusinessRuleError(
            f"Mã bản sao đã tồn tại: {', '.join(existing)}."
        )

    note = (ghi_chu or "").strip() or None
    now = timezone.now()
    instances = [
        BanSao(
            ma_ban_sao=code,
            dau_tai_lieu=title,
            vi_tri_luu_tru=location,
            ngay_nhap=ngay_nhap,
            trang_thai=trang_thai,
            ghi_chu=note,
            cap_nhat_luc=now,
        )
        for code in codes
    ]
    try:
        with transaction.atomic():
            return BanSao.objects.bulk_create(instances)
    except IntegrityError as exc:
        raise BusinessRuleError("Mã bản sao đã tồn tại.") from exc


def _parse_expected_timestamp(expected_updated_at) -> datetime:
    if isinstance(expected_updated_at, datetime):
        return expected_updated_at
    raw = (expected_updated_at or "").strip()
    if not raw:
        raise BusinessRuleError("Thiếu dấu thời gian kiểm tra đồng thời.")
    try:
        return datetime.fromisoformat(raw)
    except ValueError as exc:
        raise BusinessRuleError("Dấu thời gian cập nhật không hợp lệ.") from exc


def update_copy(
    copy: BanSao,
    *,
    vi_tri_luu_tru: str,
    trang_thai: str | None,
    ghi_chu: str | None,
    expected_updated_at,
) -> BanSao:
    """UC-19: Cập nhật bản sao kèm optimistic lock bằng cap_nhat_luc (E6)."""
    if copy.trang_thai == TrangThaiBanSao.DA_THU_HOI:
        raise BusinessRuleError("Bản sao đã thu hồi, không thể cập nhật.")

    location = (vi_tri_luu_tru or "").strip()
    if not location:
        raise BusinessRuleError("Vui lòng nhập vị trí lưu trữ.")
    expected_dt = _parse_expected_timestamp(expected_updated_at)

    if copy.trang_thai in LOCKED_TRANSACTION_COPY_STATUSES:
        if trang_thai and trang_thai != copy.trang_thai:
            raise BusinessRuleError(
                "Bản sao đang trong giao dịch, chưa thể đổi trạng thái."
            )
        new_status = copy.trang_thai
    else:
        if trang_thai not in MANUAL_COPY_STATUSES:
            raise BusinessRuleError(
                "Trạng thái này do nghiệp vụ đặt giữ, giao sách hoặc thu hồi cập nhật, không chọn thủ công."
            )
        new_status = trang_thai

    note = (ghi_chu or "").strip() or None
    now = timezone.now()
    with transaction.atomic():
        updated = (
            BanSao.objects.filter(pk=copy.pk, cap_nhat_luc=expected_dt)
            .exclude(trang_thai=TrangThaiBanSao.DA_THU_HOI)
            .update(
                vi_tri_luu_tru=location,
                trang_thai=new_status,
                ghi_chu=note,
                cap_nhat_luc=now,
            )
        )
        if updated == 0:
            raise BusinessRuleError(
                "Dữ liệu bản sao đã được người dùng khác cập nhật. Vui lòng tải lại thông tin mới nhất."
            )
    return BanSao.objects.select_related("dau_tai_lieu").get(pk=copy.pk)


def retire_copy(
    copy: BanSao,
    *,
    ly_do_thu_hoi: str,
    expected_updated_at,
) -> BanSao:
    """UC-21: Thu hồi bản sao (chuyển Đã thu hồi) kèm optimistic lock."""
    reason = (ly_do_thu_hoi or "").strip()
    if not reason:
        raise BusinessRuleError("Vui lòng nhập lý do thu hồi.")
    if copy.trang_thai == TrangThaiBanSao.DA_THU_HOI:
        raise BusinessRuleError("Bản sao đã được thu hồi trước đó.")
    if copy.trang_thai in LOCKED_TRANSACTION_COPY_STATUSES:
        raise BusinessRuleError(
            "Không thể thu hồi: bản sao đang trong giao dịch mượn hoặc đặt giữ."
        )

    expected_dt = _parse_expected_timestamp(expected_updated_at)
    now = timezone.now()
    with transaction.atomic():
        updated = (
            BanSao.objects.filter(pk=copy.pk, cap_nhat_luc=expected_dt)
            .exclude(
                trang_thai__in=(
                    TrangThaiBanSao.DA_THU_HOI,
                    TrangThaiBanSao.CHO_LAY,
                    TrangThaiBanSao.DANG_MUON,
                )
            )
            .update(
                trang_thai=TrangThaiBanSao.DA_THU_HOI,
                ly_do_thu_hoi=reason,
                ngay_thu_hoi=now,
                cap_nhat_luc=now,
            )
        )
        if updated == 0:
            raise BusinessRuleError(
                "Dữ liệu bản sao đã được người dùng khác cập nhật. Vui lòng tải lại thông tin mới nhất."
            )
    return BanSao.objects.select_related("dau_tai_lieu").get(pk=copy.pk)
