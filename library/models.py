"""Lược đồ 13 bảng CSDL bám sát tuyệt đối DA1_1.4.2.docx (Mục 3.6.2, không thêm cột)."""
from django.contrib.auth.hashers import check_password, make_password
from django.db import models
from django.db.models import Q
from django.utils import timezone

from library.constants import (
    HinhThucBoiThuong,
    KetQuaKiemKe,
    LoaiDocGia,
    LoaiKiemKe,
    LoaiTaiKhoan,
    LoaiThongBao,
    LoaiViPham,
    TrangThaiBanSao,
    TrangThaiBienBan,
    TrangThaiBoiThuong,
    TrangThaiDangKyThongBao,
    TrangThaiDatGiu,
    TrangThaiLuuHanh,
    TrangThaiMuon,
    TrangThaiTaiKhoan,
    TrangThaiThongBao,
    VaiTroNhanVien,
)


class NguoiDung(models.Model):
    ma_nguoi_dung = models.AutoField(primary_key=True)
    loai_tai_khoan = models.CharField(max_length=10, choices=LoaiTaiKhoan.choices)
    ten_dang_nhap = models.CharField(max_length=30)
    mat_khau_bam = models.CharField(max_length=128)
    ho_ten = models.CharField(max_length=100)
    so_dien_thoai = models.CharField(max_length=15, null=True, blank=True)
    trang_thai_tai_khoan = models.CharField(
        max_length=20,
        choices=TrangThaiTaiKhoan.choices,
        default=TrangThaiTaiKhoan.DANG_HOAT_DONG,
    )
    ngay_tao = models.DateTimeField(default=timezone.now)
    dang_nhap_gan_nhat = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "NGUOI_DUNG"
        constraints = [
            models.UniqueConstraint(
                fields=["loai_tai_khoan", "ten_dang_nhap"],
                name="uq_nguoi_dung_loai_ten_dang_nhap",
            ),
            models.CheckConstraint(
                condition=Q(loai_tai_khoan__in=LoaiTaiKhoan.values),
                name="ck_nguoi_dung_loai_tai_khoan",
            ),
            models.CheckConstraint(
                condition=Q(trang_thai_tai_khoan__in=TrangThaiTaiKhoan.values),
                name="ck_nguoi_dung_trang_thai",
            ),
            models.CheckConstraint(
                condition=~Q(
                    loai_tai_khoan=LoaiTaiKhoan.NHAN_VIEN,
                    trang_thai_tai_khoan=TrangThaiTaiKhoan.KHOA_QUYEN_MUON,
                ),
                name="ck_nguoi_dung_nhan_vien_khong_khoa_muon",
            ),
        ]

    def __str__(self):
        return f"{self.ten_dang_nhap} ({self.ho_ten})"

    def set_password(self, raw_password: str) -> None:
        self.mat_khau_bam = make_password(raw_password)

    def check_password(self, raw_password: str) -> bool:
        return check_password(raw_password, self.mat_khau_bam)

    @property
    def vai_tro(self) -> str:
        if self.loai_tai_khoan == LoaiTaiKhoan.NHAN_VIEN:
            return self.nhan_vien.vai_tro
        return LoaiTaiKhoan.DOC_GIA

    @property
    def is_staff_account(self) -> bool:
        return self.loai_tai_khoan == LoaiTaiKhoan.NHAN_VIEN

    @property
    def is_active(self) -> bool:
        return self.trang_thai_tai_khoan != TrangThaiTaiKhoan.NGUNG_HOAT_DONG


class DocGia(models.Model):
    nguoi_dung = models.OneToOneField(
        NguoiDung,
        on_delete=models.PROTECT,
        primary_key=True,
        db_column="ma_nguoi_dung",
        related_name="doc_gia",
    )
    ma_so_sv_gv = models.CharField(max_length=20, unique=True)
    loai_doc_gia = models.CharField(max_length=10, choices=LoaiDocGia.choices)
    khoa_don_vi = models.CharField(max_length=100)
    diem_uy_tin = models.IntegerField(default=100)
    ngay_dat_lai_diem = models.DateField(default=timezone.localdate)
    ly_do_khoa = models.CharField(max_length=255, null=True, blank=True)

    class Meta:
        db_table = "DOC_GIA"
        constraints = [
            models.CheckConstraint(
                condition=Q(loai_doc_gia__in=LoaiDocGia.values),
                name="ck_doc_gia_loai",
            ),
            models.CheckConstraint(
                condition=Q(diem_uy_tin__gte=0, diem_uy_tin__lte=100),
                name="ck_doc_gia_diem_uy_tin",
            ),
        ]

    def __str__(self):
        return f"{self.ma_so_sv_gv} - {self.nguoi_dung.ho_ten}"


