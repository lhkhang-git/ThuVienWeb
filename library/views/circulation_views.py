"""Views lưu thông tài liệu cho Độc giả và Thủ thư (UC-07..UC-13)."""
from datetime import date

from django.contrib import messages
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from library.auth import require_roles
from library.constants import (
    LoaiTaiKhoan,
    TrangThaiBoiThuong,
    TrangThaiDangKyThongBao,
    TrangThaiDatGiu,
    TrangThaiMuon,
    TrangThaiThongBao,
    VaiTroNhanVien,
)
from library.forms import RenewalApproveForm, RenewalRejectForm, ReturnBookForm
from library.models import (
    BoiThuong,
    DangKyThongBao,
    DatGiu,
    DauTaiLieu,
    DocGia,
    LichSuMuonTra,
    ThongBao,
)
from library.services.accounts import BusinessRuleError
from library.services.circulation import (
    approve_renewal,
    cancel_hold_by_reader,
    cancel_missing_hold,
    cancel_subscription,
    complete_compensation,
    issue_holds,
    place_hold,
    process_return,
    reader_active_usage,
    reader_quota_limit,
    reject_renewal,
    subscribe_availability,
)

READER_ONLY = (LoaiTaiKhoan.DOC_GIA,)
STAFF_CIRCULATION = (VaiTroNhanVien.THU_THU, VaiTroNhanVien.QUAN_TRI_VIEN)


# ==================== Cổng Độc giả (UC-07, UC-12, UC-13) ====================


@require_roles(*READER_ONLY)
@require_POST
def place_hold_view(request, pk: str):
    title = get_object_or_404(DauTaiLieu, pk=pk)
    try:
        hold = place_hold(request.current_user.doc_gia, title)
    except BusinessRuleError as exc:
        messages.error(request, str(exc))
        return redirect("catalog_detail", pk=title.pk)

    deadline_str = timezone.localtime(hold.han_den_lay).strftime("%d/%m/%Y %H:%M")
    messages.success(
        request,
        f"Đặt mượn thành công đầu sách '{title.ten_tai_lieu}'. "
        f"Vui lòng đến quầy thư viện nhận sách trước {deadline_str} (trong 24 giờ).",
    )
    return redirect("my_holds")


@require_roles(*READER_ONLY)
def my_holds_view(request):
    doc_gia = request.current_user.doc_gia
    holds = (
        DatGiu.objects.select_related("dau_tai_lieu")
        .filter(doc_gia=doc_gia)
        .order_by("-thoi_diem_dat")
    )
    return render(
        request,
        "library/circulation/my_holds.html",
        {
            "holds": holds,
            "active_usage": reader_active_usage(doc_gia),
            "quota_limit": reader_quota_limit(doc_gia),
            "now": timezone.now(),
            "active_nav": "my_holds",
        },
    )


@require_roles(*READER_ONLY)
@require_POST
def cancel_hold_view(request, pk: int):
    try:
        cancel_hold_by_reader(request.current_user.doc_gia, pk)
    except BusinessRuleError as exc:
        messages.error(request, str(exc))
    else:
        messages.success(request, "Đã hủy yêu cầu đặt giữ.")
    return redirect("my_holds")


@require_roles(*READER_ONLY)
@require_POST
def subscribe_availability_view(request, pk: str):
    title = get_object_or_404(DauTaiLieu, pk=pk)
    try:
        subscribe_availability(request.current_user.doc_gia, title)
    except BusinessRuleError as exc:
        messages.error(request, str(exc))
        return redirect("catalog_detail", pk=title.pk)

    messages.success(
        request,
        "Đăng ký nhận thông báo thành công. Lưu ý: việc đăng ký không giữ chỗ hay ưu tiên mượn trước.",
    )
    return redirect("my_notifications")


@require_roles(*READER_ONLY)
def my_notifications_view(request):
    doc_gia = request.current_user.doc_gia
    notifications = ThongBao.objects.filter(doc_gia=doc_gia).order_by("-thoi_gian_gui")
    subscriptions = (
        DangKyThongBao.objects.select_related("dau_tai_lieu")
        .filter(doc_gia=doc_gia)
        .order_by("-ngay_dang_ky")
    )
    return render(
        request,
        "library/circulation/my_notifications.html",
        {
            "notifications": notifications,
            "subscriptions": subscriptions,
            "active_nav": "my_notifications",
        },
    )


@require_roles(*READER_ONLY)
@require_POST
def mark_notification_read_view(request, pk: int):
    notif = get_object_or_404(ThongBao, pk=pk, doc_gia=request.current_user.doc_gia)
    if notif.trang_thai != TrangThaiThongBao.DA_DOC:
        notif.trang_thai = TrangThaiThongBao.DA_DOC
        notif.save(update_fields=["trang_thai"])
    return redirect("my_notifications")


