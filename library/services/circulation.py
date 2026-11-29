"""Dịch vụ nghiệp vụ lưu thông tài liệu: đặt giữ, giao sách, trả sách, gia hạn, vi phạm/bồi thường (UC-07..UC-13)."""
from datetime import timedelta
from decimal import Decimal, ROUND_HALF_UP

from django.db import IntegrityError, transaction
from django.utils import timezone

from library.constants import (
    GIO_GIU_SACH,
    HAN_MUC_GIANG_VIEN,
    HAN_MUC_SINH_VIEN,
    HAN_MUON_GIANG_VIEN,
    HAN_MUON_SINH_VIEN,
    HinhThucBoiThuong,
    LoaiDocGia,
    LoaiThongBao,
    LoaiViPham,
    TrangThaiBanSao,
    TrangThaiBoiThuong,
    TrangThaiDangKyThongBao,
    TrangThaiDatGiu,
    TrangThaiLuuHanh,
    TrangThaiMuon,
    TrangThaiTaiKhoan,
)
from library.models import (
    BanSao,
    BoiThuong,
    DangKyThongBao,
    DatGiu,
    DauTaiLieu,
    DocGia,
    LichSuMuonTra,
    NhanVien,
    ThongBao,
    ViPham,
)
from library.services.accounts import BusinessRuleError
from library.services.scheduler import notify_copy_available


def reader_quota_limit(doc_gia: DocGia) -> int:
    if doc_gia.loai_doc_gia == LoaiDocGia.GIANG_VIEN:
        return HAN_MUC_GIANG_VIEN
    return HAN_MUC_SINH_VIEN


def reader_loan_days(doc_gia: DocGia) -> int:
    if doc_gia.loai_doc_gia == LoaiDocGia.GIANG_VIEN:
        return HAN_MUON_GIANG_VIEN
    return HAN_MUON_SINH_VIEN


def reader_active_usage(doc_gia: DocGia) -> int:
    active_loans = LichSuMuonTra.objects.filter(
        doc_gia=doc_gia, trang_thai=TrangThaiMuon.DANG_MUON
    ).count()
    active_holds = DatGiu.objects.filter(
        doc_gia=doc_gia, trang_thai=TrangThaiDatGiu.CHO_LAY
    ).count()
    return active_loans + active_holds


