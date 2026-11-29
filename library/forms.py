"""Biểu mẫu Django cho phân hệ xác thực và quản lý tài khoản (UC-01..UC-05, UC-23)."""
from django import forms
from django.utils import timezone

from library.constants import (
    DO_DAI_MAT_KHAU_TOI_THIEU,
    HinhThucBoiThuong,
    LoaiDocGia,
    LoaiKiemKe,
    LoaiViPham,
    TrangThaiBanSao,
    VaiTroNhanVien,
)


def _username_attrs(placeholder: str) -> dict:
    return {
        "class": "form-control",
        "autocomplete": "username",
        "spellcheck": "false",
        "autocapitalize": "none",
        "autocorrect": "off",
        "enterkeyhint": "next",
        "placeholder": placeholder,
    }


def _password_attrs(autocomplete: str, enterkeyhint: str = "done") -> dict:
    return {
        "class": "form-control",
        "autocomplete": autocomplete,
        "enterkeyhint": enterkeyhint,
    }


class LoginForm(forms.Form):
    ten_dang_nhap = forms.CharField(
        label="Tên đăng nhập",
        max_length=30,
        error_messages={"required": "Vui lòng nhập tên đăng nhập."},
        widget=forms.TextInput(attrs=_username_attrs("Nhập tên đăng nhập")),
    )
    mat_khau = forms.CharField(
        label="Mật khẩu",
        error_messages={"required": "Vui lòng nhập mật khẩu."},
        widget=forms.PasswordInput(attrs=_password_attrs("current-password", "done")),
    )


class ChangePasswordForm(forms.Form):
    mat_khau_hien_tai = forms.CharField(
        label="Mật khẩu hiện tại",
        error_messages={"required": "Vui lòng nhập mật khẩu hiện tại."},
        widget=forms.PasswordInput(attrs=_password_attrs("current-password", "next")),
    )
    mat_khau_moi = forms.CharField(
        label=f"Mật khẩu mới (tối thiểu {DO_DAI_MAT_KHAU_TOI_THIEU} ký tự)",
        min_length=DO_DAI_MAT_KHAU_TOI_THIEU,
        error_messages={
            "required": "Vui lòng nhập mật khẩu mới.",
            "min_length": f"Mật khẩu mới phải có ít nhất {DO_DAI_MAT_KHAU_TOI_THIEU} ký tự.",
        },
        widget=forms.PasswordInput(attrs=_password_attrs("new-password", "next")),
    )
    xac_nhan_mat_khau = forms.CharField(
        label="Xác nhận mật khẩu mới",
        error_messages={"required": "Vui lòng xác nhận mật khẩu mới."},
        widget=forms.PasswordInput(attrs=_password_attrs("new-password", "done")),
    )

    def clean(self):
        cleaned = super().clean()
        pw1 = cleaned.get("mat_khau_moi")
        pw2 = cleaned.get("xac_nhan_mat_khau")
        if pw1 and pw2 and pw1 != pw2:
            self.add_error("xac_nhan_mat_khau", "Xác nhận mật khẩu mới không khớp.")
        return cleaned