@require_roles(*READER_ONLY)
@require_POST
def cancel_subscription_view(request, pk: int):
    try:
        cancel_subscription(request.current_user.doc_gia, pk)
    except BusinessRuleError as exc:
        messages.error(request, str(exc))
    else:
        messages.success(request, "Đã hủy đăng ký nhận thông báo.")
    return redirect("my_notifications")


@require_roles(*READER_ONLY)
def my_loan_history_view(request):
    doc_gia = request.current_user.doc_gia
    trang_thai = (request.GET.get("trang_thai") or "").strip()
    tu_ngay_raw = (request.GET.get("tu_ngay") or "").strip()
    den_ngay_raw = (request.GET.get("den_ngay") or "").strip()

    loans = (
        LichSuMuonTra.objects.select_related("ban_sao__dau_tai_lieu")
        .filter(doc_gia=doc_gia)
        .order_by("-ngay_muon", "-ma_lich_su")
    )
    if trang_thai:
        loans = loans.filter(trang_thai=trang_thai)
    if tu_ngay_raw:
        try:
            loans = loans.filter(ngay_muon__gte=date.fromisoformat(tu_ngay_raw))
        except ValueError:
            messages.error(request, "Ngày bắt đầu không đúng định dạng.")
    if den_ngay_raw:
        try:
            loans = loans.filter(ngay_muon__lte=date.fromisoformat(den_ngay_raw))
        except ValueError:
            messages.error(request, "Ngày kết thúc không đúng định dạng.")

    return render(
        request,
        "library/circulation/my_loans.html",
        {
            "doc_gia": doc_gia,
            "loans": loans,
            "today": timezone.localdate(),
            "trang_thai": trang_thai,
            "tu_ngay": tu_ngay_raw,
            "den_ngay": den_ngay_raw,
            "status_choices": TrangThaiMuon.choices,
            "active_nav": "my_loans",
        },
    )


@require_roles(*READER_ONLY)
def my_loan_detail_view(request, pk: int):
    loan = get_object_or_404(
        LichSuMuonTra.objects.select_related(
            "doc_gia__nguoi_dung",
            "ban_sao__dau_tai_lieu",
            "nhan_vien_giao__nguoi_dung",
            "nhan_vien_nhan_tra__nguoi_dung",
        ),
        pk=pk,
    )
    # UC-13 E3: Không cho phép độc giả xem lượt mượn của độc giả khác
    if loan.doc_gia_id != request.current_user.pk:
        return render(request, "library/403.html", status=403)

    violations = loan.vi_pham_set.select_related("boi_thuong").order_by("ngay_ghi_nhan")
    return render(
        request,
        "library/circulation/my_loan_detail.html",
        {
            "loan": loan,
            "violations": violations,
            "today": timezone.localdate(),
            "active_nav": "my_loans",
        },
    )


# ==================== Quầy Thủ thư / Quản trị viên (UC-08..UC-11) ====================


@require_roles(*STAFF_CIRCULATION)
def issue_lookup_view(request):
    mssv = (request.GET.get("mssv") or "").strip()
    reader = None
    holds = []
    all_pending_holds = []

    if mssv:
        reader = (
            DocGia.objects.select_related("nguoi_dung")
            .filter(ma_so_sv_gv=mssv)
            .first()
        )
        if reader is None:
            messages.error(request, "Không tìm thấy độc giả.")
        else:
            holds = list(
                DatGiu.objects.select_related("dau_tai_lieu", "ban_sao")
                .filter(doc_gia=reader, trang_thai=TrangThaiDatGiu.CHO_LAY)
                .order_by("thoi_diem_dat")
            )
            if not holds:
                messages.info(
                    request,
                    "Không có yêu cầu đặt giữ đang chờ lấy. Hướng dẫn độc giả đặt mượn online trước khi nhận sách.",
                )
    else:
        # shortcut: loads all CHO_LAY rows without pagination; paginate if active holds exceed ~200
        all_pending_holds = list(
            DatGiu.objects.select_related(
                "doc_gia__nguoi_dung", "dau_tai_lieu", "ban_sao"
            )
            .filter(trang_thai=TrangThaiDatGiu.CHO_LAY)
            .order_by("thoi_diem_dat", "pk")
        )

    return render(
        request,
        "library/circulation/issue.html",
        {
            "mssv": mssv,
            "reader": reader,
            "holds": holds,
            "all_pending_holds": all_pending_holds,
            "now": timezone.now(),
            "active_nav": "issue",
        },
    )