def place_hold(doc_gia: DocGia, title: DauTaiLieu) -> DatGiu:
    """UC-07: Đặt mượn sách in trực tuyến, giữ bản sao 24 giờ liên tục (an toàn đồng thời trên SQLite)."""
    today = timezone.localdate()
    status = doc_gia.nguoi_dung.trang_thai_tai_khoan

    if status == TrangThaiTaiKhoan.NGUNG_HOAT_DONG:
        raise BusinessRuleError("Tài khoản đã Ngừng hoạt động.")
    if doc_gia.diem_uy_tin <= 0:
        raise BusinessRuleError(
            "Tài khoản đã bị khóa quyền mượn do điểm uy tín bằng 0."
        )
    if status == TrangThaiTaiKhoan.KHOA_QUYEN_MUON:
        raise BusinessRuleError(
            "Tài khoản của bạn đang bị khóa quyền mượn. Vui lòng hoàn thành các nghĩa vụ còn tồn đọng hoặc liên hệ thủ thư."
        )
    if LichSuMuonTra.objects.filter(
        doc_gia=doc_gia,
        trang_thai=TrangThaiMuon.DANG_MUON,
        han_tra__lt=today,
    ).exists():
        raise BusinessRuleError("Vui lòng trả sách quá hạn trước khi mượn thêm.")

    limit = reader_quota_limit(doc_gia)
    if reader_active_usage(doc_gia) >= limit:
        raise BusinessRuleError(
            f"Bạn đã đạt giới hạn số sách được mượn ({limit} sách gồm đang mượn và chờ lấy)."
        )

    if title.trang_thai_luu_hanh != TrangThaiLuuHanh.DANG_LUU_HANH:
        raise BusinessRuleError("Tài liệu này hiện không còn lưu hành.")

    candidate_ids = list(
        BanSao.objects.filter(
            dau_tai_lieu=title,
            trang_thai=TrangThaiBanSao.KHA_DUNG,
        )
        .order_by("ma_ban_sao")
        .values_list("ma_ban_sao", flat=True)
    )
    if not candidate_ids:
        non_retired = BanSao.objects.filter(dau_tai_lieu=title).exclude(
            trang_thai=TrangThaiBanSao.DA_THU_HOI
        )
        total_non_retired = non_retired.count()
        only_reading = (
            total_non_retired > 0
            and non_retired.filter(
                trang_thai=TrangThaiBanSao.CHI_DOC_TAI_THU_VIEN
            ).count()
            == total_non_retired
        )
        if only_reading:
            raise BusinessRuleError(
                "Tài liệu này chỉ được đọc tại thư viện, không thể đặt mượn."
            )
        raise BusinessRuleError(
            "Tài liệu hiện hết bản sao khả dụng. Bạn có thể đăng ký nhận thông báo."
        )

    now = timezone.now()
    for copy_id in candidate_ids:
        try:
            with transaction.atomic():
                # Bắt đầu bằng lệnh UPDATE để SQLite lấy write-lock ngay và tôn trọng busy_timeout.
                claimed = BanSao.objects.filter(
                    pk=copy_id,
                    trang_thai=TrangThaiBanSao.KHA_DUNG,
                ).update(
                    trang_thai=TrangThaiBanSao.CHO_LAY,
                    cap_nhat_luc=now,
                )
                if claimed == 0:
                    continue

                if reader_active_usage(doc_gia) >= limit:
                    raise BusinessRuleError(
                        f"Bạn đã đạt giới hạn số sách được mượn ({limit} sách)."
                    )

                return DatGiu.objects.create(
                    doc_gia=doc_gia,
                    dau_tai_lieu=title,
                    ban_sao_id=copy_id,
                    thoi_diem_dat=now,
                    han_den_lay=now + timedelta(hours=GIO_GIU_SACH),
                    trang_thai=TrangThaiDatGiu.CHO_LAY,
                )
        except IntegrityError:
            continue

    raise BusinessRuleError(
        "Tài liệu vừa hết bản sao khả dụng. Bạn có thể đăng ký nhận thông báo."
    )


def cancel_hold_by_reader(doc_gia: DocGia, hold_id: int) -> DatGiu:
    """UC-07 A2: Độc giả tự hủy yêu cầu đặt giữ Chờ lấy."""
    hold = DatGiu.objects.select_related("dau_tai_lieu", "ban_sao").filter(
        pk=hold_id, doc_gia=doc_gia
    ).first()
    if hold is None:
        raise BusinessRuleError("Không tìm thấy yêu cầu đặt giữ của bạn.")
    if hold.trang_thai != TrangThaiDatGiu.CHO_LAY:
        raise BusinessRuleError("Yêu cầu đặt giữ này không còn ở trạng thái Chờ lấy.")

    now = timezone.now()
    with transaction.atomic():
        updated = DatGiu.objects.filter(
            pk=hold.pk,
            doc_gia=doc_gia,
            trang_thai=TrangThaiDatGiu.CHO_LAY,
        ).update(
            trang_thai=TrangThaiDatGiu.DA_HUY,
            ly_do_huy="Độc giả hủy",
        )
        if updated == 0:
            raise BusinessRuleError("Không thể hủy yêu cầu đặt giữ này.")
        BanSao.objects.filter(
            pk=hold.ban_sao_id,
            trang_thai=TrangThaiBanSao.CHO_LAY,
        ).update(
            trang_thai=TrangThaiBanSao.KHA_DUNG,
            cap_nhat_luc=now,
        )
        notify_copy_available(hold.dau_tai_lieu)
    hold.refresh_from_db()
    return hold


