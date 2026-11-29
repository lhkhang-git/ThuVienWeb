"""Dịch vụ nghiệp vụ quản lý tài khoản, mật khẩu và phân quyền (UC-01..UC-05, UC-23)."""
from django.db import IntegrityError, transaction
from django.utils import timezone

from library.constants import (
    DO_DAI_MAT_KHAU_TOI_THIEU,
    LoaiTaiKhoan,
    LoaiThongBao,
    TrangThaiBoiThuong,
    TrangThaiTaiKhoan,
    VaiTroNhanVien,
)
from library.models import BoiThuong, DocGia, NguoiDung, NhanVien, ThongBao


class BusinessRuleError(Exception):
    """Lỗi vi phạm quy tắc nghiệp vụ hiển thị trực tiếp cho người dùng."""


def validate_password_policy(raw_password: str) -> None:
    if not raw_password or len(raw_password) < DO_DAI_MAT_KHAU_TOI_THIEU:
        raise BusinessRuleError(
            f"Mật khẩu phải có ít nhất {DO_DAI_MAT_KHAU_TOI_THIEU} ký tự."
        )


def change_password(
    user: NguoiDung,
    current_password: str,
    new_password: str,
    confirm_password: str,
) -> None:
    """UC-04: Đổi mật khẩu của tài khoản đang đăng nhập."""
    if not current_password or not new_password or not confirm_password:
        raise BusinessRuleError("Vui lòng nhập đầy đủ thông tin mật khẩu.")
    if new_password != confirm_password:
        raise BusinessRuleError("Mật khẩu mới và xác nhận mật khẩu mới không khớp.")
    validate_password_policy(new_password)
    if not user.check_password(current_password):
        raise BusinessRuleError("Mật khẩu hiện tại không đúng.")

    user.set_password(new_password)
    user.save(update_fields=["mat_khau_bam"])


def create_reader(
    *,
    ma_so_sv_gv: str,
    ho_ten: str,
    khoa_don_vi: str,
    loai_doc_gia: str,
    mat_khau_ban_dau: str,
    so_dien_thoai: str | None = None,
) -> DocGia:
    """UC-01: Thủ thư (hoặc Quản trị viên) tạo tài khoản độc giả tại quầy."""
    code = (ma_so_sv_gv or "").strip()
    name = (ho_ten or "").strip()
    dept = (khoa_don_vi or "").strip()
    phone = (so_dien_thoai or "").strip() or None

    if not code or not name or not dept or not loai_doc_gia or not mat_khau_ban_dau:
        raise BusinessRuleError("Vui lòng nhập đầy đủ các trường bắt buộc.")

    validate_password_policy(mat_khau_ban_dau)

    if (
        NguoiDung.objects.filter(
            loai_tai_khoan=LoaiTaiKhoan.DOC_GIA,
            ten_dang_nhap=code,
        ).exists()
        or DocGia.objects.filter(ma_so_sv_gv=code).exists()
    ):
        raise BusinessRuleError("Tài khoản đã tồn tại.")

    try:
        with transaction.atomic():
            user = NguoiDung(
                loai_tai_khoan=LoaiTaiKhoan.DOC_GIA,
                ten_dang_nhap=code,
                ho_ten=name,
                so_dien_thoai=phone,
                trang_thai_tai_khoan=TrangThaiTaiKhoan.DANG_HOAT_DONG,
            )
            user.set_password(mat_khau_ban_dau)
            user.save()

            doc_gia = DocGia.objects.create(
                nguoi_dung=user,
                ma_so_sv_gv=code,
                loai_doc_gia=loai_doc_gia,
                khoa_don_vi=dept,
                diem_uy_tin=100,
                ngay_dat_lai_diem=timezone.localdate(),
            )
            return doc_gia
    except IntegrityError as exc:
        raise BusinessRuleError("Tài khoản đã tồn tại.") from exc


def _ensure_reader_mutable(doc_gia: DocGia) -> None:
    if doc_gia.nguoi_dung.trang_thai_tai_khoan == TrangThaiTaiKhoan.NGUNG_HOAT_DONG:
        raise BusinessRuleError(
            "Tài khoản đang ở trạng thái Ngừng hoạt động, chỉ được xem hồ sơ."
        )