@require_roles(*STAFF_CIRCULATION)
@require_POST
def issue_confirm_view(request, reader_pk: int):
    reader = get_object_or_404(DocGia.objects.select_related("nguoi_dung"), pk=reader_pk)
    raw_ids = request.POST.getlist("hold_ids")
    try:
        hold_ids = [int(x) for x in raw_ids]
    except ValueError:
        messages.error(request, "Mã yêu cầu đặt giữ không hợp lệ.")
        return redirect(f"/luu-thong/giao-sach/?mssv={reader.ma_so_sv_gv}")

    try:
        loans = issue_holds(request.current_user.nhan_vien, reader, hold_ids)
    except BusinessRuleError as exc:
        messages.error(request, str(exc))
    else:
        due_str = loans[0].han_tra.strftime("%d/%m/%Y")
        messages.success(
            request,
            f"Đã xác nhận giao {len(loans)} cuốn cho độc giả {reader.ma_so_sv_gv}. Hạn trả: {due_str}.",
        )
    return redirect(f"/luu-thong/giao-sach/?mssv={reader.ma_so_sv_gv}")


@require_roles(*STAFF_CIRCULATION)
@require_POST
def issue_cancel_missing_view(request, hold_pk: int):
    hold = get_object_or_404(DatGiu.objects.select_related("doc_gia"), pk=hold_pk)
    try:
        cancel_missing_hold(hold_pk)
    except BusinessRuleError as exc:
        messages.error(request, str(exc))
    else:
        messages.warning(
            request,
            f"Đã hủy yêu cầu giữ bản sao '{hold.ban_sao_id}' do không có trên kệ và chuyển sang Tạm ngưng phục vụ.",
        )
    return redirect(f"/luu-thong/giao-sach/?mssv={hold.doc_gia.ma_so_sv_gv}")


@require_roles(*STAFF_CIRCULATION)
def return_lookup_view(request):
    q = (request.GET.get("q") or "").strip()
    loans = (
        LichSuMuonTra.objects.select_related(
            "doc_gia__nguoi_dung", "ban_sao__dau_tai_lieu"
        )
        .filter(trang_thai=TrangThaiMuon.DANG_MUON)
        .order_by("han_tra", "ma_lich_su")
    )
    if q:
        loans = loans.filter(
            Q(doc_gia__ma_so_sv_gv=q)
            | Q(ban_sao__ma_ban_sao=q)
            | Q(doc_gia__nguoi_dung__ho_ten__icontains=q)
        )
    else:
        loans = loans[:30]

    return render(
        request,
        "library/circulation/return_list.html",
        {
            "q": q,
            "loans": loans,
            "today": timezone.localdate(),
            "active_nav": "return",
        },
    )