def _cancel_all_pending_holds_for_ineligible(doc_gia: DocGia) -> None:
    """UC-08 E1: Hủy các yêu cầu Chờ lấy khi tài khoản không còn đủ điều kiện tại quầy."""
    pending = list(
        DatGiu.objects.select_related("dau_tai_lieu", "ban_sao").filter(
            doc_gia=doc_gia,
            trang_thai=TrangThaiDatGiu.CHO_LAY,
        )
    )
    if not pending:
        return
    now = timezone.now()
    with transaction.atomic():
        for hold in pending:
            updated = DatGiu.objects.filter(
                pk=hold.pk,
                trang_thai=TrangThaiDatGiu.CHO_LAY,
            ).update(
                trang_thai=TrangThaiDatGiu.DA_HUY,
                ly_do_huy="Tài khoản không đủ điều kiện",
            )
            if updated == 1:
                BanSao.objects.filter(
                    pk=hold.ban_sao_id,
                    trang_thai=TrangThaiBanSao.CHO_LAY,
                ).update(
                    trang_thai=TrangThaiBanSao.KHA_DUNG,
                    cap_nhat_luc=now,
                )
                notify_copy_available(hold.dau_tai_lieu)


def issue_holds(
    staff: NhanVien,
    doc_gia: DocGia,
    hold_ids: list[int],
) -> list[LichSuMuonTra]:
    """UC-08: Thủ thư xác nhận giao một hoặc nhiều yêu cầu đặt giữ cho độc giả."""
    if not hold_ids:
        raise BusinessRuleError("Vui lòng chọn ít nhất một yêu cầu đặt giữ để giao.")

    today = timezone.localdate()
    now = timezone.now()
    status = doc_gia.nguoi_dung.trang_thai_tai_khoan

    # Bước 3 & E1: kiểm tra lại điều kiện tài khoản trước khi giao
    ineligible_reason = None
    if status == TrangThaiTaiKhoan.NGUNG_HOAT_DONG:
        ineligible_reason = "Tài khoản độc giả đã Ngừng hoạt động."
    elif status == TrangThaiTaiKhoan.KHOA_QUYEN_MUON or doc_gia.diem_uy_tin <= 0:
        ineligible_reason = "Tài khoản độc giả đang bị khóa quyền mượn."
    elif LichSuMuonTra.objects.filter(
        doc_gia=doc_gia,
        trang_thai=TrangThaiMuon.DANG_MUON,
        han_tra__lt=today,
    ).exists():
        ineligible_reason = "Độc giả đang có sách quá hạn chưa trả."

    if ineligible_reason:
        _cancel_all_pending_holds_for_ineligible(doc_gia)
        raise BusinessRuleError(
            f"Từ chối giao sách: {ineligible_reason} Các yêu cầu chờ lấy đã được hủy."
        )

    holds = list(
        DatGiu.objects.select_related("dau_tai_lieu", "ban_sao")
        .filter(
            pk__in=hold_ids,
            doc_gia=doc_gia,
            trang_thai=TrangThaiDatGiu.CHO_LAY,
        )
        .order_by("ma_dat_giu")
    )
    if len(holds) != len(set(hold_ids)):
        raise BusinessRuleError(
            "Một hoặc nhiều yêu cầu đặt giữ không hợp lệ hoặc không còn ở trạng thái Chờ lấy."
        )

    # Nếu có yêu cầu đã quá hạn 24 giờ: hủy yêu cầu quá hạn và báo lại
    expired = [h for h in holds if h.han_den_lay < now]
    if expired:
        with transaction.atomic():
            for h in expired:
                updated = DatGiu.objects.filter(
                    pk=h.pk, trang_thai=TrangThaiDatGiu.CHO_LAY
                ).update(
                    trang_thai=TrangThaiDatGiu.DA_HUY,
                    ly_do_huy="Quá 24 giờ",
                )
                if updated == 1:
                    BanSao.objects.filter(
                        pk=h.ban_sao_id,
                        trang_thai=TrangThaiBanSao.CHO_LAY,
                    ).update(
                        trang_thai=TrangThaiBanSao.KHA_DUNG,
                        cap_nhat_luc=now,
                    )
                    notify_copy_available(h.dau_tai_lieu)
        raise BusinessRuleError(
            "Có yêu cầu đặt giữ đã quá thời hạn 24 giờ và vừa bị hủy. Vui lòng tải lại danh sách."
        )

    due_date = today + timedelta(days=reader_loan_days(doc_gia))
    created_loans = []
    with transaction.atomic():
        for hold in holds:
            updated_hold = DatGiu.objects.filter(
                pk=hold.pk,
                doc_gia=doc_gia,
                trang_thai=TrangThaiDatGiu.CHO_LAY,
            ).update(trang_thai=TrangThaiDatGiu.DA_GIAO)
            if updated_hold == 0:
                raise BusinessRuleError(
                    "Yêu cầu đặt giữ đã thay đổi trạng thái trong lúc thao tác."
                )

            updated_copy = BanSao.objects.filter(
                pk=hold.ban_sao_id,
                trang_thai=TrangThaiBanSao.CHO_LAY,
            ).update(
                trang_thai=TrangThaiBanSao.DANG_MUON,
                cap_nhat_luc=now,
            )
            if updated_copy == 0:
                raise BusinessRuleError(
                    f"Bản sao {hold.ban_sao_id} không còn ở trạng thái Chờ lấy."
                )

            loan = LichSuMuonTra.objects.create(
                dat_giu=hold,
                doc_gia=doc_gia,
                ban_sao=hold.ban_sao,
                nhan_vien_giao=staff,
                ngay_muon=today,
                han_tra=due_date,
                trang_thai=TrangThaiMuon.DANG_MUON,
            )
            created_loans.append(loan)

            # UC-12 hậu điều kiện: chuyển đăng ký thông báo của đầu sách sang Đã mượn
            DangKyThongBao.objects.filter(
                doc_gia=doc_gia,
                dau_tai_lieu=hold.dau_tai_lieu,
                trang_thai=TrangThaiDangKyThongBao.DANG_DANG_KY,
            ).update(trang_thai=TrangThaiDangKyThongBao.DA_MUON)

    return created_loans


