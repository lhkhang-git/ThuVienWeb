"""Views quản lý đầu tài liệu, bản sao và tra cứu danh mục (UC-06, UC-14..UC-21)."""
from urllib.parse import urlencode

from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from library.auth import require_roles
from library.constants import (
    LoaiTaiKhoan,
    TrangThaiBanSao,
    TrangThaiDangKyThongBao,
    TrangThaiLuuHanh,
    VaiTroNhanVien,
)
from library.forms import (
    CopyBatchCreateForm,
    CopyRetireForm,
    CopyUpdateForm,
    TitleCreateForm,
    TitleUpdateForm,
)
from library.models import BanSao, DangKyThongBao, DauTaiLieu
from library.services.accounts import BusinessRuleError
from library.services.catalog import (
    LOCKED_TRANSACTION_COPY_STATUSES,
    add_copies,
    create_title,
    discontinue_title,
    retire_copy,
    update_copy,
    update_title,
)

SEARCH_ROLES = (
    LoaiTaiKhoan.DOC_GIA,
    VaiTroNhanVien.THU_THU,
    VaiTroNhanVien.QUAN_TRI_VIEN,
)
CATALOG_ROLES = (
    VaiTroNhanVien.QUAN_LY_THU_VIEN,
    VaiTroNhanVien.QUAN_TRI_VIEN,
)
PAGE_SIZE = 20


def _paginate_queryset(request, queryset, *, extra_params: dict | None = None):
    paginator = Paginator(queryset, PAGE_SIZE)
    page_obj = paginator.get_page(request.GET.get("page"))
    query_prefix = ""
    if extra_params:
        filtered = {k: v for k, v in extra_params.items() if v}
        if filtered:
            query_prefix = urlencode(filtered)
    return page_obj, query_prefix


# ==================== UC-06: Tìm kiếm và tra cứu ====================


@require_roles(*SEARCH_ROLES)
def catalog_search_view(request):
    q = (request.GET.get("q") or "").strip()
    the_loai = (request.GET.get("the_loai") or "").strip()

    titles = (
        DauTaiLieu.objects.filter(trang_thai_luu_hanh=TrangThaiLuuHanh.DANG_LUU_HANH)
        .annotate(
            so_kha_dung=Count(
                "ban_sao_set",
                filter=Q(ban_sao_set__trang_thai=TrangThaiBanSao.KHA_DUNG),
            ),
            so_chi_doc=Count(
                "ban_sao_set",
                filter=Q(ban_sao_set__trang_thai=TrangThaiBanSao.CHI_DOC_TAI_THU_VIEN),
            ),
        )
        .order_by("ten_tai_lieu", "ma_dau_tai_lieu")
    )
    if q:
        titles = titles.filter(
            Q(ten_tai_lieu__icontains=q)
            | Q(tac_gia__icontains=q)
            | Q(the_loai__icontains=q)
            | Q(nha_xuat_ban__icontains=q)
        )
    if the_loai:
        titles = titles.filter(the_loai=the_loai)

    categories = (
        DauTaiLieu.objects.filter(trang_thai_luu_hanh=TrangThaiLuuHanh.DANG_LUU_HANH)
        .values_list("the_loai", flat=True)
        .distinct()
        .order_by("the_loai")
    )
    page_obj, query_prefix = _paginate_queryset(
        request, titles, extra_params={"q": q, "the_loai": the_loai}
    )

    return render(
        request,
        "library/catalog/search.html",
        {
            "page_obj": page_obj,
            "query_prefix": query_prefix,
            "q": q,
            "the_loai": the_loai,
            "categories": categories,
            "active_nav": "search",
        },
    )