class NhanVien(models.Model):
    nguoi_dung = models.OneToOneField(
        NguoiDung,
        on_delete=models.PROTECT,
        primary_key=True,
        db_column="ma_nguoi_dung",
        related_name="nhan_vien",
    )
    vai_tro = models.CharField(max_length=20, choices=VaiTroNhanVien.choices)
    ngay_gan_vai_tro = models.DateField(default=timezone.localdate)

    class Meta:
        db_table = "NHAN_VIEN"
        constraints = [
            models.CheckConstraint(
                condition=Q(vai_tro__in=VaiTroNhanVien.values),
                name="ck_nhan_vien_vai_tro",
            ),
        ]

    def __str__(self):
        return f"{self.nguoi_dung.ten_dang_nhap} ({self.vai_tro})"


_COVER_ICON_RULES = (
    ("ic-cat-ref", ("tra cứu", "từ điển", "bách khoa", "ngoại ngữ", "tiếng anh")),
    (
        "ic-cat-tech",
        (
            "công nghệ",
            "tin học",
            "lập trình",
            "web",
            "dữ liệu",
            "csdl",
            "mạng",
            "hệ thống",
            "python",
            "java",
            "cntt",
        ),
    ),
    ("ic-cat-econ", ("kinh tế", "quản trị", "tài chính", "kế toán", "marketing", "kinh doanh")),
    ("ic-cat-math", ("toán", "giải tích", "đại số", "xác suất", "vật lý", "kỹ thuật")),
    ("ic-cat-law", ("luật", "pháp lý", "chính trị", "triết")),
)


class DauTaiLieu(models.Model):
    ma_dau_tai_lieu = models.CharField(max_length=20, primary_key=True)
    ten_tai_lieu = models.CharField(max_length=255)
    tac_gia = models.CharField(max_length=255)
    the_loai = models.CharField(max_length=100)
    nha_xuat_ban = models.CharField(max_length=150)
    nam_xuat_ban = models.IntegerField()
    isbn = models.CharField(max_length=20, unique=True, null=True, blank=True)
    so_trang = models.IntegerField(null=True, blank=True)
    kich_thuoc = models.CharField(max_length=30, null=True, blank=True)
    gia_tai_lieu = models.DecimalField(max_digits=12, decimal_places=0)
    mo_ta = models.TextField(null=True, blank=True)
    trang_thai_luu_hanh = models.CharField(
        max_length=20,
        choices=TrangThaiLuuHanh.choices,
        default=TrangThaiLuuHanh.DANG_LUU_HANH,
    )

    class Meta:
        db_table = "DAU_TAI_LIEU"
        constraints = [
            models.CheckConstraint(
                condition=Q(so_trang__isnull=True) | Q(so_trang__gt=0),
                name="ck_dau_tai_lieu_so_trang",
            ),
            models.CheckConstraint(
                condition=Q(gia_tai_lieu__gte=0),
                name="ck_dau_tai_lieu_gia_khong_am",
            ),
            models.CheckConstraint(
                condition=Q(trang_thai_luu_hanh__in=TrangThaiLuuHanh.values),
                name="ck_dau_tai_lieu_trang_thai",
            ),
        ]

    def clean(self):
        if isinstance(self.isbn, str):
            self.isbn = self.isbn.strip() or None

    def save(self, *args, **kwargs):
        if isinstance(self.isbn, str):
            self.isbn = self.isbn.strip() or None
        super().save(*args, **kwargs)

    @property
    def cover_tone(self) -> int:
        return sum(ord(ch) for ch in (self.ma_dau_tai_lieu or "")) % 6

    @property
    def cover_icon(self) -> str:
        text = f"{self.the_loai} {self.ten_tai_lieu}".lower()
        for icon_id, keywords in _COVER_ICON_RULES:
            if any(kw in text for kw in keywords):
                return icon_id
        return "ic-book"

    def __str__(self):
        return f"{self.ma_dau_tai_lieu} - {self.ten_tai_lieu}"


