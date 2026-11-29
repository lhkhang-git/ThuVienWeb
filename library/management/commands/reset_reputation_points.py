"""Lệnh quản trị đặt lại điểm uy tín về 100 sau mỗi 3 tháng lịch (UC-27 / RB-11)."""
from django.core.management.base import BaseCommand

from library.services.scheduler import reset_reputation_points


class Command(BaseCommand):
    help = "Đặt lại điểm uy tín về 100 cho độc giả đủ 3 tháng lịch kể từ lần đặt lại gần nhất."

    def handle(self, *args, **options):
        logs = reset_reputation_points()
        if not logs:
            self.stdout.write("Không có độc giả nào đến mốc đặt lại điểm.")
            return
        for entry in logs:
            if "loi" in entry:
                self.stderr.write(f"Lỗi {entry['ma_so_sv_gv']}: {entry['loi']}")
            else:
                self.stdout.write(
                    f"Đặt lại {entry['ma_so_sv_gv']}: {entry['diem_cu']} -> {entry['diem_moi']} "
                    f"(trạng thái giữ nguyên: {entry['trang_thai_tai_khoan']})"
                )
        self.stdout.write(self.style.SUCCESS(f"Hoàn tất đặt lại điểm cho {len(logs)} độc giả."))