@require_roles(*SEARCH_ROLES)
def catalog_detail_view(request, pk: str):
    title = get_object_or_404(DauTaiLieu, pk=pk)
    is_discontinued = (
        title.trang_thai_luu_hanh != TrangThaiLuuHanh.DANG_LUU_HANH
    )
    copies = title.ban_sao_set.order_by("ma_ban_sao")
    so_kha_dung = copies.filter(trang_thai=TrangThaiBanSao.KHA_DUNG).count()
    reading_copies = copies.filter(trang_thai=TrangThaiBanSao.CHI_DOC_TAI_THU_VIEN)
    reading_locations = sorted(set(reading_copies.values_list("vi_tri_luu_tru", flat=True)))
    total_active_copies = copies.exclude(trang_thai=TrangThaiBanSao.DA_THU_HOI).count()
    only_reading_room = (
        total_active_copies > 0 and total_active_copies == reading_copies.count()
    )

    already_subscribed = False
    if not request.current_user.is_staff_account:
        already_subscribed = DangKyThongBao.objects.filter(
            doc_gia=request.current_user.doc_gia,
            dau_tai_lieu=title,
            trang_thai=TrangThaiDangKyThongBao.DANG_DANG_KY,
        ).exists()

    context = {
        "title": title,
        "is_discontinued": is_discontinued,
        "so_kha_dung": so_kha_dung,
        "reading_locations": reading_locations,
        "only_reading_room": only_reading_room,
        "already_subscribed": already_subscribed,
        "copies": copies if request.current_user.is_staff_account else None,
        "active_nav": "search",
    }
    return render(request, "library/catalog/search_detail.html", context)


# ==================== UC-14..UC-17: Quản lý đầu tài liệu ====================


@require_roles(*CATALOG_ROLES)
def title_list_view(request):
    ma = (request.GET.get("ma") or "").strip()
    q = (request.GET.get("q") or "").strip()
    the_loai = (request.GET.get("the_loai") or "").strip()
    trang_thai = (request.GET.get("trang_thai") or "").strip()

    titles = (
        DauTaiLieu.objects.annotate(
            tong_ban_sao=Count("ban_sao_set"),
            so_kha_dung=Count(
                "ban_sao_set",
                filter=Q(ban_sao_set__trang_thai=TrangThaiBanSao.KHA_DUNG),
            ),
        )
        .order_by("ma_dau_tai_lieu")
    )
    if ma:
        titles = titles.filter(ma_dau_tai_lieu=ma)
    if q:
        titles = titles.filter(
            Q(ten_tai_lieu__icontains=q)
            | Q(tac_gia__icontains=q)
            | Q(nha_xuat_ban__icontains=q)
            | Q(isbn__icontains=q)
        )
    if the_loai:
        titles = titles.filter(the_loai__icontains=the_loai)
    if trang_thai:
        titles = titles.filter(trang_thai_luu_hanh=trang_thai)

    page_obj, query_prefix = _paginate_queryset(
        request,
        titles,
        extra_params={
            "ma": ma,
            "q": q,
            "the_loai": the_loai,
            "trang_thai": trang_thai,
        },
    )
    return render(
        request,
        "library/catalog/title_list.html",
        {
            "page_obj": page_obj,
            "query_prefix": query_prefix,
            "ma": ma,
            "q": q,
            "the_loai": the_loai,
            "trang_thai": trang_thai,
            "status_choices": TrangThaiLuuHanh.choices,
            "active_nav": "titles",
        },
    )


@require_roles(*CATALOG_ROLES)
def title_create_view(request):
    form = TitleCreateForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            title = create_title(**form.cleaned_data)
        except BusinessRuleError as exc:
            messages.error(request, str(exc))
        else:
            messages.success(
                request,
                f"Thêm đầu tài liệu '{title.ma_dau_tai_lieu}' thành công.",
            )
            return redirect("title_detail", pk=title.pk)

    return render(
        request,
        "library/catalog/title_form.html",
        {"form": form, "mode": "create", "active_nav": "titles"},
    )


@require_roles(*CATALOG_ROLES)
def title_detail_view(request, pk: str):
    title = get_object_or_404(DauTaiLieu, pk=pk)
    copies = title.ban_sao_set.order_by("ma_ban_sao")
    is_discontinued = (
        title.trang_thai_luu_hanh == TrangThaiLuuHanh.NGUNG_LUU_HANH
    )
    return render(
        request,
        "library/catalog/title_detail.html",
        {
            "title": title,
            "copies": copies,
            "is_discontinued": is_discontinued,
            "active_nav": "titles",
        },
    )


