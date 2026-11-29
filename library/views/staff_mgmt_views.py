"""Views quản lý tài khoản nhân viên và xem phân quyền (UC-23, UC-24) cho Quản trị viên."""
from django.contrib import messages
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from library.auth import require_roles
from library.constants import ROLE_PERMISSIONS, TrangThaiTaiKhoan, VaiTroNhanVien
from library.forms import ChangeStaffRoleForm, ResetPasswordForm, StaffCreateForm
from library.models import NhanVien
from library.services.accounts import (
    BusinessRuleError,
    change_staff_role,
    create_staff,
    deactivate_staff,
    reset_staff_password,
)

ADMIN_ONLY = (VaiTroNhanVien.QUAN_TRI_VIEN,)
STAFF_STATUS_CHOICES = [
    (TrangThaiTaiKhoan.DANG_HOAT_DONG, TrangThaiTaiKhoan.DANG_HOAT_DONG.label),
    (TrangThaiTaiKhoan.NGUNG_HOAT_DONG, TrangThaiTaiKhoan.NGUNG_HOAT_DONG.label),
]


def _permissions_for_role(vai_tro: str) -> dict | None:
    for entry in ROLE_PERMISSIONS:
        if entry["vai_tro"] == vai_tro:
            return entry
    return None


@require_roles(*ADMIN_ONLY)
def staff_list_view(request):
    q = (request.GET.get("q") or "").strip()
    role_filter = (request.GET.get("vai_tro") or "").strip()
    status_filter = (request.GET.get("trang_thai") or "").strip()

    staff_members = NhanVien.objects.select_related("nguoi_dung").order_by(
        "nguoi_dung__ten_dang_nhap"
    )
    if q:
        staff_members = staff_members.filter(
            Q(nguoi_dung__ten_dang_nhap__icontains=q)
            | Q(nguoi_dung__ho_ten__icontains=q)
        )
    if role_filter:
        staff_members = staff_members.filter(vai_tro=role_filter)
    if status_filter:
        staff_members = staff_members.filter(
            nguoi_dung__trang_thai_tai_khoan=status_filter
        )

    return render(
        request,
        "library/staff/list.html",
        {
            "staff_members": staff_members,
            "q": q,
            "role_filter": role_filter,
            "status_filter": status_filter,
            "role_choices": VaiTroNhanVien.choices,
            "status_choices": STAFF_STATUS_CHOICES,
            "active_nav": "staff",
        },
    )


@require_roles(*ADMIN_ONLY)
def staff_create_view(request):
    form = StaffCreateForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            staff = create_staff(
                ten_dang_nhap=form.cleaned_data["ten_dang_nhap"],
                ho_ten=form.cleaned_data["ho_ten"],
                vai_tro=form.cleaned_data["vai_tro"],
                mat_khau_ban_dau=form.cleaned_data["mat_khau_ban_dau"],
                so_dien_thoai=form.cleaned_data["so_dien_thoai"],
            )
        except BusinessRuleError as exc:
            messages.error(request, str(exc))
        else:
            messages.success(
                request,
                f"Đã tạo tài khoản nhân viên '{staff.nguoi_dung.ten_dang_nhap}'.",
            )
            return redirect("staff_detail", pk=staff.pk)

    return render(
        request,
        "library/staff/form.html",
        {"form": form, "active_nav": "staff"},
    )


@require_roles(*ADMIN_ONLY)
def staff_detail_view(request, pk: int):
    staff = get_object_or_404(NhanVien.objects.select_related("nguoi_dung"), pk=pk)
    role_form = ChangeStaffRoleForm(initial={"vai_tro": staff.vai_tro})
    reset_form = ResetPasswordForm()
    return render(
        request,
        "library/staff/detail.html",
        {
            "staff": staff,
            "role_info": _permissions_for_role(staff.vai_tro),
            "role_form": role_form,
            "reset_form": reset_form,
            "is_self": request.current_user.pk == staff.nguoi_dung_id,
            "is_inactive": (
                staff.nguoi_dung.trang_thai_tai_khoan
                == TrangThaiTaiKhoan.NGUNG_HOAT_DONG
            ),
            "active_nav": "staff",
        },
    )


@require_roles(*ADMIN_ONLY)
@require_POST
def staff_change_role_view(request, pk: int):
    staff = get_object_or_404(NhanVien.objects.select_related("nguoi_dung"), pk=pk)
    form = ChangeStaffRoleForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Vai trò được chọn không hợp lệ.")
        return redirect("staff_detail", pk=staff.pk)

    try:
        change_staff_role(
            request.current_user,
            staff,
            vai_tro_moi=form.cleaned_data["vai_tro"],
        )
    except BusinessRuleError as exc:
        messages.error(request, str(exc))
    else:
        messages.success(
            request,
            f"Đã đổi vai trò nhân viên '{staff.nguoi_dung.ten_dang_nhap}' sang {staff.vai_tro}.",
        )
    return redirect("staff_detail", pk=staff.pk)


@require_roles(*ADMIN_ONLY)
@require_POST
def staff_deactivate_view(request, pk: int):
    staff = get_object_or_404(NhanVien.objects.select_related("nguoi_dung"), pk=pk)
    try:
        deactivate_staff(request.current_user, staff)
    except BusinessRuleError as exc:
        messages.error(request, str(exc))
    else:
        messages.success(
            request,
            f"Đã vô hiệu hóa tài khoản '{staff.nguoi_dung.ten_dang_nhap}'.",
        )
    return redirect("staff_detail", pk=staff.pk)


@require_roles(*ADMIN_ONLY)
@require_POST
def staff_reset_password_view(request, pk: int):
    staff = get_object_or_404(NhanVien.objects.select_related("nguoi_dung"), pk=pk)
    form = ResetPasswordForm(request.POST)
    if not form.is_valid():
        for errs in form.errors.values():
            messages.error(request, errs[0])
        return redirect("staff_detail", pk=staff.pk)

    try:
        reset_staff_password(staff, new_password=form.cleaned_data["mat_khau_moi"])
    except BusinessRuleError as exc:
        messages.error(request, str(exc))
    else:
        messages.success(
            request,
            f"Đã cấp lại mật khẩu mới cho nhân viên '{staff.nguoi_dung.ten_dang_nhap}'.",
        )
    return redirect("staff_detail", pk=staff.pk)


@require_roles(*ADMIN_ONLY)
def role_matrix_view(request):
    return render(
        request,
        "library/staff/role_matrix.html",
        {
            "role_permissions": ROLE_PERMISSIONS,
            "active_nav": "role_matrix",
        },
    )