def cancel_missing_hold(hold_id: int) -> DatGiu:
    """UC-08 E3: Sách đặt giữ không thấy trên kệ -> hủy đặt giữ, chuyển Tạm ngưng phục vụ để Quản lý xác minh."""
    hold = DatGiu.objects.select_related("ban_sao").filter(pk=hold_id).first()
    if hold is None or hold.trang_thai != TrangThaiDatGiu.CHO_LAY:
        raise BusinessRuleError("Yêu cầu đặt giữ không ở trạng thái Chờ lấy.")

    now = timezone.now()
    with transaction.atomic():
        updated = DatGiu.objects.filter(
            pk=hold.pk,
            trang_thai=TrangThaiDatGiu.CHO_LAY,
        ).update(
            trang_thai=TrangThaiDatGiu.DA_HUY,
            ly_do_huy="Sách không có trên kệ",
        )
        if updated == 0:
            raise BusinessRuleError("Yêu cầu đặt giữ đã được xử lý trước đó.")

        BanSao.objects.filter(
            pk=hold.ban_sao_id,
            trang_thai=TrangThaiBanSao.CHO_LAY,
        ).update(
            trang_thai=TrangThaiBanSao.TAM_NGUNG,
            ghi_chu="Thủ thư báo không có trên kệ khi giao sách, chờ Quản lý thư viện xác minh.",
            cap_nhat_luc=now,
        )
    hold.refresh_from_db()
    return hold