@require_roles(*CATALOG_ROLES)
def title_update_view(request, pk: str):
    title = get_object_or_404(DauTaiLieu, pk=pk)
    initial = {
        "ten_tai_lieu": title.ten_tai_lieu,
        "tac_gia": title.tac_gia,
        "the_loai": title.the_loai,
        "nha_xuat_ban": title.nha_xuat_ban,
        "nam_xuat_ban": title.nam_xuat_ban,
        "gia_tai_lieu": title.gia_tai_lieu,
        "isbn": title.isbn or "",
        "so_trang": title.so_trang,
        "kich_thuoc": title.kich_thuoc or "",
        "mo_ta": title.mo_ta or "",
    }
    form = TitleUpdateForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        try:
            update_title(title, **form.cleaned_data)
        except BusinessRuleError as exc:
            messages.error(request, str(exc))
        else:
            messages.success(request, "Cập nhật thông tin tài liệu thành công.")
            return redirect("title_detail", pk=title.pk)

    return render(
        request,
        "library/catalog/title_form.html",
        {"form": form, "mode": "update", "title": title, "active_nav": "titles"},
    )


@require_roles(*CATALOG_ROLES)
@require_POST
def title_discontinue_view(request, pk: str):
    title = get_object_or_404(DauTaiLieu, pk=pk)
    try:
        discontinue_title(title)
    except BusinessRuleError as exc:
        messages.error(request, str(exc))
    else:
        messages.success(
            request,
            f"Đã chuyển đầu tài liệu '{title.ma_dau_tai_lieu}' sang Ngừng lưu hành.",
        )
    return redirect("title_detail", pk=title.pk)


# ==================== UC-18..UC-21: Quản lý bản sao ====================


@require_roles(*CATALOG_ROLES)
def copy_list_view(request):
    ma_ban_sao = (request.GET.get("ma_ban_sao") or "").strip()
    ma_dau_tai_lieu = (request.GET.get("ma_dau_tai_lieu") or "").strip()
    trang_thai = (request.GET.get("trang_thai") or "").strip()
    vi_tri = (request.GET.get("vi_tri") or "").strip()

    copies = BanSao.objects.select_related("dau_tai_lieu").order_by("ma_ban_sao")
    if ma_ban_sao:
        copies = copies.filter(ma_ban_sao=ma_ban_sao)
    if ma_dau_tai_lieu:
        copies = copies.filter(dau_tai_lieu_id=ma_dau_tai_lieu)
    if trang_thai:
        copies = copies.filter(trang_thai=trang_thai)
    if vi_tri:
        copies = copies.filter(vi_tri_luu_tru__icontains=vi_tri)

    page_obj, query_prefix = _paginate_queryset(
        request,
        copies,
        extra_params={
            "ma_ban_sao": ma_ban_sao,
            "ma_dau_tai_lieu": ma_dau_tai_lieu,
            "trang_thai": trang_thai,
            "vi_tri": vi_tri,
        },
    )
    return render(
        request,
        "library/catalog/copy_list.html",
        {
            "page_obj": page_obj,
            "query_prefix": query_prefix,
            "ma_ban_sao": ma_ban_sao,
            "ma_dau_tai_lieu": ma_dau_tai_lieu,
            "trang_thai": trang_thai,
            "vi_tri": vi_tri,
            "status_choices": TrangThaiBanSao.choices,
            "active_nav": "copies",
        },
    )


@require_roles(*CATALOG_ROLES)
def copy_create_view(request, pk: str):
    title = get_object_or_404(DauTaiLieu, pk=pk)
    if title.trang_thai_luu_hanh == TrangThaiLuuHanh.NGUNG_LUU_HANH:
        messages.error(
            request,
            "Không thể thêm bản sao cho tài liệu đã ngừng lưu hành.",
        )
        return redirect("title_detail", pk=title.pk)

    form = CopyBatchCreateForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            created = add_copies(
                title,
                raw_codes=form.cleaned_data["ma_ban_sao_list"],
                vi_tri_luu_tru=form.cleaned_data["vi_tri_luu_tru"],
                ngay_nhap=form.cleaned_data["ngay_nhap"],
                trang_thai=form.cleaned_data["trang_thai"],
                ghi_chu=form.cleaned_data["ghi_chu"],
            )
        except BusinessRuleError as exc:
            messages.error(request, str(exc))
        else:
            messages.success(
                request,
                f"Đã thêm {len(created)} bản sao mới cho '{title.ma_dau_tai_lieu}'.",
            )
            return redirect("title_detail", pk=title.pk)

    return render(
        request,
        "library/catalog/copy_form.html",
        {
            "form": form,
            "title": title,
            "existing_copies": title.ban_sao_set.order_by("ma_ban_sao"),
            "active_nav": "copies",
        },
    )