class BanSao(models.Model):
    ma_ban_sao = models.CharField(max_length=20, primary_key=True)
    dau_tai_lieu = models.ForeignKey(
        DauTaiLieu,
        on_delete=models.PROTECT,
        db_column="ma_dau_tai_lieu",
        related_name="ban_sao_set",
    )
    vi_tri_luu_tru = models.CharField(max_length=100)
    ngay_nhap = models.DateField()
    trang_thai = models.CharField(
        max_length=30,
        choices=TrangThaiBanSao.choices,
        default=TrangThaiBanSao.KHA_DUNG,
    )
    ghi_chu = models.TextField(null=True, blank=True)
    ly_do_thu_hoi = models.CharField(max_length=255, null=True, blank=True)
    ngay_thu_hoi = models.DateTimeField(null=True, blank=True)
    cap_nhat_luc = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "BAN_SAO"
        constraints = [
            models.CheckConstraint(
                condition=Q(trang_thai__in=TrangThaiBanSao.values),
                name="ck_ban_sao_trang_thai",
            ),
        ]

    def __str__(self):
        return f"{self.ma_ban_sao} ({self.trang_thai})"


class DatGiu(models.Model):
    ma_dat_giu = models.AutoField(primary_key=True)
    doc_gia = models.ForeignKey(
        DocGia,
        on_delete=models.PROTECT,
        db_column="ma_doc_gia",
        related_name="dat_giu_set",
    )
    dau_tai_lieu = models.ForeignKey(
        DauTaiLieu,
        on_delete=models.PROTECT,
        db_column="ma_dau_tai_lieu",
        related_name="dat_giu_set",
    )
    ban_sao = models.ForeignKey(
        BanSao,
        on_delete=models.PROTECT,
        db_column="ma_ban_sao",
        related_name="dat_giu_set",
    )
    thoi_diem_dat = models.DateTimeField(default=timezone.now)
    han_den_lay = models.DateTimeField()
    trang_thai = models.CharField(max_length=10, choices=TrangThaiDatGiu.choices)
    ly_do_huy = models.CharField(max_length=100, null=True, blank=True)

    class Meta:
        db_table = "DAT_GIU"
        constraints = [
            models.CheckConstraint(
                condition=Q(trang_thai__in=TrangThaiDatGiu.values),
                name="ck_dat_giu_trang_thai",
            ),
            models.UniqueConstraint(
                fields=["ban_sao"],
                condition=Q(trang_thai=TrangThaiDatGiu.CHO_LAY),
                name="uq_dat_giu_ban_sao_cho_lay",
            ),
        ]


class LichSuMuonTra(models.Model):
    ma_lich_su = models.AutoField(primary_key=True)
    dat_giu = models.OneToOneField(
        DatGiu,
        on_delete=models.PROTECT,
        db_column="ma_dat_giu",
        related_name="lich_su_muon_tra",
    )
    doc_gia = models.ForeignKey(
        DocGia,
        on_delete=models.PROTECT,
        db_column="ma_doc_gia",
        related_name="lich_su_muon_tra_set",
    )
    ban_sao = models.ForeignKey(
        BanSao,
        on_delete=models.PROTECT,
        db_column="ma_ban_sao",
        related_name="lich_su_muon_tra_set",
    )
    nhan_vien_giao = models.ForeignKey(
        NhanVien,
        on_delete=models.PROTECT,
        db_column="ma_nhan_vien_giao",
        related_name="luot_giao_set",
    )
    nhan_vien_nhan_tra = models.ForeignKey(
        NhanVien,
        on_delete=models.PROTECT,
        db_column="ma_nhan_vien_nhan_tra",
        null=True,
        blank=True,
        related_name="luot_nhan_tra_set",
    )
    ngay_muon = models.DateField()
    han_tra = models.DateField()
    ngay_tra_thuc_te = models.DateField(null=True, blank=True)
    trang_thai = models.CharField(max_length=15, choices=TrangThaiMuon.choices)
    da_gia_han = models.BooleanField(default=False)
    so_ngay_gia_han = models.IntegerField(default=0)
    ly_do_gia_han = models.TextField(null=True, blank=True)

    class Meta:
        db_table = "LICH_SU_MUON_TRA"
        constraints = [
            models.CheckConstraint(
                condition=Q(trang_thai__in=TrangThaiMuon.values),
                name="ck_lich_su_trang_thai",
            ),
            models.CheckConstraint(
                condition=Q(so_ngay_gia_han__gte=0, so_ngay_gia_han__lte=15),
                name="ck_lich_su_so_ngay_gia_han",
            ),
            models.UniqueConstraint(
                fields=["ban_sao"],
                condition=Q(trang_thai=TrangThaiMuon.DANG_MUON),
                name="uq_lich_su_ban_sao_dang_muon",
            ),
        ]


