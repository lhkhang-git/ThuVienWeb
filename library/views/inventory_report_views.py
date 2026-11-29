"""Views kiểm kê tài liệu và báo cáo thống kê (UC-22, UC-25)."""
from datetime import date

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from library.auth import require_roles
from library.constants import TrangThaiBanSao, TrangThaiBienBan, VaiTroNhanVien
from library.forms import InventoryScanForm, InventoryStartForm
from library.models import BienBanKiemKe, ChiTietKiemKe
from library.services.accounts import BusinessRuleError
from library.services.inventory import (
    cancel_inventory,
    confirm_inventory,
    get_scope_copies,
    scan_inventory_copy,
    start_inventory,
)
from library.services.reports import build_bc01, build_bc02, build_bc03, build_bc04

MANAGER_AND_ADMIN = (
    VaiTroNhanVien.QUAN_LY_THU_VIEN,
    VaiTroNhanVien.QUAN_TRI_VIEN,
)


# ==================== UC-22: Kiểm kê tài liệu ====================


@require_roles(*MANAGER_AND_ADMIN)
def inventory_list_view(request):
    audits = BienBanKiemKe.objects.select_related("nhan_vien__nguoi_dung").order_by(
        "-ngay_kiem_ke", "-ma_bien_ban"
    )
    return render(
        request,
        "library/inventory/list.html",
        {
            "audits": audits,
            "start_form": InventoryStartForm(),
            "active_nav": "inventory",
        },
    )


@require_roles(*MANAGER_AND_ADMIN)
@require_POST
def inventory_start_view(request):
    form = InventoryStartForm(request.POST)
    if not form.is_valid():
        for errs in form.errors.values():
            messages.error(request, errs[0])
        return redirect("inventory_list")

    try:
        audit = start_inventory(
            request.current_user.nhan_vien,
            loai_kiem_ke=form.cleaned_data["loai_kiem_ke"],
            pham_vi=form.cleaned_data["pham_vi"],
        )
    except BusinessRuleError as exc:
        messages.error(request, str(exc))
        return redirect("inventory_list")

    messages.success(
        request,
        f"Đã khởi tạo đợt kiểm kê #{audit.pk} (phạm vi: {audit.pham_vi}).",
    )
    return redirect("inventory_session", pk=audit.pk)


@require_roles(*MANAGER_AND_ADMIN)
def inventory_session_view(request, pk: int):
    audit = get_object_or_404(
        BienBanKiemKe.objects.select_related("nhan_vien__nguoi_dung"), pk=pk
    )
    is_draft = audit.trang_thai == TrangThaiBienBan.DANG_KIEM_KE
    details = (
        ChiTietKiemKe.objects.select_related("ban_sao__dau_tai_lieu")
        .filter(bien_ban=audit)
        .order_by("ban_sao_id")
    )
    scanned_ids = {d.ban_sao_id for d in details}
    unscanned = []
    if is_draft:
        unscanned = list(
            get_scope_copies(audit.pham_vi).exclude(pk__in=scanned_ids)
        )

    return render(
        request,
        "library/inventory/session.html",
        {
            "audit": audit,
            "is_draft": is_draft,
            "details": details,
            "unscanned": unscanned,
            "previously_lost_status": TrangThaiBanSao.THAT_LAC,
            "scan_form": InventoryScanForm(),
            "active_nav": "inventory",
        },
    )


@require_roles(*MANAGER_AND_ADMIN)
@require_POST
def inventory_scan_view(request, pk: int):
    audit = get_object_or_404(BienBanKiemKe, pk=pk)
    form = InventoryScanForm(request.POST)
    if not form.is_valid():
        for errs in form.errors.values():
            messages.error(request, errs[0])
        return redirect("inventory_session", pk=audit.pk)

    try:
        detail = scan_inventory_copy(
            audit,
            ma_ban_sao=form.cleaned_data["ma_ban_sao"],
            sai_lech=form.cleaned_data["sai_lech"],
            ghi_chu=form.cleaned_data["ghi_chu"],
        )
    except BusinessRuleError as exc:
        messages.error(request, str(exc))
    else:
        messages.success(
            request,
            f"Đã kiểm bản sao '{detail.ban_sao_id}' ({detail.ket_qua}).",
        )
    return redirect("inventory_session", pk=audit.pk)