@require_roles(*STAFF_CIRCULATION)
def return_process_view(request, pk: int):
    loan = get_object_or_404(
        LichSuMuonTra.objects.select_related(
            "doc_gia__nguoi_dung", "ban_sao__dau_tai_lieu"
        ),
        pk=pk,
    )
    if loan.trang_thai != TrangThaiMuon.DANG_MUON:
        messages.info(request, "Giao dịch này đã được xác nhận trả trước đó.")
        return redirect("return_lookup")

    today = timezone.localdate()
    overdue_days = max(0, (today - loan.han_tra).days)
    estimated_comp_amount = int(loan.ban_sao.dau_tai_lieu.gia_tai_lieu * 12 // 10)
    form = ReturnBookForm(request.POST or None)

    if request.method == "POST" and form.is_valid():
        try:
            result = process_return(
                request.current_user.nhan_vien,
                loan,
                damage_type=form.cleaned_data["damage_type"],
                damage_points=form.cleaned_data["damage_points"],
                damage_description=form.cleaned_data["damage_description"],
                needs_repair=form.cleaned_data["needs_repair"],
                compensation_method=form.cleaned_data["compensation_method"],
                paid_immediately=form.cleaned_data["paid_immediately"],
            )
        except BusinessRuleError as exc:
            messages.error(request, str(exc))
        else:
            msg = (
                f"Đã tiếp nhận trả bản sao '{loan.ban_sao_id}' "
                f"(trạng thái bản sao: {result['copy_status']})."
            )
            if result["total_deducted"] > 0:
                msg += f" Trừ {result['total_deducted']} điểm (còn {result['new_score']} điểm)."
            if result["lock_applied"]:
                msg += f" Tài khoản bị khóa quyền mượn ({result['lock_applied']})."
            messages.success(request, msg)
            return redirect("return_lookup")

    return render(
        request,
        "library/circulation/return_process.html",
        {
            "loan": loan,
            "today": today,
            "overdue_days": overdue_days,
            "estimated_comp_amount": estimated_comp_amount,
            "form": form,
            "active_nav": "return",
        },
    )


@require_roles(*STAFF_CIRCULATION)
def compensation_list_view(request):
    q = (request.GET.get("q") or "").strip()
    trang_thai = (request.GET.get("trang_thai") or "").strip()

    comps = (
        BoiThuong.objects.select_related(
            "vi_pham__lich_su__doc_gia__nguoi_dung",
            "vi_pham__lich_su__ban_sao__dau_tai_lieu",
            "nhan_vien_xac_nhan__nguoi_dung",
        )
        .order_by("trang_thai", "-ma_boi_thuong")
    )
    if q:
        comps = comps.filter(
            Q(vi_pham__lich_su__doc_gia__ma_so_sv_gv__icontains=q)
            | Q(vi_pham__lich_su__doc_gia__nguoi_dung__ho_ten__icontains=q)
        )
    if trang_thai:
        comps = comps.filter(trang_thai=trang_thai)

    return render(
        request,
        "library/circulation/compensations.html",
        {
            "comps": comps,
            "q": q,
            "trang_thai": trang_thai,
            "status_choices": TrangThaiBoiThuong.choices,
            "active_nav": "compensations",
        },
    )


@require_roles(*STAFF_CIRCULATION)
@require_POST
def compensation_complete_view(request, pk: int):
    comp = get_object_or_404(BoiThuong, pk=pk)
    try:
        comp, auto_unlocked = complete_compensation(
            request.current_user.nhan_vien, comp
        )
    except BusinessRuleError as exc:
        messages.error(request, str(exc))
    else:
        msg = f"Đã xác nhận hoàn tất bồi thường #{comp.pk}."
        if auto_unlocked:
            msg += " Đã tự động mở khóa quyền mượn cho độc giả."
        messages.success(request, msg)
    return redirect("compensation_list")


@require_roles(*STAFF_CIRCULATION)
def renewal_lookup_view(request):
    q = (request.GET.get("q") or "").strip()
    loans = []
    if q:
        loans = list(
            LichSuMuonTra.objects.select_related(
                "doc_gia__nguoi_dung", "ban_sao__dau_tai_lieu"
            )
            .filter(trang_thai=TrangThaiMuon.DANG_MUON)
            .filter(Q(doc_gia__ma_so_sv_gv=q) | Q(ban_sao__ma_ban_sao=q))
            .order_by("han_tra")
        )
        if not loans:
            messages.info(request, "Không tìm thấy giao dịch đang mượn phù hợp.")

    return render(
        request,
        "library/circulation/renewals.html",
        {
            "q": q,
            "loans": loans,
            "today": timezone.localdate(),
            "approve_form": RenewalApproveForm(),
            "reject_form": RenewalRejectForm(),
            "active_nav": "renewals",
        },
    )


@require_roles(*STAFF_CIRCULATION)
@require_POST
def renewal_approve_view(request, pk: int):
    loan = get_object_or_404(
        LichSuMuonTra.objects.select_related(
            "doc_gia__nguoi_dung", "ban_sao__dau_tai_lieu"
        ),
        pk=pk,
    )
    form = RenewalApproveForm(request.POST)
    if not form.is_valid():
        for errs in form.errors.values():
            messages.error(request, errs[0])
        return redirect(f"/luu-thong/gia-han/?q={loan.doc_gia.ma_so_sv_gv}")

    try:
        approve_renewal(
            loan,
            so_ngay_gia_han=form.cleaned_data["so_ngay_gia_han"],
            ly_do_gia_han=form.cleaned_data["ly_do_gia_han"],
        )
    except BusinessRuleError as exc:
        messages.error(request, str(exc))
    else:
        messages.success(
            request,
            f"Gia hạn thành công! Hạn trả mới: {loan.han_tra.strftime('%d/%m/%Y')}.",
        )
    return redirect(f"/luu-thong/gia-han/?q={loan.doc_gia.ma_so_sv_gv}")


@require_roles(*STAFF_CIRCULATION)
@require_POST
def renewal_reject_view(request, pk: int):
    loan = get_object_or_404(
        LichSuMuonTra.objects.select_related(
            "doc_gia__nguoi_dung", "ban_sao__dau_tai_lieu"
        ),
        pk=pk,
    )
    form = RenewalRejectForm(request.POST)
    if not form.is_valid():
        for errs in form.errors.values():
            messages.error(request, errs[0])
        return redirect(f"/luu-thong/gia-han/?q={loan.doc_gia.ma_so_sv_gv}")

    try:
        reject_renewal(loan, ly_do_tu_choi=form.cleaned_data["ly_do_tu_choi"])
    except BusinessRuleError as exc:
        messages.error(request, str(exc))
    else:
        messages.warning(
            request,
            f"Đã ghi nhận từ chối gia hạn cho lượt mượn #{loan.pk} và gửi thông báo tới độc giả.",
        )
    return redirect(f"/luu-thong/gia-han/?q={loan.doc_gia.ma_so_sv_gv}")
