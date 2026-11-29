"""Lệnh quản trị khởi tạo tài khoản Quản trị viên đầu tiên (idempotent)."""
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from library.constants import LoaiTaiKhoan, TrangThaiTaiKhoan, VaiTroNhanVien
from library.models import NguoiDung, NhanVien


class Command(BaseCommand):
    help = "Tạo tài khoản Quản trị viên đầu tiên (mặc định admin / Admin@1234)."

    def add_arguments(self, parser):
        parser.add_argument("--username", default="admin")
        parser.add_argument("--password", default="Admin@1234")
        parser.add_argument("--name", default="Quản trị viên hệ thống")

    def handle(self, *args, **options):
        username = options["username"].strip()
        password = options["password"]
        full_name = options["name"].strip()

        existing = NguoiDung.objects.filter(
            loai_tai_khoan=LoaiTaiKhoan.NHAN_VIEN,
            ten_dang_nhap=username,
        ).first()
        if existing is not None:
            self.stdout.write(
                f"Tài khoản Quản trị viên '{username}' đã tồn tại (bỏ qua)."
            )
            return

        with transaction.atomic():
            user = NguoiDung(
                loai_tai_khoan=LoaiTaiKhoan.NHAN_VIEN,
                ten_dang_nhap=username,
                ho_ten=full_name,
                trang_thai_tai_khoan=TrangThaiTaiKhoan.DANG_HOAT_DONG,
            )
            user.set_password(password)
            user.save()

            NhanVien.objects.create(
                nguoi_dung=user,
                vai_tro=VaiTroNhanVien.QUAN_TRI_VIEN,
                ngay_gan_vai_tro=timezone.localdate(),
            )

        self.stdout.write(
            self.style.SUCCESS(f"Đã tạo tài khoản Quản trị viên '{username}'.")
        )