@require_roles(*MANAGER_AND_ADMIN)
@require_POST
def inventory_confirm_view(request, pk: int):
    audit = get_object_or_404(BienBanKiemKe, pk=pk)
    try:
        finalized = confirm_inventory(audit)
    except BusinessRuleError as exc:
        messages.error(request, str(exc))
    else:
        messages.success(
            request,
            f"Đã lập biên bản kiểm kê #{finalized.pk}: Tổng {finalized.tong_so_kiem}, "
            f"Khớp {finalized.so_khop}, Thất lạc mới {finalized.so_that_lac}, Sai lệch {finalized.so_sai_lech}.",
        )
    return redirect("inventory_session", pk=audit.pk)


@require_roles(*MANAGER_AND_ADMIN)
@require_POST
def inventory_cancel_view(request, pk: int):
    audit = get_object_or_404(BienBanKiemKe, pk=pk)
    try:
        cancel_inventory(audit)
    except BusinessRuleError as exc:
        messages.error(request, str(exc))
        return redirect("inventory_session", pk=audit.pk)

    messages.info(
        request,
        "Đã hủy đợt kiểm kê nháp. Trạng thái các bản sao không thay đổi.",
    )
    return redirect("inventory_list")


# ==================== UC-25: Báo cáo thống kê ====================


@require_roles(*MANAGER_AND_ADMIN)
def report_view(request):
    is_admin = request.current_role == VaiTroNhanVien.QUAN_TRI_VIEN
    loai = (request.GET.get("loai") or "BC-01").strip().upper()
    if loai not in ("BC-01", "BC-02", "BC-03", "BC-04"):
        loai = "BC-01"

    # UC-25 E2: Quản lý thư viện chỉ được xem BC-01 và BC-02
    if not is_admin and loai in ("BC-03", "BC-04"):
        return render(
            request,
            "library/403.html",
            {"allowed_roles": (VaiTroNhanVien.QUAN_TRI_VIEN,)},
            status=403,
        )

    tu_ngay_raw = (request.GET.get("tu_ngay") or "").strip()
    den_ngay_raw = (request.GET.get("den_ngay") or "").strip()
    tu_ngay = None
    den_ngay = None
    date_error = False

    if loai in ("BC-02", "BC-03"):
        if tu_ngay_raw:
            try:
                tu_ngay = date.fromisoformat(tu_ngay_raw)
            except ValueError:
                messages.error(request, "Ngày bắt đầu không hợp lệ.")
                date_error = True
        if den_ngay_raw:
            try:
                den_ngay = date.fromisoformat(den_ngay_raw)
            except ValueError:
                messages.error(request, "Ngày kết thúc không hợp lệ.")
                date_error = True
        if not date_error and tu_ngay and den_ngay and tu_ngay > den_ngay:
            messages.error(request, "Ngày bắt đầu không được sau ngày kết thúc.")
            date_error = True

    data = None
    if not date_error:
        if loai == "BC-01":
            data = build_bc01()
        elif loai == "BC-02":
            data = build_bc02(tu_ngay=tu_ngay, den_ngay=den_ngay)
        elif loai == "BC-03":
            data = build_bc03(tu_ngay=tu_ngay, den_ngay=den_ngay)
        elif loai == "BC-04":
            data = build_bc04()

    available_reports = [
        ("BC-01", "BC-01: Tình trạng tài nguyên"),
        ("BC-02", "BC-02: Kết quả kiểm kê"),
    ]
    if is_admin:
        available_reports.extend(
            [
                ("BC-03", "BC-03: Mượn – trả và vi phạm"),
                ("BC-04", "BC-04: Tài khoản"),
            ]
        )

    return render(
        request,
        "library/reports/index.html",
        {
            "loai": loai,
            "available_reports": available_reports,
            "tu_ngay": tu_ngay_raw,
            "den_ngay": den_ngay_raw,
            "data": data,
            "active_nav": "reports",
        },
    )
