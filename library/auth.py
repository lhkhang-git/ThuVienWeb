"""Xác thực hai cổng (Độc giả / Nhân viên), quản lý phiên và kiểm soát truy cập theo vai trò (RBAC)."""
from functools import wraps
from urllib.parse import quote

from django.shortcuts import redirect, render
from django.utils import timezone

from library.constants import (
    LoaiTaiKhoan,
    TrangThaiTaiKhoan,
    TrangThaiThongBao,
    VaiTroNhanVien,
)
from library.models import NguoiDung, ThongBao

SESSION_USER_KEY = "auth_user_id"


def _login_url_for_path(path: str) -> str:
    if path.startswith(
        ("/doc-gia", "/nhan-vien", "/staff", "/tai-lieu", "/ban-sao", "/luu-thong", "/kiem-ke", "/bao-cao")
    ):
        return "/staff/login/"
    return "/login/"


class CurrentUserMiddleware:
    """Nạp người dùng đang đăng nhập vào request và tự động hủy phiên nếu tài khoản bị vô hiệu hóa."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.current_user = None
        request.current_role = None

        user_id = request.session.get(SESSION_USER_KEY)
        if user_id is not None:
            user = (
                NguoiDung.objects.select_related("doc_gia", "nhan_vien")
                .filter(pk=user_id)
                .first()
            )
            if (
                user is not None
                and user.trang_thai_tai_khoan != TrangThaiTaiKhoan.NGUNG_HOAT_DONG
                and _has_valid_profile(user)
            ):
                request.current_user = user
                request.current_role = user.vai_tro
            else:
                request.session.flush()

        return self.get_response(request)


def _has_valid_profile(user: NguoiDung) -> bool:
    if user.loai_tai_khoan == LoaiTaiKhoan.NHAN_VIEN:
        return hasattr(user, "nhan_vien")
    return hasattr(user, "doc_gia")


def authenticate_portal(loai_tai_khoan: str, ten_dang_nhap: str, raw_password: str):
    """Xác thực theo cổng đăng nhập (RB-01 cho phép trùng ten_dang_nhap giữa Độc giả và Nhân viên)."""
    username = (ten_dang_nhap or "").strip()
    if not username or not raw_password:
        return None, "missing_fields"

    user = (
        NguoiDung.objects.select_related("doc_gia", "nhan_vien")
        .filter(loai_tai_khoan=loai_tai_khoan, ten_dang_nhap=username)
        .first()
    )
    if user is None or not user.check_password(raw_password) or not _has_valid_profile(user):
        return None, "invalid_credentials"

    if user.trang_thai_tai_khoan == TrangThaiTaiKhoan.NGUNG_HOAT_DONG:
        return None, "inactive"

    user.dang_nhap_gan_nhat = timezone.now()
    user.save(update_fields=["dang_nhap_gan_nhat"])
    return user, None


def login_user(request, user: NguoiDung) -> None:
    """Xoay session key để chống session fixation và lưu user vào session."""
    request.session.cycle_key()
    request.session[SESSION_USER_KEY] = user.ma_nguoi_dung
    request.current_user = user
    request.current_role = user.vai_tro


def logout_user(request) -> str:
    """Hủy phiên hiện tại và trả về URL đăng nhập phù hợp."""
    was_staff = bool(request.current_user and request.current_user.is_staff_account)
    request.session.flush()
    request.current_user = None
    request.current_role = None
    return "/staff/login/" if was_staff else "/login/"


def require_login(view_func):
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if request.current_user is None:
            login_url = _login_url_for_path(request.path)
            return redirect(f"{login_url}?next={quote(request.get_full_path())}")
        return view_func(request, *args, **kwargs)

    return _wrapped


def require_roles(*allowed_roles: str):
    def _decorator(view_func):
        @wraps(view_func)
        def _wrapped(request, *args, **kwargs):
            if request.current_user is None:
                login_url = _login_url_for_path(request.path)
                return redirect(f"{login_url}?next={quote(request.get_full_path())}")
            if request.current_role not in allowed_roles:
                return render(
                    request,
                    "library/403.html",
                    {"allowed_roles": allowed_roles},
                    status=403,
                )
            return view_func(request, *args, **kwargs)

        return _wrapped

    return _decorator


def auth_context(request):
    user = getattr(request, "current_user", None)
    role = getattr(request, "current_role", None)
    unread_count = 0
    if user is not None and not user.is_staff_account and hasattr(user, "doc_gia"):
        unread_count = ThongBao.objects.filter(
            doc_gia=user.doc_gia, trang_thai=TrangThaiThongBao.CHUA_DOC
        ).count()
    return {
        "current_user": user,
        "current_role": role,
        "is_staff_user": bool(user and user.is_staff_account),
        "is_reader_user": bool(user and not user.is_staff_account),
        "is_admin_user": role == VaiTroNhanVien.QUAN_TRI_VIEN,
        "can_manage_readers": role
        in (VaiTroNhanVien.THU_THU, VaiTroNhanVien.QUAN_TRI_VIEN),
        "can_search_catalog": role
        in (
            LoaiTaiKhoan.DOC_GIA,
            VaiTroNhanVien.THU_THU,
            VaiTroNhanVien.QUAN_TRI_VIEN,
        ),
        "can_manage_catalog": role
        in (
            VaiTroNhanVien.QUAN_LY_THU_VIEN,
            VaiTroNhanVien.QUAN_TRI_VIEN,
        ),
        "can_circulation": role
        in (VaiTroNhanVien.THU_THU, VaiTroNhanVien.QUAN_TRI_VIEN),
        "can_inventory": role
        in (VaiTroNhanVien.QUAN_LY_THU_VIEN, VaiTroNhanVien.QUAN_TRI_VIEN),
        "can_reports": role
        in (VaiTroNhanVien.QUAN_LY_THU_VIEN, VaiTroNhanVien.QUAN_TRI_VIEN),
        "unread_notification_count": unread_count,
        "is_reader_locked": bool(
            user
            and not user.is_staff_account
            and user.trang_thai_tai_khoan == TrangThaiTaiKhoan.KHOA_QUYEN_MUON
        ),
    }
