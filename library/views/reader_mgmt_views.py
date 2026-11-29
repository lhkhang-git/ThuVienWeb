"""Views quản lý tài khoản độc giả (UC-01, UC-05) cho Thủ thư và Quản trị viên."""
from django.contrib import messages
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from library.auth import require_roles
from library.constants import TrangThaiBoiThuong, TrangThaiTaiKhoan, VaiTroNhanVien
from library.forms import (
    LockReaderForm,
    ReaderCreateForm,
    ReaderUpdateForm,
    ResetPasswordForm,
)
from library.models import BoiThuong, DocGia
from library.services.accounts import (
    BusinessRuleError,
    create_reader,
    lock_reader,
    reset_reader_password,
    unlock_reader,
    update_reader,
)

ALLOWED_ROLES = (VaiTroNhanVien.THU_THU, VaiTroNhanVien.QUAN_TRI_VIEN)


@require_roles(*ALLOWED_ROLES)
def reader_list_view(request):
    q = (request.GET.get("q") or "").strip()
    status_filter = (request.GET.get("trang_thai") or "").strip()

    readers = DocGia.objects.select_related("nguoi_dung").order_by(
        "-nguoi_dung__ngay_tao", "ma_so_sv_gv"
    )
    if q:
        readers = readers.filter(
            Q(ma_so_sv_gv__icontains=q) | Q(nguoi_dung__ho_ten__icontains=q)
        )
    if status_filter:
        readers = readers.filter(nguoi_dung__trang_thai_tai_khoan=status_filter)

    return render(
        request,
        "library/readers/list.html",
        {
            "readers": readers,
            "q": q,
            "status_filter": status_filter,
            "status_choices": TrangThaiTaiKhoan.choices,
            "active_nav": "readers",
        },
    )


@require_roles(*ALLOWED_ROLES)
def reader_create_view(request):
    form = ReaderCreateForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            doc_gia = create_reader(
                ma_so_sv_gv=form.cleaned_data["ma_so_sv_gv"],
                ho_ten=form.cleaned_data["ho_ten"],
                khoa_don_vi=form.cleaned_data["khoa_don_vi"],
                loai_doc_gia=form.cleaned_data["loai_doc_gia"],
                mat_khau_ban_dau=form.cleaned_data["mat_khau_ban_dau"],
                so_dien_thoai=form.cleaned_data["so_dien_thoai"],
            )
        except BusinessRuleError as exc:
            messages.error(request, str(exc))
        else:
            messages.success(
                request,
                f"Tạo tài khoản độc giả '{doc_gia.ma_so_sv_gv}' thành công.",
            )
            return redirect("reader_detail", pk=doc_gia.pk)

    return render(
        request,
        "library/readers/form.html",
        {"form": form, "mode": "create", "active_nav": "readers"},
    )


def _reader_detail_context(doc_gia, *, lock_form=None, reset_form=None):
    unpaid_comp_count = BoiThuong.objects.filter(
        vi_pham__lich_su__doc_gia=doc_gia,
        trang_thai=TrangThaiBoiThuong.CHUA_HOAN_TAT,
    ).count()
    return {
        "doc_gia": doc_gia,
        "is_inactive": (
            doc_gia.nguoi_dung.trang_thai_tai_khoan
            == TrangThaiTaiKhoan.NGUNG_HOAT_DONG
        ),
        "is_locked": (
            doc_gia.nguoi_dung.trang_thai_tai_khoan
            == TrangThaiTaiKhoan.KHOA_QUYEN_MUON
        ),
        "unpaid_comp_count": unpaid_comp_count,
        "lock_form": lock_form or LockReaderForm(),
        "reset_form": reset_form or ResetPasswordForm(),
        "active_nav": "readers",
    }


@require_roles(*ALLOWED_ROLES)
def reader_detail_view(request, pk: int):
    doc_gia = get_object_or_404(DocGia.objects.select_related("nguoi_dung"), pk=pk)
    return render(
        request,
        "library/readers/detail.html",
        _reader_detail_context(doc_gia),
    )


