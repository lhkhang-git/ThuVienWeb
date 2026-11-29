"""Cấu hình ứng dụng library và thiết lập SQLite PRAGMA khi khởi tạo kết nối."""
from django.apps import AppConfig
from django.db.backends.signals import connection_created


def _configure_sqlite_pragmas(sender, connection, **kwargs):
    if connection.vendor == "sqlite":
        with connection.cursor() as cursor:
            cursor.execute("PRAGMA foreign_keys = ON;")
            cursor.execute("PRAGMA journal_mode = WAL;")
            cursor.execute("PRAGMA busy_timeout = 5000;")


class LibraryConfig(AppConfig):
    default_auto_field = "django.db.models.AutoField"
    name = "library"
    verbose_name = "Quản lý thư viện"

    def ready(self):
        connection_created.connect(
            _configure_sqlite_pragmas,
            dispatch_uid="library_configure_sqlite_pragmas",
        )