class ViPham(models.Model):
    ma_vi_pham = models.AutoField(primary_key=True)
    lich_su = models.ForeignKey(
        LichSuMuonTra,
        on_delete=models.PROTECT,
        db_column="ma_lich_su",
        related_name="vi_pham_set",
    )
    nhan_vien = models.ForeignKey(
        NhanVien,
        on_delete=models.PROTECT,
        db_column="ma_nhan_vien",
        related_name="vi_pham_ghi_nhan_set",
    )
    loai_vi_pham = models.CharField(max_length=50, choices=LoaiViPham.choices)
    so_ngay_tre = models.IntegerField(null=True, blank=True)
    so_diem_tru = models.IntegerField()
    ngay_ghi_nhan = models.DateTimeField(default=timezone.now)
    mo_ta = models.TextField(null=True, blank=True)

    class Meta:
        db_table = "VI_PHAM"
        constraints = [
            models.CheckConstraint(
                condition=Q(loai_vi_pham__in=LoaiViPham.values),
                name="ck_vi_pham_loai",
            ),
            models.CheckConstraint(
                condition=Q(so_ngay_tre__isnull=True) | Q(so_ngay_tre__gt=0),
                name="ck_vi_pham_so_ngay_tre",
            ),
            models.CheckConstraint(
                condition=Q(so_diem_tru__gte=1, so_diem_tru__lte=100),
                name="ck_vi_pham_so_diem_tru",
            ),
        ]


class BoiThuong(models.Model):
    ma_boi_thuong = models.AutoField(primary_key=True)
    vi_pham = models.OneToOneField(
        ViPham,
        on_delete=models.PROTECT,
        db_column="ma_vi_pham",
        related_name="boi_thuong",
    )
    hinh_thuc = models.CharField(max_length=30, choices=HinhThucBoiThuong.choices)
    so_tien = models.DecimalField(
        max_digits=12, decimal_places=0, null=True, blank=True
    )
    trang_thai = models.CharField(max_length=20, choices=TrangThaiBoiThuong.choices)
    ngay_xac_nhan = models.DateTimeField(null=True, blank=True)
    nhan_vien_xac_nhan = models.ForeignKey(
        NhanVien,
        on_delete=models.PROTECT,
        db_column="ma_nhan_vien_xac_nhan",
        null=True,
        blank=True,
        related_name="boi_thuong_xac_nhan_set",
    )

    class Meta:
        db_table = "BOI_THUONG"
        constraints = [
            models.CheckConstraint(
                condition=Q(hinh_thuc__in=HinhThucBoiThuong.values),
                name="ck_boi_thuong_hinh_thuc",
            ),
            models.CheckConstraint(
                condition=Q(trang_thai__in=TrangThaiBoiThuong.values),
                name="ck_boi_thuong_trang_thai",
            ),
            models.CheckConstraint(
                condition=Q(so_tien__isnull=True) | Q(so_tien__gte=0),
                name="ck_boi_thuong_so_tien",
            ),
        ]


class ThongBao(models.Model):
    ma_thong_bao = models.AutoField(primary_key=True)
    doc_gia = models.ForeignKey(
        DocGia,
        on_delete=models.PROTECT,
        db_column="ma_doc_gia",
        related_name="thong_bao_set",
    )
    tieu_de = models.CharField(max_length=150)
    noi_dung = models.TextField()
    loai_thong_bao = models.CharField(max_length=40, choices=LoaiThongBao.choices)
    thoi_gian_gui = models.DateTimeField(default=timezone.now)
    trang_thai = models.CharField(
        max_length=10,
        choices=TrangThaiThongBao.choices,
        default=TrangThaiThongBao.CHUA_DOC,
    )

    class Meta:
        db_table = "THONG_BAO"
        constraints = [
            models.CheckConstraint(
                condition=Q(loai_thong_bao__in=LoaiThongBao.values),
                name="ck_thong_bao_loai",
            ),
            models.CheckConstraint(
                condition=Q(trang_thai__in=TrangThaiThongBao.values),
                name="ck_thong_bao_trang_thai",
            ),
        ]


