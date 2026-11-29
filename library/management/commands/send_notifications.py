"""Lệnh quản trị tự động gửi thông báo nhắc hạn trả và quá hạn (UC-26)."""
from django.core.management.base import BaseCommand

from library.services.scheduler import send_due_and_overdue_notifications


class Command(BaseCommand):
    help = "Quét giao dịch Đang mượn để tạo thông báo nhắc hạn trả và thông báo quá hạn."

    def handle(self, *args, **options):
        res = send_due_and_overdue_notifications()
        total = res["nhac_han"] + res["qua_han"]
        if total == 0:
            self.stdout.write(
                f"Không có thông báo mới (bỏ qua trùng: {res['bo_qua_trung']}, ngừng hoạt động: {res['bo_qua_ngung']})."
            )
            return
        self.stdout.write(
            self.style.SUCCESS(
                f"Đã tạo {res['nhac_han']} thông báo nhắc hạn và {res['qua_han']} thông báo quá hạn "
                f"(bỏ qua trùng: {res['bo_qua_trung']}, lỗi: {res['loi']})."
            )
        )