class ReaderCreateForm(forms.Form):
    ma_so_sv_gv = forms.CharField(
        label="Mã số sinh viên / giảng viên (MSSV/MSGV)",
        max_length=20,
        error_messages={"required": "Vui lòng nhập MSSV hoặc MSGV."},
        widget=forms.TextInput(attrs=_username_attrs("Ví dụ: 22110001 hoặc GV001")),
    )
    ho_ten = forms.CharField(
        label="Họ và tên",
        max_length=100,
        error_messages={"required": "Vui lòng nhập họ tên độc giả."},
        widget=forms.TextInput(
            attrs={"class": "form-control", "autocomplete": "name", "enterkeyhint": "next"}
        ),
    )
    loai_doc_gia = forms.ChoiceField(
        label="Loại độc giả",
        choices=LoaiDocGia.choices,
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    khoa_don_vi = forms.CharField(
        label="Khoa / Đơn vị",
        max_length=100,
        error_messages={"required": "Vui lòng nhập khoa hoặc đơn vị."},
        widget=forms.TextInput(
            attrs={"class": "form-control", "enterkeyhint": "next"}
        ),
    )
    so_dien_thoai = forms.CharField(
        label="Số điện thoại (tùy chọn)",
        max_length=15,
        required=False,
        widget=forms.TextInput(
            attrs={
                "type": "tel",
                "class": "form-control",
                "autocomplete": "tel",
                "inputmode": "tel",
                "enterkeyhint": "next",
            }
        ),
    )
    mat_khau_ban_dau = forms.CharField(
        label=f"Mật khẩu ban đầu (tối thiểu {DO_DAI_MAT_KHAU_TOI_THIEU} ký tự)",
        min_length=DO_DAI_MAT_KHAU_TOI_THIEU,
        error_messages={
            "required": "Vui lòng nhập mật khẩu ban đầu.",
            "min_length": f"Mật khẩu phải có ít nhất {DO_DAI_MAT_KHAU_TOI_THIEU} ký tự.",
        },
        widget=forms.PasswordInput(attrs=_password_attrs("new-password", "done")),
    )


class ReaderUpdateForm(forms.Form):
    ho_ten = forms.CharField(
        label="Họ và tên",
        max_length=100,
        error_messages={"required": "Vui lòng nhập họ tên độc giả."},
        widget=forms.TextInput(
            attrs={"class": "form-control", "autocomplete": "name", "enterkeyhint": "next"}
        ),
    )
    loai_doc_gia = forms.ChoiceField(
        label="Loại độc giả",
        choices=LoaiDocGia.choices,
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    khoa_don_vi = forms.CharField(
        label="Khoa / Đơn vị",
        max_length=100,
        error_messages={"required": "Vui lòng nhập khoa hoặc đơn vị."},
        widget=forms.TextInput(attrs={"class": "form-control", "enterkeyhint": "next"}),
    )
    so_dien_thoai = forms.CharField(
        label="Số điện thoại (tùy chọn)",
        max_length=15,
        required=False,
        widget=forms.TextInput(
            attrs={
                "type": "tel",
                "class": "form-control",
                "autocomplete": "tel",
                "inputmode": "tel",
                "enterkeyhint": "done",
            }
        ),
    )


class LockReaderForm(forms.Form):
    ly_do_khoa = forms.CharField(
        label="Lý do khóa quyền mượn",
        max_length=255,
        error_messages={"required": "Vui lòng nhập lý do khóa quyền mượn."},
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "placeholder": "Ví dụ: Vi phạm nội quy hoặc chờ xác minh tại quầy",
                "enterkeyhint": "done",
            }
        ),
    )


class ResetPasswordForm(forms.Form):
    mat_khau_moi = forms.CharField(
        label=f"Mật khẩu mới (tối thiểu {DO_DAI_MAT_KHAU_TOI_THIEU} ký tự)",
        min_length=DO_DAI_MAT_KHAU_TOI_THIEU,
        error_messages={
            "required": "Vui lòng nhập mật khẩu mới.",
            "min_length": f"Mật khẩu phải có ít nhất {DO_DAI_MAT_KHAU_TOI_THIEU} ký tự.",
        },
        widget=forms.PasswordInput(attrs=_password_attrs("new-password", "done")),
    )


