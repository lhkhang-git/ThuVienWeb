"""Views xác thực hai cổng, đăng xuất, đổi mật khẩu và trang tổng quan (UC-02, UC-03, UC-04)."""
from django.contrib import messages
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from library.auth import (
    authenticate_portal,
    login_user,
    logout_user,
    require_login,
)
from library.constants import (
    HAN_MUC_GIANG_VIEN,
    HAN_MUC_SINH_VIEN,
    LoaiDocGia,
    LoaiTaiKhoan,
    TrangThaiBanSao,
    TrangThaiDatGiu,
    TrangThaiLuuHanh,
    TrangThaiMuon,
    TrangThaiTaiKhoan,
)
from library.forms import ChangePasswordForm, LoginForm
from library.models import BanSao, DatGiu, DauTaiLieu, DocGia, LichSuMuonTra
from library.services.accounts import BusinessRuleError, change_password
from library.services.circulation import reader_active_usage


def home_redirect(request):
    if request.current_user is not None:
        return redirect("dashboard")
    return redirect("reader_login")


def _safe_next_url(request, default_url: str) -> str:
    candidate = request.POST.get("next") or request.GET.get("next") or ""
    if candidate and url_has_allowed_host_and_scheme(
        candidate,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return candidate
    return default_url


def _handle_portal_login(request, *, portal_type: str):
    if request.current_user is not None:
        return redirect("dashboard")

    is_staff_portal = portal_type == LoaiTaiKhoan.NHAN_VIEN
    form = LoginForm(request.POST or None)
    if is_staff_portal:
        form.fields["ten_dang_nhap"].label = "Tên đăng nhập nhân viên"
        form.fields["ten_dang_nhap"].widget.attrs[
            "placeholder"
        ] = "Mã giảng viên hoặc admin"
    else:
        form.fields["ten_dang_nhap"].label = "Mã số sinh viên / giảng viên"
        form.fields["ten_dang_nhap"].widget.attrs[
            "placeholder"
        ] = "Nhập MSSV hoặc MSGV"

    if request.method == "POST" and form.is_valid():
        username = form.cleaned_data["ten_dang_nhap"]
        password = form.cleaned_data["mat_khau"]
        user, err = authenticate_portal(portal_type, username, password)
        if err == "invalid_credentials":
            messages.error(request, "Tên đăng nhập hoặc mật khẩu không đúng.")
        elif err == "inactive":
            messages.error(
                request,
                "Tài khoản đã ở trạng thái Ngừng hoạt động. Vui lòng liên hệ thư viện.",
            )
        elif user is not None:
            login_user(request, user)
            if user.trang_thai_tai_khoan == TrangThaiTaiKhoan.KHOA_QUYEN_MUON:
                messages.warning(
                    request,
                    "Tài khoản đang bị khóa quyền mượn. Bạn chỉ có thể tra cứu và xem thông tin.",
                )
            else:
                messages.success(request, "Đăng nhập thành công.")
            return redirect(_safe_next_url(request, "/tong-quan/"))

    return render(
        request,
        "library/auth/login.html",
        {
            "form": form,
            "is_staff_portal": is_staff_portal,
            "next_url": request.GET.get("next", ""),
        },
    )


def reader_login_view(request):
    return _handle_portal_login(request, portal_type=LoaiTaiKhoan.DOC_GIA)


def staff_login_view(request):
    return _handle_portal_login(request, portal_type=LoaiTaiKhoan.NHAN_VIEN)


@require_POST
def logout_view(request):
    was_authenticated = request.current_user is not None
    login_target = logout_user(request)
    if was_authenticated:
        messages.info(request, "Bạn đã đăng xuất khỏi hệ thống.")
    return redirect(login_target)


@require_login
def change_password_view(request):
    form = ChangePasswordForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            change_password(
                request.current_user,
                form.cleaned_data["mat_khau_hien_tai"],
                form.cleaned_data["mat_khau_moi"],
                form.cleaned_data["xac_nhan_mat_khau"],
            )
        except BusinessRuleError as exc:
            messages.error(request, str(exc))
        else:
            messages.success(request, "Đổi mật khẩu thành công.")
            return redirect("dashboard")

    return render(request, "library/auth/change_password.html", {"form": form})


@require_login
def dashboard_view(request):
    user = request.current_user
    context = {"active_nav": "dashboard"}
    if not user.is_staff_account:
        doc_gia = user.doc_gia
        han_muc = (
            HAN_MUC_GIANG_VIEN
            if doc_gia.loai_doc_gia == LoaiDocGia.GIANG_VIEN
            else HAN_MUC_SINH_VIEN
        )
        active_usage = reader_active_usage(doc_gia)
        active_holds_count = DatGiu.objects.filter(
            doc_gia=doc_gia, trang_thai=TrangThaiDatGiu.CHO_LAY
        ).count()
        active_loans_count = LichSuMuonTra.objects.filter(
            doc_gia=doc_gia, trang_thai=TrangThaiMuon.DANG_MUON
        ).count()
        context.update(
            {
                "doc_gia": doc_gia,
                "han_muc_muon": han_muc,
                "active_usage": active_usage,
                "active_holds_count": active_holds_count,
                "active_loans_count": active_loans_count,
            }
        )
    else:
        context["stats"] = {
            "titles_active": DauTaiLieu.objects.filter(
                trang_thai_luu_hanh=TrangThaiLuuHanh.DANG_LUU_HANH
            ).count(),
            "copies_available": BanSao.objects.filter(
                trang_thai=TrangThaiBanSao.KHA_DUNG
            ).count(),
            "active_loans": LichSuMuonTra.objects.filter(
                trang_thai=TrangThaiMuon.DANG_MUON
            ).count(),
            "pending_holds": DatGiu.objects.filter(
                trang_thai=TrangThaiDatGiu.CHO_LAY
            ).count(),
            "active_readers": DocGia.objects.filter(
                nguoi_dung__trang_thai_tai_khoan=TrangThaiTaiKhoan.DANG_HOAT_DONG
            ).count(),
        }
    return render(request, "library/dashboard.html", context)