def update_reader(
    doc_gia: DocGia,
    *,
    ho_ten: str,
    khoa_don_vi: str,
    loai_doc_gia: str,
    so_dien_thoai: str | None = None,
) -> DocGia:
    """UC-05 A1: Cập nhật thông tin hồ sơ độc giả."""
    _ensure_reader_mutable(doc_gia)
    name = (ho_ten or "").strip()
    dept = (khoa_don_vi or "").strip()
    phone = (so_dien_thoai or "").strip() or None
    if not name or not dept or not loai_doc_gia:
        raise BusinessRuleError("Vui lòng nhập đầy đủ các trường bắt buộc.")

    with transaction.atomic():
        user = doc_gia.nguoi_dung
        user.ho_ten = name
        user.so_dien_thoai = phone
        user.save(update_fields=["ho_ten", "so_dien_thoai"])

        doc_gia.khoa_don_vi = dept
        doc_gia.loai_doc_gia = loai_doc_gia
        doc_gia.save(update_fields=["khoa_don_vi", "loai_doc_gia"])
    return doc_gia


def lock_reader(doc_gia: DocGia, *, ly_do_khoa: str) -> DocGia:
    """UC-05 A2: Khóa quyền mượn của độc giả và ghi thông báo trong hệ thống."""
    _ensure_reader_mutable(doc_gia)
    reason = (ly_do_khoa or "").strip()
    if not reason:
        raise BusinessRuleError("Vui lòng nhập lý do khóa quyền mượn.")
    if doc_gia.nguoi_dung.trang_thai_tai_khoan == TrangThaiTaiKhoan.KHOA_QUYEN_MUON:
        raise BusinessRuleError("Tài khoản đã ở trạng thái Khóa quyền mượn.")

    with transaction.atomic():
        user = doc_gia.nguoi_dung
        user.trang_thai_tai_khoan = TrangThaiTaiKhoan.KHOA_QUYEN_MUON
        user.save(update_fields=["trang_thai_tai_khoan"])

        doc_gia.ly_do_khoa = reason
        doc_gia.save(update_fields=["ly_do_khoa"])

        ThongBao.objects.create(
            doc_gia=doc_gia,
            tieu_de="Tài khoản bị khóa quyền mượn",
            noi_dung=f"Quyền mượn tài liệu của bạn đã bị khóa. Lý do: {reason}.",
            loai_thong_bao=LoaiThongBao.KHOA_MO_KHOA,
        )
    return doc_gia


def unlock_reader(doc_gia: DocGia) -> DocGia:
    """UC-05 A3, RB-12, RB-14: Mở khóa quyền mượn khi điểm > 0 và không còn bồi thường chưa hoàn tất."""
    _ensure_reader_mutable(doc_gia)
    if doc_gia.nguoi_dung.trang_thai_tai_khoan != TrangThaiTaiKhoan.KHOA_QUYEN_MUON:
        raise BusinessRuleError("Tài khoản hiện không ở trạng thái Khóa quyền mượn.")
    if doc_gia.diem_uy_tin <= 0:
        raise BusinessRuleError(
            "Không thể mở khóa quyền mượn khi điểm uy tín bằng 0."
        )
    if BoiThuong.objects.filter(
        vi_pham__lich_su__doc_gia=doc_gia,
        trang_thai=TrangThaiBoiThuong.CHUA_HOAN_TAT,
    ).exists():
        raise BusinessRuleError(
            "Không thể mở khóa quyền mượn khi độc giả còn nghĩa vụ bồi thường chưa hoàn tất."
        )

    with transaction.atomic():
        user = doc_gia.nguoi_dung
        user.trang_thai_tai_khoan = TrangThaiTaiKhoan.DANG_HOAT_DONG
        user.save(update_fields=["trang_thai_tai_khoan"])

        doc_gia.ly_do_khoa = None
        doc_gia.save(update_fields=["ly_do_khoa"])

        ThongBao.objects.create(
            doc_gia=doc_gia,
            tieu_de="Tài khoản đã được mở khóa quyền mượn",
            noi_dung="Quyền mượn tài liệu của bạn đã được Thủ thư mở khóa.",
            loai_thong_bao=LoaiThongBao.KHOA_MO_KHOA,
        )
    return doc_gia


def reset_reader_password(doc_gia: DocGia, *, new_password: str) -> None:
    """UC-05 A4: Cấp lại mật khẩu cho độc giả khi quên."""
    _ensure_reader_mutable(doc_gia)
    validate_password_policy(new_password)
    user = doc_gia.nguoi_dung
    user.set_password(new_password)
    user.save(update_fields=["mat_khau_bam"])


def _active_admin_count(exclude_user_id: int | None = None) -> int:
    qs = NhanVien.objects.filter(
        vai_tro=VaiTroNhanVien.QUAN_TRI_VIEN,
        nguoi_dung__trang_thai_tai_khoan=TrangThaiTaiKhoan.DANG_HOAT_DONG,
    )
    if exclude_user_id is not None:
        qs = qs.exclude(nguoi_dung_id=exclude_user_id)
    return qs.count()