def process_return(
    staff: NhanVien,
    loan: LichSuMuonTra,
    *,
    damage_type: str | None = None,
    damage_points: int | None = None,
    damage_description: str = "",
    needs_repair: bool = False,
    compensation_method: str | None = None,
    paid_immediately: bool = False,
    today=None,
) -> dict:
    """UC-09 & UC-11: Tiếp nhận trả sách, ghi nhận vi phạm trễ hạn/hư hỏng/mất và bồi thường."""
    if loan.trang_thai != TrangThaiMuon.DANG_MUON:
        raise BusinessRuleError("Giao dịch mượn này đã được trả trước đó.")

    clean_damage = (damage_type or "").strip() or None
    clean_desc = (damage_description or "").strip()

    if clean_damage is not None:
        if clean_damage not in (
            LoaiViPham.HU_HONG_NHE,
            LoaiViPham.HU_HONG_TRUNG_BINH,
            LoaiViPham.MAT_HOAC_HU_HONG_NANG,
        ):
            raise BusinessRuleError("Loại vi phạm tình trạng tài liệu không hợp lệ.")
        if clean_damage == LoaiViPham.HU_HONG_NHE:
            if damage_points is None or not (1 <= damage_points <= 10):
                raise BusinessRuleError("Hư hỏng nhẹ chỉ được trừ từ 1 đến 10 điểm.")
        elif clean_damage == LoaiViPham.HU_HONG_TRUNG_BINH:
            if damage_points is None or not (10 <= damage_points <= 30):
                raise BusinessRuleError("Hư hỏng trung bình chỉ được trừ từ 10 đến 30 điểm.")
        elif clean_damage == LoaiViPham.MAT_HOAC_HU_HONG_NANG:
            damage_points = 50
            if compensation_method not in (
                HinhThucBoiThuong.BANG_TIEN,
                HinhThucBoiThuong.BANG_TAI_LIEU,
            ):
                raise BusinessRuleError(
                    "Vui lòng chọn hình thức bồi thường (Bằng tiền hoặc Bằng tài liệu thay thế)."
                )

    today = today or timezone.localdate()
    now = timezone.now()

    with transaction.atomic():
        updated_loan = LichSuMuonTra.objects.filter(
            pk=loan.pk,
            trang_thai=TrangThaiMuon.DANG_MUON,
        ).update(
            trang_thai=TrangThaiMuon.DA_TRA,
            ngay_tra_thuc_te=today,
            nhan_vien_nhan_tra=staff,
        )
        if updated_loan == 0:
            raise BusinessRuleError("Giao dịch mượn này đã được trả trước đó.")

        loan.refresh_from_db()
        doc_gia = DocGia.objects.select_related("nguoi_dung").get(pk=loan.doc_gia_id)
        copy = BanSao.objects.select_related("dau_tai_lieu").get(pk=loan.ban_sao_id)

        total_deducted = 0
        violations = []
        comp_obj = None
        comp_lock_reason = None

        # 1. Kiểm tra trễ hạn (UC-09 A1, UC-11 A1/E3)
        if today > loan.han_tra and not ViPham.objects.filter(
            lich_su=loan, loai_vi_pham=LoaiViPham.TRA_TRE_HAN
        ).exists():
            overdue_days = (today - loan.han_tra).days
            deduct_overdue = min(100, overdue_days)
            vp_late = ViPham.objects.create(
                lich_su=loan,
                nhan_vien=staff,
                loai_vi_pham=LoaiViPham.TRA_TRE_HAN,
                so_ngay_tre=overdue_days,
                so_diem_tru=deduct_overdue,
                ngay_ghi_nhan=now,
                mo_ta=f"Trả trễ {overdue_days} ngày (hạn trả {loan.han_tra.strftime('%d/%m/%Y')}).",
            )
            violations.append(vp_late)
            total_deducted += deduct_overdue

        # 2. Kiểm tra hư hỏng / mất (UC-09 A2/A3, UC-11)
        if clean_damage is not None:
            vp_dmg = ViPham.objects.create(
                lich_su=loan,
                nhan_vien=staff,
                loai_vi_pham=clean_damage,
                so_ngay_tre=None,
                so_diem_tru=damage_points,
                ngay_ghi_nhan=now,
                mo_ta=clean_desc or clean_damage,
            )
            violations.append(vp_dmg)
            total_deducted += damage_points

            if clean_damage == LoaiViPham.MAT_HOAC_HU_HONG_NANG:
                amount = None
                if compensation_method == HinhThucBoiThuong.BANG_TIEN:
                    amount = (copy.dau_tai_lieu.gia_tai_lieu * Decimal("1.2")).quantize(
                        Decimal("1"), rounding=ROUND_HALF_UP
                    )
                comp_status = (
                    TrangThaiBoiThuong.DA_HOAN_TAT
                    if paid_immediately
                    else TrangThaiBoiThuong.CHUA_HOAN_TAT
                )
                comp_obj = BoiThuong.objects.create(
                    vi_pham=vp_dmg,
                    hinh_thuc=compensation_method,
                    so_tien=amount,
                    trang_thai=comp_status,
                    ngay_xac_nhan=now if paid_immediately else None,
                    nhan_vien_xac_nhan=staff if paid_immediately else None,
                )
                if not paid_immediately:
                    comp_lock_reason = "Chưa hoàn tất nghĩa vụ bồi thường"

        # 3. Trừ điểm uy tín (UC-11 E4: tối thiểu là 0)
        if total_deducted > 0:
            new_score = max(0, doc_gia.diem_uy_tin - total_deducted)
            doc_gia.diem_uy_tin = new_score
            doc_gia.save(update_fields=["diem_uy_tin"])

        # 4. Khóa quyền mượn nếu cần (UC-11 Bước 7-8, E2)
        user = doc_gia.nguoi_dung
        already_locked = (
            user.trang_thai_tai_khoan != TrangThaiTaiKhoan.DANG_HOAT_DONG
        )
        lock_applied = None
        if not already_locked:
            if comp_lock_reason:
                lock_applied = comp_lock_reason
            elif doc_gia.diem_uy_tin == 0:
                lock_applied = "Điểm uy tín bằng 0"

            if lock_applied:
                user.trang_thai_tai_khoan = TrangThaiTaiKhoan.KHOA_QUYEN_MUON
                user.save(update_fields=["trang_thai_tai_khoan"])
                doc_gia.ly_do_khoa = lock_applied
                doc_gia.save(update_fields=["ly_do_khoa"])
                ThongBao.objects.create(
                    doc_gia=doc_gia,
                    tieu_de="Tài khoản bị khóa quyền mượn",
                    noi_dung=f"Quyền mượn tài liệu của bạn đã bị khóa. Lý do: {lock_applied}.",
                    loai_thong_bao=LoaiThongBao.KHOA_MO_KHOA,
                    thoi_gian_gui=now,
                )

        # 5. Cập nhật trạng thái bản sao & thông báo khả dụng (UC-09 Bước 8-9, A5, A8)
        suspend_copy = (
            clean_damage == LoaiViPham.MAT_HOAC_HU_HONG_NANG or needs_repair
        )
        if suspend_copy:
            copy.trang_thai = TrangThaiBanSao.TAM_NGUNG
            copy.save(update_fields=["trang_thai", "cap_nhat_luc"])
            notified = 0
        else:
            copy.trang_thai = TrangThaiBanSao.KHA_DUNG
            copy.save(update_fields=["trang_thai", "cap_nhat_luc"])
            notified = notify_copy_available(copy.dau_tai_lieu)

    return {
        "loan": loan,
        "violations": violations,
        "compensation": comp_obj,
        "total_deducted": total_deducted,
        "new_score": doc_gia.diem_uy_tin,
        "lock_applied": lock_applied,
        "copy_status": copy.trang_thai,
        "notified_count": notified,
    }