@require_roles(*ALLOWED_ROLES)
def reader_update_view(request, pk: int):
    doc_gia = get_object_or_404(DocGia.objects.select_related("nguoi_dung"), pk=pk)
    if doc_gia.nguoi_dung.trang_thai_tai_khoan == TrangThaiTaiKhoan.NGUNG_HOAT_DONG:
        messages.error(
            request,
            "Tài khoản đang ở trạng thái Ngừng hoạt động, chỉ được xem hồ sơ.",
        )
        return redirect("reader_detail", pk=doc_gia.pk)

    initial = {
        "ho_ten": doc_gia.nguoi_dung.ho_ten,
        "loai_doc_gia": doc_gia.loai_doc_gia,
        "khoa_don_vi": doc_gia.khoa_don_vi,
        "so_dien_thoai": doc_gia.nguoi_dung.so_dien_thoai or "",
    }
    form = ReaderUpdateForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        try:
            update_reader(
                doc_gia,
                ho_ten=form.cleaned_data["ho_ten"],
                khoa_don_vi=form.cleaned_data["khoa_don_vi"],
                loai_doc_gia=form.cleaned_data["loai_doc_gia"],
                so_dien_thoai=form.cleaned_data["so_dien_thoai"],
            )
        except BusinessRuleError as exc:
            messages.error(request, str(exc))
        else:
            messages.success(request, "Cập nhật hồ sơ độc giả thành công.")
            return redirect("reader_detail", pk=doc_gia.pk)

    return render(
        request,
        "library/readers/form.html",
        {
            "form": form,
            "mode": "update",
            "doc_gia": doc_gia,
            "active_nav": "readers",
        },
    )


@require_roles(*ALLOWED_ROLES)
@require_POST
def reader_lock_view(request, pk: int):
    doc_gia = get_object_or_404(DocGia.objects.select_related("nguoi_dung"), pk=pk)
    form = LockReaderForm(request.POST)
    if not form.is_valid():
        for errs in form.errors.values():
            messages.error(request, errs[0])
        return redirect("reader_detail", pk=doc_gia.pk)

    try:
        lock_reader(doc_gia, ly_do_khoa=form.cleaned_data["ly_do_khoa"])
    except BusinessRuleError as exc:
        messages.error(request, str(exc))
    else:
        messages.success(request, "Đã khóa quyền mượn của độc giả.")
    return redirect("reader_detail", pk=doc_gia.pk)


@require_roles(*ALLOWED_ROLES)
@require_POST
def reader_unlock_view(request, pk: int):
    doc_gia = get_object_or_404(DocGia.objects.select_related("nguoi_dung"), pk=pk)
    try:
        unlock_reader(doc_gia)
    except BusinessRuleError as exc:
        messages.error(request, str(exc))
    else:
        messages.success(request, "Đã mở khóa quyền mượn cho độc giả.")
    return redirect("reader_detail", pk=doc_gia.pk)


@require_roles(*ALLOWED_ROLES)
@require_POST
def reader_reset_password_view(request, pk: int):
    doc_gia = get_object_or_404(DocGia.objects.select_related("nguoi_dung"), pk=pk)
    form = ResetPasswordForm(request.POST)
    if not form.is_valid():
        for errs in form.errors.values():
            messages.error(request, errs[0])
        return redirect("reader_detail", pk=doc_gia.pk)

    try:
        reset_reader_password(doc_gia, new_password=form.cleaned_data["mat_khau_moi"])
    except BusinessRuleError as exc:
        messages.error(request, str(exc))
    else:
        messages.success(
            request,
            f"Đã cấp lại mật khẩu mới cho độc giả '{doc_gia.ma_so_sv_gv}'.",
        )
    return redirect("reader_detail", pk=doc_gia.pk)