def create_staff(
    *,
    ten_dang_nhap: str,
    ho_ten: str,
    vai_tro: str,
    mat_khau_ban_dau: str,
    so_dien_thoai: str | None = None,
) -> NhanVien:
    """UC-23: Quản trị viên tạo tài khoản nhân viên và gán vai trò."""
    username = (ten_dang_nhap or "").strip()
    name = (ho_ten or "").strip()
    phone = (so_dien_thoai or "").strip() or None

    if not username or not name or not vai_tro or not mat_khau_ban_dau:
        raise BusinessRuleError("Vui lòng nhập đầy đủ thông tin bắt buộc.")
    validate_password_policy(mat_khau_ban_dau)

    if NguoiDung.objects.filter(
        loai_tai_khoan=LoaiTaiKhoan.NHAN_VIEN,
        ten_dang_nhap=username,
    ).exists():
        raise BusinessRuleError("Tên đăng nhập nhân viên đã tồn tại.")

    try:
        with transaction.atomic():
            user = NguoiDung(
                loai_tai_khoan=LoaiTaiKhoan.NHAN_VIEN,
                ten_dang_nhap=username,
                ho_ten=name,
                so_dien_thoai=phone,
                trang_thai_tai_khoan=TrangThaiTaiKhoan.DANG_HOAT_DONG,
            )
            user.set_password(mat_khau_ban_dau)
            user.save()

            nhan_vien = NhanVien.objects.create(
                nguoi_dung=user,
                vai_tro=vai_tro,
                ngay_gan_vai_tro=timezone.localdate(),
            )
            return nhan_vien
    except IntegrityError as exc:
        raise BusinessRuleError("Tên đăng nhập nhân viên đã tồn tại.") from exc


def change_staff_role(
    actor: NguoiDung,
    staff: NhanVien,
    *,
    vai_tro_moi: str,
) -> NhanVien:
    """UC-23 A1, RB-18: Đổi vai trò nhân viên, cấm tự đổi hoặc làm mất Quản trị viên cuối cùng."""
    if actor.pk == staff.nguoi_dung_id:
        raise BusinessRuleError(
            "Quản trị viên không được tự đổi vai trò của chính mình."
        )
    if staff.nguoi_dung.trang_thai_tai_khoan == TrangThaiTaiKhoan.NGUNG_HOAT_DONG:
        raise BusinessRuleError(
            "Không thể đổi vai trò cho tài khoản đã Ngừng hoạt động."
        )
    if (
        staff.vai_tro == VaiTroNhanVien.QUAN_TRI_VIEN
        and vai_tro_moi != VaiTroNhanVien.QUAN_TRI_VIEN
        and _active_admin_count(exclude_user_id=staff.nguoi_dung_id) == 0
    ):
        raise BusinessRuleError(
            "Hệ thống luôn phải còn ít nhất một Quản trị viên đang hoạt động."
        )

    staff.vai_tro = vai_tro_moi
    staff.ngay_gan_vai_tro = timezone.localdate()
    staff.save(update_fields=["vai_tro", "ngay_gan_vai_tro"])
    return staff


def deactivate_staff(actor: NguoiDung, staff: NhanVien) -> NhanVien:
    """UC-23 A2, RB-18: Vô hiệu hóa tài khoản nhân viên (xóa logic)."""
    if actor.pk == staff.nguoi_dung_id:
        raise BusinessRuleError(
            "Quản trị viên không được tự vô hiệu hóa tài khoản của chính mình."
        )
    if staff.nguoi_dung.trang_thai_tai_khoan == TrangThaiTaiKhoan.NGUNG_HOAT_DONG:
        raise BusinessRuleError("Tài khoản nhân viên này đã Ngừng hoạt động.")
    if (
        staff.vai_tro == VaiTroNhanVien.QUAN_TRI_VIEN
        and _active_admin_count(exclude_user_id=staff.nguoi_dung_id) == 0
    ):
        raise BusinessRuleError(
            "Hệ thống luôn phải còn ít nhất một Quản trị viên đang hoạt động."
        )

    user = staff.nguoi_dung
    user.trang_thai_tai_khoan = TrangThaiTaiKhoan.NGUNG_HOAT_DONG
    user.save(update_fields=["trang_thai_tai_khoan"])
    return staff


def reset_staff_password(staff: NhanVien, *, new_password: str) -> None:
    """UC-23 A3: Cấp lại mật khẩu cho nhân viên khi quên."""
    if staff.nguoi_dung.trang_thai_tai_khoan == TrangThaiTaiKhoan.NGUNG_HOAT_DONG:
        raise BusinessRuleError(
            "Tài khoản đã Ngừng hoạt động, không thể cấp lại mật khẩu."
        )
    validate_password_policy(new_password)
    user = staff.nguoi_dung
    user.set_password(new_password)
    user.save(update_fields=["mat_khau_bam"])