def complete_compensation(
    staff: NhanVien, comp: BoiThuong
) -> tuple[BoiThuong, bool]:
    """UC-11 A3: Thủ thư xác nhận hoàn tất bồi thường; mở khóa nếu đủ điều kiện và khóa do bồi thường."""
    if comp.trang_thai == TrangThaiBoiThuong.DA_HOAN_TAT:
        raise BusinessRuleError("Nghĩa vụ bồi thường này đã hoàn tất trước đó.")

    now = timezone.now()
    auto_unlocked = False
    with transaction.atomic():
        updated = BoiThuong.objects.filter(
            pk=comp.pk,
            trang_thai=TrangThaiBoiThuong.CHUA_HOAN_TAT,
        ).update(
            trang_thai=TrangThaiBoiThuong.DA_HOAN_TAT,
            ngay_xac_nhan=now,
            nhan_vien_xac_nhan=staff,
        )
        if updated == 0:
            raise BusinessRuleError("Nghĩa vụ bồi thường đã được cập nhật trước đó.")

        comp = BoiThuong.objects.select_related(
            "vi_pham__lich_su__doc_gia__nguoi_dung"
        ).get(pk=comp.pk)
        doc_gia = comp.vi_pham.lich_su.doc_gia
        user = doc_gia.nguoi_dung

        other_unpaid = BoiThuong.objects.filter(
            vi_pham__lich_su__doc_gia=doc_gia,
            trang_thai=TrangThaiBoiThuong.CHUA_HOAN_TAT,
        ).exists()

        # Chỉ tự động mở khóa nếu khóa là do bồi thường (tránh gỡ nhầm khóa thủ công hoặc lý do khác)
        locked_for_comp = (doc_gia.ly_do_khoa or "").startswith(
            "Chưa hoàn tất nghĩa vụ bồi thường"
        )
        if (
            user.trang_thai_tai_khoan == TrangThaiTaiKhoan.KHOA_QUYEN_MUON
            and doc_gia.diem_uy_tin > 0
            and not other_unpaid
            and locked_for_comp
        ):
            user.trang_thai_tai_khoan = TrangThaiTaiKhoan.DANG_HOAT_DONG
            user.save(update_fields=["trang_thai_tai_khoan"])
            doc_gia.ly_do_khoa = None
            doc_gia.save(update_fields=["ly_do_khoa"])
            ThongBao.objects.create(
                doc_gia=doc_gia,
                tieu_de="Tài khoản đã được mở khóa quyền mượn",
                noi_dung="Bạn đã hoàn tất nghĩa vụ bồi thường. Quyền mượn tài liệu đã được mở khóa.",
                loai_thong_bao=LoaiThongBao.KHOA_MO_KHOA,
                thoi_gian_gui=now,
            )
            auto_unlocked = True

    return comp, auto_unlocked


