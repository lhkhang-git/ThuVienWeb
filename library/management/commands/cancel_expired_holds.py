"""Lệnh quản trị hủy các yêu cầu đặt giữ đã quá 24 giờ liên tục (UC-08 E2 / RB-05)."""
from django.core.management.base import BaseCommand

from library.services.scheduler import cancel_expired_holds


class Command(BaseCommand):
    help = "Hủy các yêu cầu đặt giữ Chờ lấy đã quá 24 giờ và đưa bản sao về Khả dụng."

    def handle(self, *args, **options):
        count = cancel_expired_holds()
        self.stdout.write(
            self.style.SUCCESS(f"Đã hủy {count} yêu cầu đặt giữ quá 24 giờ.")
        )