class StaffCreateForm(forms.Form):
    ten_dang_nhap = forms.CharField(
        label="Tên đăng nhập (Mã giảng viên / nhân viên)",
        max_length=30,
        error_messages={"required": "Vui lòng nhập tên đăng nhập nhân viên."},
        widget=forms.TextInput(attrs=_username_attrs("Ví dụ: GV001")),
    )
    ho_ten = forms.CharField(
        label="Họ và tên",
        max_length=100,
        error_messages={"required": "Vui lòng nhập họ tên nhân viên."},
        widget=forms.TextInput(
            attrs={"class": "form-control", "autocomplete": "name", "enterkeyhint": "next"}
        ),
    )
    vai_tro = forms.ChoiceField(
        label="Vai trò",
        choices=VaiTroNhanVien.choices,
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    so_dien_thoai = forms.CharField(
        label="Số điện thoại (tùy chọn)",
        max_length=15,
        required=False,
        widget=forms.TextInput(
            attrs={
                "type": "tel",
                "class": "form-control",
                "autocomplete": "tel",
                "inputmode": "tel",
                "enterkeyhint": "next",
            }
        ),
    )
    mat_khau_ban_dau = forms.CharField(
        label=f"Mật khẩu ban đầu (tối thiểu {DO_DAI_MAT_KHAU_TOI_THIEU} ký tự)",
        min_length=DO_DAI_MAT_KHAU_TOI_THIEU,
        error_messages={
            "required": "Vui lòng nhập mật khẩu ban đầu.",
            "min_length": f"Mật khẩu phải có ít nhất {DO_DAI_MAT_KHAU_TOI_THIEU} ký tự.",
        },
        widget=forms.PasswordInput(attrs=_password_attrs("new-password", "done")),
    )


class ChangeStaffRoleForm(forms.Form):
    vai_tro = forms.ChoiceField(
        label="Vai trò mới",
        choices=VaiTroNhanVien.choices,
        widget=forms.Select(attrs={"class": "form-select"}),
    )


def _code_attrs(placeholder: str) -> dict:
    return {
        "class": "form-control",
        "spellcheck": "false",
        "autocapitalize": "none",
        "autocorrect": "off",
        "enterkeyhint": "next",
        "placeholder": placeholder,
    }


class TitleUpdateForm(forms.Form):
    ten_tai_lieu = forms.CharField(
        label="Tên tài liệu",
        max_length=255,
        error_messages={"required": "Vui lòng nhập tên tài liệu."},
        widget=forms.TextInput(attrs={"class": "form-control", "enterkeyhint": "next"}),
    )
    tac_gia = forms.CharField(
        label="Tác giả",
        max_length=255,
        error_messages={"required": "Vui lòng nhập tên tác giả."},
        widget=forms.TextInput(attrs={"class": "form-control", "enterkeyhint": "next"}),
    )
    the_loai = forms.CharField(
        label="Thể loại",
        max_length=100,
        error_messages={"required": "Vui lòng nhập thể loại."},
        widget=forms.TextInput(attrs={"class": "form-control", "enterkeyhint": "next"}),
    )
    nha_xuat_ban = forms.CharField(
        label="Nhà xuất bản",
        max_length=150,
        error_messages={"required": "Vui lòng nhập nhà xuất bản."},
        widget=forms.TextInput(attrs={"class": "form-control", "enterkeyhint": "next"}),
    )
    nam_xuat_ban = forms.IntegerField(
        label="Năm xuất bản",
        min_value=1,
        error_messages={"required": "Vui lòng nhập năm xuất bản."},
        widget=forms.NumberInput(attrs={"class": "form-control", "enterkeyhint": "next"}),
    )
    gia_tai_lieu = forms.DecimalField(
        label="Giá tài liệu (đồng)",
        max_digits=12,
        decimal_places=0,
        min_value=0,
        error_messages={"required": "Vui lòng nhập giá tài liệu."},
        widget=forms.NumberInput(
            attrs={"class": "form-control", "step": "1", "enterkeyhint": "next"}
        ),
    )
    isbn = forms.CharField(
        label="Mã ISBN (tùy chọn)",
        max_length=20,
        required=False,
        widget=forms.TextInput(attrs=_code_attrs("Ví dụ: 978-604-0001")),
    )
    so_trang = forms.IntegerField(
        label="Số trang (tùy chọn)",
        required=False,
        min_value=1,
        widget=forms.NumberInput(attrs={"class": "form-control", "enterkeyhint": "next"}),
    )
    kich_thuoc = forms.CharField(
        label="Kích thước (tùy chọn)",
        max_length=30,
        required=False,
        widget=forms.TextInput(
            attrs={"class": "form-control", "placeholder": "Ví dụ: 16 x 24 cm"}
        ),
    )
    mo_ta = forms.CharField(
        label="Mô tả nội dung (tùy chọn)",
        required=False,
        widget=forms.Textarea(attrs={"class": "form-control", "rows": 3}),
    )


class TitleCreateForm(TitleUpdateForm):
    ma_dau_tai_lieu = forms.CharField(
        label="Mã đầu tài liệu",
        max_length=20,
        error_messages={"required": "Vui lòng nhập mã đầu tài liệu."},
        widget=forms.TextInput(attrs=_code_attrs("Ví dụ: DTL001")),
    )

    field_order = [
        "ma_dau_tai_lieu",
        "ten_tai_lieu",
        "tac_gia",
        "the_loai",
        "nha_xuat_ban",
        "nam_xuat_ban",
        "gia_tai_lieu",
        "isbn",
        "so_trang",
        "kich_thuoc",
        "mo_ta",
    ]


class CopyBatchCreateForm(forms.Form):
    ma_ban_sao_list = forms.CharField(
        label="Mã bản sao (nhập một mã hoặc nhiều mã, mỗi mã một dòng hoặc cách nhau bởi dấu phẩy)",
        error_messages={"required": "Vui lòng nhập ít nhất một mã bản sao."},
        widget=forms.Textarea(
            attrs={
                "class": "form-control",
                "rows": 3,
                "spellcheck": "false",
                "autocapitalize": "none",
                "autocorrect": "off",
                "placeholder": "BS001\nBS002",
            }
        ),
    )
    vi_tri_luu_tru = forms.CharField(
        label="Vị trí lưu trữ trên kệ",
        max_length=100,
        error_messages={"required": "Vui lòng nhập vị trí lưu trữ."},
        widget=forms.TextInput(
            attrs={"class": "form-control", "placeholder": "Ví dụ: Kệ A1 - Tầng 2"}
        ),
    )
    ngay_nhap = forms.DateField(
        label="Ngày nhập bản sao",
        initial=timezone.localdate,
        error_messages={"required": "Vui lòng chọn ngày nhập."},
        widget=forms.DateInput(attrs={"type": "date", "class": "form-control"}),
    )
    trang_thai = forms.ChoiceField(
        label="Trạng thái ban đầu",
        choices=[
            (TrangThaiBanSao.KHA_DUNG, TrangThaiBanSao.KHA_DUNG.label),
            (
                TrangThaiBanSao.CHI_DOC_TAI_THU_VIEN,
                TrangThaiBanSao.CHI_DOC_TAI_THU_VIEN.label,
            ),
        ],
        initial=TrangThaiBanSao.KHA_DUNG,
        widget=forms.RadioSelect(attrs={"class": "form-check-input"}),
    )
    ghi_chu = forms.CharField(
        label="Ghi chú tình trạng (tùy chọn)",
        required=False,
        widget=forms.Textarea(attrs={"class": "form-control", "rows": 2}),
    )


class CopyUpdateForm(forms.Form):
    vi_tri_luu_tru = forms.CharField(
        label="Vị trí lưu trữ trên kệ",
        max_length=100,
        error_messages={"required": "Vui lòng nhập vị trí lưu trữ."},
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )
    trang_thai = forms.ChoiceField(
        label="Trạng thái bản sao",
        required=False,
        choices=[
            (TrangThaiBanSao.KHA_DUNG, TrangThaiBanSao.KHA_DUNG.label),
            (TrangThaiBanSao.TAM_NGUNG, TrangThaiBanSao.TAM_NGUNG.label),
            (TrangThaiBanSao.THAT_LAC, TrangThaiBanSao.THAT_LAC.label),
            (
                TrangThaiBanSao.CHI_DOC_TAI_THU_VIEN,
                TrangThaiBanSao.CHI_DOC_TAI_THU_VIEN.label,
            ),
        ],
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    ghi_chu = forms.CharField(
        label="Ghi chú tình trạng (tùy chọn)",
        required=False,
        widget=forms.Textarea(attrs={"class": "form-control", "rows": 2}),
    )
    cap_nhat_luc = forms.CharField(widget=forms.HiddenInput())

    def __init__(self, *args, in_transaction: bool = False, **kwargs):
        super().__init__(*args, **kwargs)
        if in_transaction:
            self.fields["trang_thai"].disabled = True
            self.fields["trang_thai"].choices = [
                (TrangThaiBanSao.CHO_LAY, TrangThaiBanSao.CHO_LAY.label),
                (TrangThaiBanSao.DANG_MUON, TrangThaiBanSao.DANG_MUON.label),
            ]


class CopyRetireForm(forms.Form):
    ly_do_thu_hoi = forms.CharField(
        label="Lý do thu hồi bản sao",
        max_length=255,
        error_messages={"required": "Vui lòng nhập lý do thu hồi."},
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "placeholder": "Ví dụ: Hư hỏng nặng không thể sửa chữa / Thanh lý",
            }
        ),
    )
    cap_nhat_luc = forms.CharField(widget=forms.HiddenInput())