def _validate_renewal_eligibility(loan: LichSuMuonTra, *, today=None) -> None:
    today = today or timezone.localdate()
    user_status = loan.doc_gia.nguoi_dung.trang_thai_tai_khoan
    if user_status in (
        TrangThaiTaiKhoan.KHOA_QUYEN_MUON,
        TrangThaiTaiKhoan.NGUNG_HOAT_DONG,
    ):
        raise BusinessRuleError(
            "Tài khoản độc giả đang bị khóa quyền mượn hoặc ngừng hoạt động, không thể gia hạn."
        )
    if loan.trang_thai != TrangThaiMuon.DANG_MUON:
        raise BusinessRuleError("Giao dịch không ở trạng thái Đang mượn.")
    if loan.han_tra < today:
        raise BusinessRuleError(
            "Tài liệu đã quá hạn, không đủ điều kiện gia hạn. Vui lòng thực hiện trả sách."
        )
    if loan.da_gia_han:
        raise BusinessRuleError(
            "Tài liệu này đã được gia hạn, không thể gia hạn thêm lần nữa."
        )


def approve_renewal(
    loan: LichSuMuonTra,
    *,
    so_ngay_gia_han: int,
    ly_do_gia_han: str,
    today=None,
) -> LichSuMuonTra:
    """UC-10 / RB-15: Duyệt gia hạn tối đa 1 lần, từ 1 đến 15 ngày."""
    _validate_renewal_eligibility(loan, today=today)
    reason = (ly_do_gia_han or "").strip()
    if not reason:
        raise BusinessRuleError("Vui lòng nhập lý do và minh chứng gia hạn.")
    if not isinstance(so_ngay_gia_han, int) or not (1 <= so_ngay_gia_han <= 15):
        raise BusinessRuleError("Số ngày gia hạn phải là số nguyên từ 1 đến 15.")

    new_due = loan.han_tra + timedelta(days=so_ngay_gia_han)
    now = timezone.now()
    with transaction.atomic():
        updated = LichSuMuonTra.objects.filter(
            pk=loan.pk,
            trang_thai=TrangThaiMuon.DANG_MUON,
            da_gia_han=False,
        ).update(
            han_tra=new_due,
            da_gia_han=True,
            so_ngay_gia_han=so_ngay_gia_han,
            ly_do_gia_han=reason,
        )
        if updated == 0:
            raise BusinessRuleError("Không thể cập nhật gia hạn cho giao dịch này.")

        ThongBao.objects.create(
            doc_gia=loan.doc_gia,
            tieu_de=f"Duyệt gia hạn [#LS-{loan.pk}]: {loan.ban_sao.dau_tai_lieu.ten_tai_lieu}"[:150],
            noi_dung=(
                f"Yêu cầu gia hạn thêm {so_ngay_gia_han} ngày đã được duyệt. "
                f"Hạn trả mới: {new_due.strftime('%d/%m/%Y')}. Lý do/minh chứng: {reason}."
            ),
            loai_thong_bao=LoaiThongBao.KET_QUA_GIA_HAN,
            thoi_gian_gui=now,
        )
    loan.refresh_from_db()
    return loan