class DangKyThongBao(models.Model):
    ma_dang_ky = models.AutoField(primary_key=True)
    doc_gia = models.ForeignKey(
        DocGia,
        on_delete=models.PROTECT,
        db_column="ma_doc_gia",
        related_name="dang_ky_thong_bao_set",
    )
    dau_tai_lieu = models.ForeignKey(
        DauTaiLieu,
        on_delete=models.PROTECT,
        db_column="ma_dau_tai_lieu",
        related_name="dang_ky_thong_bao_set",
    )
    ngay_dang_ky = models.DateTimeField(default=timezone.now)
    trang_thai = models.CharField(
        max_length=15, choices=TrangThaiDangKyThongBao.choices
    )

    class Meta:
        db_table = "DANG_KY_THONG_BAO"
        constraints = [
            models.CheckConstraint(
                condition=Q(trang_thai__in=TrangThaiDangKyThongBao.values),
                name="ck_dang_ky_thong_bao_trang_thai",
            ),
            models.UniqueConstraint(
                fields=["doc_gia", "dau_tai_lieu"],
                condition=Q(trang_thai=TrangThaiDangKyThongBao.DANG_DANG_KY),
                name="uq_dang_ky_tb_active",
            ),
        ]


class BienBanKiemKe(models.Model):
    ma_bien_ban = models.AutoField(primary_key=True)
    nhan_vien = models.ForeignKey(
        NhanVien,
        on_delete=models.PROTECT,
        db_column="ma_nhan_vien",
        related_name="bien_ban_kiem_ke_set",
    )
    loai_kiem_ke = models.CharField(max_length=10, choices=LoaiKiemKe.choices)
    pham_vi = models.CharField(max_length=255)
    ngay_kiem_ke = models.DateTimeField(default=timezone.now)
    tong_so_kiem = models.IntegerField()
    so_khop = models.IntegerField()
    so_that_lac = models.IntegerField()
    so_sai_lech = models.IntegerField()
    trang_thai = models.CharField(max_length=20, choices=TrangThaiBienBan.choices)

    class Meta:
        db_table = "BIEN_BAN_KIEM_KE"
        constraints = [
            models.CheckConstraint(
                condition=Q(loai_kiem_ke__in=LoaiKiemKe.values),
                name="ck_bien_ban_loai",
            ),
            models.CheckConstraint(
                condition=Q(trang_thai__in=TrangThaiBienBan.values),
                name="ck_bien_ban_trang_thai",
            ),
            models.CheckConstraint(
                condition=Q(
                    tong_so_kiem__gte=0,
                    so_khop__gte=0,
                    so_that_lac__gte=0,
                    so_sai_lech__gte=0,
                ),
                name="ck_bien_ban_so_luong_khong_am",
            ),
        ]


class ChiTietKiemKe(models.Model):
    pk = models.CompositePrimaryKey("bien_ban_id", "ban_sao_id")
    bien_ban = models.ForeignKey(
        BienBanKiemKe,
        on_delete=models.PROTECT,
        db_column="ma_bien_ban",
        related_name="chi_tiet_set",
    )
    ban_sao = models.ForeignKey(
        BanSao,
        on_delete=models.PROTECT,
        db_column="ma_ban_sao",
        related_name="chi_tiet_kiem_ke_set",
    )
    ket_qua = models.CharField(max_length=25, choices=KetQuaKiemKe.choices)
    ghi_chu = models.TextField(null=True, blank=True)

    class Meta:
        db_table = "CHI_TIET_KIEM_KE"
        constraints = [
            models.CheckConstraint(
                condition=Q(ket_qua__in=KetQuaKiemKe.values),
                name="ck_chi_tiet_kiem_ke_ket_qua",
            ),
        ]