class ReturnBookForm(forms.Form):
    return_state = forms.ChoiceField(
        label="Tình trạng tài liệu khi trả",
        required=False,
        choices=[
            ("intact", "Tài liệu nguyên vẹn"),
            ("damaged", "Tài liệu bị hư hỏng / mất"),
        ],
        initial="intact",
        widget=forms.RadioSelect(attrs={"class": "form-check-input"}),
    )
    damage_type = forms.ChoiceField(
        label="Mức độ hư hỏng",
        required=False,
        choices=[
            (LoaiViPham.HU_HONG_NHE, "Hư hỏng nhẹ (trừ 1–10 điểm)"),
            (LoaiViPham.HU_HONG_TRUNG_BINH, "Hư hỏng trung bình (trừ 10–30 điểm)"),
            (
                LoaiViPham.MAT_HOAC_HU_HONG_NANG,
                "Mất hoặc hư hỏng không thể sử dụng (trừ 50 điểm + bồi thường)",
            ),
        ],
        widget=forms.RadioSelect(attrs={"class": "form-check-input"}),
    )
    damage_points = forms.IntegerField(
        label="Số điểm trừ",
        required=False,
        min_value=1,
        max_value=50,
        error_messages={
            "min_value": "Số điểm trừ tối thiểu là 1.",
            "max_value": "Số điểm trừ tối đa là 50 (Hư hỏng nhẹ 1–10, Trung bình 10–30).",
            "invalid": "Vui lòng nhập số nguyên hợp lệ.",
        },
        widget=forms.NumberInput(
            attrs={
                "class": "form-control",
                "inputmode": "numeric",
                "step": "1",
                "min": "1",
                "max": "10",
                "placeholder": "Nhập điểm trừ",
            }
        ),
    )
    damage_description = forms.CharField(
        label="Mô tả tình trạng / biên bản (tùy chọn)",
        required=False,
        widget=forms.Textarea(attrs={"class": "form-control", "rows": 2}),
    )
    needs_repair = forms.BooleanField(
        label="Cần sửa chữa",
        required=False,
        widget=forms.CheckboxInput(attrs={"class": "form-check-input"}),
    )
    compensation_method = forms.ChoiceField(
        label="Hình thức bồi thường",
        required=False,
        choices=[
            ("", "— Chọn hình thức bồi thường —"),
            (HinhThucBoiThuong.BANG_TIEN, "Bằng tiền (giá tài liệu + 20%)"),
            (HinhThucBoiThuong.BANG_TAI_LIEU, "Bằng tài liệu thay thế"),
        ],
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    paid_immediately = forms.BooleanField(
        label="Độc giả đã hoàn tất bồi thường ngay tại quầy",
        required=False,
        widget=forms.CheckboxInput(attrs={"class": "form-check-input"}),
    )

    def clean(self):
        cleaned = super().clean()
        raw_state = (cleaned.get("return_state") or "").strip()
        damage_type = (cleaned.get("damage_type") or "").strip()

        if raw_state == "intact" or (not raw_state and not damage_type):
            cleaned["damage_type"] = ""
            cleaned["damage_points"] = None
            cleaned["damage_description"] = ""
            cleaned["needs_repair"] = False
            cleaned["compensation_method"] = ""
            cleaned["paid_immediately"] = False
            self._errors.pop("damage_points", None)
            self._errors.pop("damage_type", None)
            self._errors.pop("compensation_method", None)
            return cleaned

        if damage_type not in (
            LoaiViPham.HU_HONG_NHE,
            LoaiViPham.HU_HONG_TRUNG_BINH,
            LoaiViPham.MAT_HOAC_HU_HONG_NANG,
        ):
            self.add_error("damage_type", "Vui lòng chọn mức độ hư hỏng.")
            return cleaned

        if damage_type == LoaiViPham.HU_HONG_NHE:
            cleaned["compensation_method"] = ""
            cleaned["paid_immediately"] = False
            if "damage_points" not in self.errors:
                pts = cleaned.get("damage_points")
                if pts is None or not (1 <= pts <= 10):
                    self.add_error(
                        "damage_points",
                        "Hư hỏng nhẹ chỉ được trừ từ 1 đến 10 điểm.",
                    )
        elif damage_type == LoaiViPham.HU_HONG_TRUNG_BINH:
            cleaned["compensation_method"] = ""
            cleaned["paid_immediately"] = False
            if "damage_points" not in self.errors:
                pts = cleaned.get("damage_points")
                if pts is None or not (10 <= pts <= 30):
                    self.add_error(
                        "damage_points",
                        "Hư hỏng trung bình chỉ được trừ từ 10 đến 30 điểm.",
                    )
        else:
            cleaned["damage_points"] = 50
            cleaned["needs_repair"] = False
            self._errors.pop("damage_points", None)
            comp = (cleaned.get("compensation_method") or "").strip()
            if comp not in (
                HinhThucBoiThuong.BANG_TIEN,
                HinhThucBoiThuong.BANG_TAI_LIEU,
            ):
                self.add_error(
                    "compensation_method",
                    "Vui lòng chọn hình thức bồi thường.",
                )

        return cleaned


class RenewalApproveForm(forms.Form):
    so_ngay_gia_han = forms.IntegerField(
        label="Số ngày gia hạn (1–15)",
        min_value=1,
        max_value=15,
        error_messages={"required": "Vui lòng nhập số ngày gia hạn (1–15)."},
        widget=forms.NumberInput(attrs={"class": "form-control", "value": "7"}),
    )
    ly_do_gia_han = forms.CharField(
        label="Lý do bất khả kháng và minh chứng",
        error_messages={"required": "Vui lòng nhập lý do và minh chứng."},
        widget=forms.Textarea(
            attrs={
                "class": "form-control",
                "rows": 2,
                "placeholder": "Ví dụ: Giấy nhập viện / xác nhận thực tập xa",
            }
        ),
    )


class RenewalRejectForm(forms.Form):
    ly_do_tu_choi = forms.CharField(
        label="Lý do từ chối gia hạn",
        error_messages={"required": "Vui lòng nhập lý do từ chối."},
        widget=forms.Textarea(
            attrs={
                "class": "form-control",
                "rows": 2,
                "placeholder": "Ví dụ: Không thuộc trường hợp bất khả kháng hoặc thiếu minh chứng",
            }
        ),
    )


class InventoryStartForm(forms.Form):
    loai_kiem_ke = forms.ChoiceField(
        label="Loại đợt kiểm kê",
        choices=LoaiKiemKe.choices,
        initial=LoaiKiemKe.DINH_KY,
        widget=forms.RadioSelect(attrs={"class": "form-check-input"}),
    )
    pham_vi = forms.CharField(
        label="Phạm vi kiểm kê (nhập 'Toàn bộ kho' hoặc tên khu vực kệ)",
        max_length=255,
        initial="Toàn bộ kho",
        error_messages={"required": "Vui lòng nhập phạm vi kiểm kê."},
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )


class InventoryScanForm(forms.Form):
    ma_ban_sao = forms.CharField(
        label="Mã bản sao (nhập hoặc quét)",
        max_length=20,
        error_messages={"required": "Vui lòng nhập mã bản sao."},
        widget=forms.TextInput(attrs=_code_attrs("Nhập hoặc quét mã bản sao...")),
    )
    sai_lech = forms.BooleanField(
        label="Sai lệch tình trạng vật lý so với hệ thống",
        required=False,
        widget=forms.CheckboxInput(attrs={"class": "form-check-input"}),
    )
    ghi_chu = forms.CharField(
        label="Ghi chú sai lệch (tùy chọn)",
        required=False,
        widget=forms.TextInput(
            attrs={"class": "form-control", "placeholder": "Ví dụ: Bong bìa, cần bảo trì"}
        ),
    )