def reject_renewal(
    loan: LichSuMuonTra,
    *,
    ly_do_tu_choi: str,
    today=None,
) -> ThongBao:
    """UC-10 A2: Từ chối gia hạn, giữ nguyên hạn trả và lưu lý do vào THONG_BAO (không thêm cột)."""
    _validate_renewal_eligibility(loan, today=today)
    reason = (ly_do_tu_choi or "").strip()
    if not reason:
        raise BusinessRuleError("Vui lòng nhập lý do từ chối gia hạn.")

    return ThongBao.objects.create(
        doc_gia=loan.doc_gia,
        tieu_de=f"Từ chối gia hạn [#LS-{loan.pk}]: {loan.ban_sao.dau_tai_lieu.ten_tai_lieu}"[:150],
        noi_dung=(
            f"Yêu cầu gia hạn tài liệu '{loan.ban_sao.dau_tai_lieu.ten_tai_lieu}' bị từ chối. "
            f"Hạn trả giữ nguyên ({loan.han_tra.strftime('%d/%m/%Y')}). Lý do từ chối: {reason}."
        ),
        loai_thong_bao=LoaiThongBao.KET_QUA_GIA_HAN,
        thoi_gian_gui=timezone.now(),
    )


def subscribe_availability(doc_gia: DocGia, title: DauTaiLieu) -> DangKyThongBao:
    """UC-12 / RB-16: Đăng ký nhận thông báo khi đầu tài liệu hết bản sao khả dụng."""
    if (
        doc_gia.nguoi_dung.trang_thai_tai_khoan
        == TrangThaiTaiKhoan.NGUNG_HOAT_DONG
    ):
        raise BusinessRuleError("Tài khoản đã Ngừng hoạt động.")
    if title.trang_thai_luu_hanh != TrangThaiLuuHanh.DANG_LUU_HANH:
        raise BusinessRuleError("Tài liệu này hiện không còn lưu hành.")

    copies = BanSao.objects.filter(dau_tai_lieu=title).exclude(
        trang_thai=TrangThaiBanSao.DA_THU_HOI
    )
    if copies.filter(trang_thai=TrangThaiBanSao.KHA_DUNG).exists():
        raise BusinessRuleError(
            "Tài liệu hiện còn bản sao khả dụng, vui lòng đặt mượn trực tuyến."
        )
    total = copies.count()
    if total > 0 and copies.filter(
        trang_thai=TrangThaiBanSao.CHI_DOC_TAI_THU_VIEN
    ).count() == total:
        raise BusinessRuleError(
            "Tài liệu này chỉ được đọc tại thư viện, không có đăng ký nhận thông báo."
        )

    if DangKyThongBao.objects.filter(
        doc_gia=doc_gia,
        dau_tai_lieu=title,
        trang_thai=TrangThaiDangKyThongBao.DANG_DANG_KY,
    ).exists():
        raise BusinessRuleError("Bạn đã đăng ký nhận thông báo cho tài liệu này.")

    try:
        return DangKyThongBao.objects.create(
            doc_gia=doc_gia,
            dau_tai_lieu=title,
            trang_thai=TrangThaiDangKyThongBao.DANG_DANG_KY,
        )
    except IntegrityError as exc:
        raise BusinessRuleError(
            "Bạn đã đăng ký nhận thông báo cho tài liệu này."
        ) from exc


def cancel_subscription(doc_gia: DocGia, sub_id: int) -> DangKyThongBao:
    """UC-12 A1: Hủy đăng ký nhận thông báo."""
    sub = DangKyThongBao.objects.filter(pk=sub_id, doc_gia=doc_gia).first()
    if sub is None:
        raise BusinessRuleError("Không tìm thấy đăng ký thông báo của bạn.")
    if sub.trang_thai != TrangThaiDangKyThongBao.DANG_DANG_KY:
        raise BusinessRuleError("Đăng ký này không còn ở trạng thái Đang đăng ký.")
    sub.trang_thai = TrangThaiDangKyThongBao.DA_HUY
    sub.save(update_fields=["trang_thai"])
    return sub