def _copy_edit_context(copy: BanSao, *, update_form=None, retire_form=None):
    is_retired = copy.trang_thai == TrangThaiBanSao.DA_THU_HOI
    is_in_tx = copy.trang_thai in LOCKED_TRANSACTION_COPY_STATUSES
    if update_form is None:
        update_form = CopyUpdateForm(
            initial={
                "vi_tri_luu_tru": copy.vi_tri_luu_tru,
                "trang_thai": copy.trang_thai,
                "ghi_chu": copy.ghi_chu or "",
                "cap_nhat_luc": copy.cap_nhat_luc.isoformat(),
            },
            in_transaction=is_in_tx,
        )
    if retire_form is None:
        retire_form = CopyRetireForm(
            initial={"cap_nhat_luc": copy.cap_nhat_luc.isoformat()}
        )
    return {
        "copy": copy,
        "is_retired": is_retired,
        "is_in_transaction": is_in_tx,
        "update_form": update_form,
        "retire_form": retire_form,
        "active_nav": "copies",
    }


@require_roles(*CATALOG_ROLES)
def copy_update_view(request, pk: str):
    copy = get_object_or_404(BanSao.objects.select_related("dau_tai_lieu"), pk=pk)
    is_in_tx = copy.trang_thai in LOCKED_TRANSACTION_COPY_STATUSES

    if request.method == "POST":
        if copy.trang_thai == TrangThaiBanSao.DA_THU_HOI:
            messages.error(request, "Bản sao đã thu hồi, không thể cập nhật.")
            return redirect("copy_update", pk=copy.pk)

        form = CopyUpdateForm(request.POST, in_transaction=is_in_tx)
        if form.is_valid():
            new_status = (
                copy.trang_thai
                if is_in_tx
                else form.cleaned_data.get("trang_thai")
            )
            try:
                copy = update_copy(
                    copy,
                    vi_tri_luu_tru=form.cleaned_data["vi_tri_luu_tru"],
                    trang_thai=new_status,
                    ghi_chu=form.cleaned_data["ghi_chu"],
                    expected_updated_at=form.cleaned_data["cap_nhat_luc"],
                )
            except BusinessRuleError as exc:
                messages.error(request, str(exc))
                copy.refresh_from_db()
                form = None
            else:
                messages.success(request, "Cập nhật thông tin bản sao thành công.")
                return redirect("copy_update", pk=copy.pk)

        return render(
            request,
            "library/catalog/copy_edit.html",
            _copy_edit_context(copy, update_form=form),
        )

    return render(
        request,
        "library/catalog/copy_edit.html",
        _copy_edit_context(copy),
    )


@require_roles(*CATALOG_ROLES)
@require_POST
def copy_retire_view(request, pk: str):
    copy = get_object_or_404(BanSao.objects.select_related("dau_tai_lieu"), pk=pk)
    form = CopyRetireForm(request.POST)
    if not form.is_valid():
        for errs in form.errors.values():
            messages.error(request, errs[0])
        return redirect("copy_update", pk=copy.pk)

    try:
        retire_copy(
            copy,
            ly_do_thu_hoi=form.cleaned_data["ly_do_thu_hoi"],
            expected_updated_at=form.cleaned_data["cap_nhat_luc"],
        )
    except BusinessRuleError as exc:
        messages.error(request, str(exc))
    else:
        messages.success(
            request,
            f"Đã thu hồi bản sao '{copy.ma_ban_sao}'.",
        )
    return redirect("copy_update", pk=copy.pk)
