"""Dịch vụ tổng hợp 4 báo cáo thống kê BC-01..BC-04 (UC-25)."""
from datetime import date

from django.db.models import Count, Q, Sum

from library.constants import (
    LoaiDocGia,
    LoaiViPham,
    TrangThaiBanSao,
    TrangThaiBienBan,
    TrangThaiLuuHanh,
    TrangThaiMuon,
    TrangThaiTaiKhoan,
    VaiTroNhanVien,
)
from library.models import (
    BanSao,
    BienBanKiemKe,
    DauTaiLieu,
    DocGia,
    LichSuMuonTra,
    NhanVien,
    ViPham,
)


def build_bc01() -> dict:
    """BC-01: Tình trạng tài nguyên (tại thời điểm hiện tại)."""
    titles_active = DauTaiLieu.objects.filter(
        trang_thai_luu_hanh=TrangThaiLuuHanh.DANG_LUU_HANH
    ).count()
    titles_discontinued = DauTaiLieu.objects.filter(
        trang_thai_luu_hanh=TrangThaiLuuHanh.NGUNG_LUU_HANH
    ).count()

    copy_counts = {
        status: BanSao.objects.filter(trang_thai=status).count()
        for status in TrangThaiBanSao.values
    }
    total_copies = sum(copy_counts.values())
    problem_copies = (
        copy_counts[TrangThaiBanSao.TAM_NGUNG] + copy_counts[TrangThaiBanSao.THAT_LAC]
    )
    ratio_pct = round((problem_copies * 100.0 / total_copies), 2) if total_copies else 0.0

    return {
        "titles_active": titles_active,
        "titles_discontinued": titles_discontinued,
        "titles_total": titles_active + titles_discontinued,
        "copy_counts": copy_counts,
        "total_copies": total_copies,
        "problem_copies": problem_copies,
        "ratio_pct": ratio_pct,
    }


def build_bc02(tu_ngay: date | None = None, den_ngay: date | None = None) -> dict:
    """BC-02: Kết quả kiểm kê theo các đợt đã lập biên bản."""
    qs = BienBanKiemKe.objects.select_related("nhan_vien__nguoi_dung").filter(
        trang_thai=TrangThaiBienBan.DA_LAP_BIEN_BAN
    )
    if tu_ngay:
        qs = qs.filter(ngay_kiem_ke__date__gte=tu_ngay)
    if den_ngay:
        qs = qs.filter(ngay_kiem_ke__date__lte=den_ngay)
    audits = list(qs.order_by("-ngay_kiem_ke", "-ma_bien_ban"))
    totals = qs.aggregate(
        tong_kiem=Sum("tong_so_kiem"),
        tong_khop=Sum("so_khop"),
        tong_that_lac=Sum("so_that_lac"),
        tong_sai_lech=Sum("so_sai_lech"),
    )
    return {"audits": audits, "totals": totals}


def build_bc03(tu_ngay: date | None = None, den_ngay: date | None = None) -> dict:
    """BC-03: Mượn – trả và vi phạm trong khoảng thời gian."""
    loans_q = LichSuMuonTra.objects.all()
    returns_q = LichSuMuonTra.objects.filter(trang_thai=TrangThaiMuon.DA_TRA)
    viol_q = ViPham.objects.all()

    if tu_ngay:
        loans_q = loans_q.filter(ngay_muon__gte=tu_ngay)
        returns_q = returns_q.filter(ngay_tra_thuc_te__gte=tu_ngay)
        viol_q = viol_q.filter(ngay_ghi_nhan__date__gte=tu_ngay)
    if den_ngay:
        loans_q = loans_q.filter(ngay_muon__lte=den_ngay)
        returns_q = returns_q.filter(ngay_tra_thuc_te__lte=den_ngay)
        viol_q = viol_q.filter(ngay_ghi_nhan__date__lte=den_ngay)

    top_titles = list(
        loans_q.values(
            "ban_sao__dau_tai_lieu_id",
            "ban_sao__dau_tai_lieu__ten_tai_lieu",
            "ban_sao__dau_tai_lieu__tac_gia",
        )
        .annotate(so_luot_muon=Count("ma_lich_su"))
        .order_by("-so_luot_muon", "ban_sao__dau_tai_lieu_id")[:10]
    )
    return {
        "so_luot_muon": loans_q.count(),
        "so_luot_tra": returns_q.count(),
        "so_luot_tra_tre": viol_q.filter(
            loai_vi_pham=LoaiViPham.TRA_TRE_HAN
        ).count(),
        "so_hu_hong_mat": viol_q.exclude(
            loai_vi_pham=LoaiViPham.TRA_TRE_HAN
        ).count(),
        "top_titles": top_titles,
    }


def build_bc04() -> dict:
    """BC-04: Thống kê tài khoản độc giả và nhân viên (tại thời điểm hiện tại)."""
    reader_by_status = {
        st: DocGia.objects.filter(nguoi_dung__trang_thai_tai_khoan=st).count()
        for st in TrangThaiTaiKhoan.values
    }
    reader_by_type = {
        tp: DocGia.objects.filter(loai_doc_gia=tp).count()
        for tp in LoaiDocGia.values
    }
    staff_by_role = {
        role: NhanVien.objects.filter(
            vai_tro=role,
            nguoi_dung__trang_thai_tai_khoan=TrangThaiTaiKhoan.DANG_HOAT_DONG,
        ).count()
        for role in VaiTroNhanVien.values
    }
    staff_inactive = NhanVien.objects.filter(
        nguoi_dung__trang_thai_tai_khoan=TrangThaiTaiKhoan.NGUNG_HOAT_DONG
    ).count()

    return {
        "reader_by_status": reader_by_status,
        "reader_by_type": reader_by_type,
        "reader_total": sum(reader_by_status.values()),
        "staff_by_role": staff_by_role,
        "staff_inactive": staff_inactive,
        "staff_total": sum(staff_by_role.values()) + staff_inactive,
    }
