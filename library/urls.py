"""Định tuyến URL Giai đoạn 1 & 2 (UC-01..UC-06, UC-14..UC-21, UC-23, UC-24)."""
from django.urls import path

from library.views import (
    auth_views,
    catalog_views,
    circulation_views,
    inventory_report_views,
    reader_mgmt_views,
    staff_mgmt_views,
)

urlpatterns = [
    path("", auth_views.home_redirect, name="home"),
    path("login/", auth_views.reader_login_view, name="reader_login"),
    path("staff/login/", auth_views.staff_login_view, name="staff_login"),
    path("logout/", auth_views.logout_view, name="logout"),
    path("doi-mat-khau/", auth_views.change_password_view, name="change_password"),
    path("tong-quan/", auth_views.dashboard_view, name="dashboard"),
    # UC-01, UC-05: Quản lý độc giả (Thủ thư, Quản trị viên)
    path("doc-gia/", reader_mgmt_views.reader_list_view, name="reader_list"),
    path("doc-gia/them/", reader_mgmt_views.reader_create_view, name="reader_create"),
    path(
        "doc-gia/<int:pk>/",
        reader_mgmt_views.reader_detail_view,
        name="reader_detail",
    ),
    path(
        "doc-gia/<int:pk>/sua/",
        reader_mgmt_views.reader_update_view,
        name="reader_update",
    ),
    path(
        "doc-gia/<int:pk>/khoa/",
        reader_mgmt_views.reader_lock_view,
        name="reader_lock",
    ),
    path(
        "doc-gia/<int:pk>/mo-khoa/",
        reader_mgmt_views.reader_unlock_view,
        name="reader_unlock",
    ),
    path(
        "doc-gia/<int:pk>/cap-lai-mat-khau/",
        reader_mgmt_views.reader_reset_password_view,
        name="reader_reset_password",
    ),
    # UC-06: Tìm kiếm và tra cứu sách (Độc giả, Thủ thư, Quản trị viên)
    path("tra-cuu/", catalog_views.catalog_search_view, name="catalog_search"),
    path(
        "tra-cuu/<str:pk>/",
        catalog_views.catalog_detail_view,
        name="catalog_detail",
    ),
    # UC-14..UC-17: Quản lý đầu tài liệu (Quản lý thư viện, Quản trị viên)
    path("tai-lieu/", catalog_views.title_list_view, name="title_list"),
    path("tai-lieu/them/", catalog_views.title_create_view, name="title_create"),
    path("tai-lieu/<str:pk>/", catalog_views.title_detail_view, name="title_detail"),
    path("tai-lieu/<str:pk>/sua/", catalog_views.title_update_view, name="title_update"),
    path(
        "tai-lieu/<str:pk>/ngung-luu-hanh/",
        catalog_views.title_discontinue_view,
        name="title_discontinue",
    ),
    path(
        "tai-lieu/<str:pk>/them-ban-sao/",
        catalog_views.copy_create_view,
        name="copy_create",
    ),
    # UC-18..UC-21: Quản lý bản sao tài liệu (Quản lý thư viện, Quản trị viên)
    path("ban-sao/", catalog_views.copy_list_view, name="copy_list"),
    path("ban-sao/<str:pk>/sua/", catalog_views.copy_update_view, name="copy_update"),
    path(
        "ban-sao/<str:pk>/thu-hoi/",
        catalog_views.copy_retire_view,
        name="copy_retire",
    ),
    # UC-07, UC-12, UC-13: Cổng Độc giả (Đặt giữ, thông báo, lịch sử mượn - trả)
    path(
        "dat-muon/<str:pk>/",
        circulation_views.place_hold_view,
        name="place_hold",
    ),
    path("dat-giu-cua-toi/", circulation_views.my_holds_view, name="my_holds"),
    path(
        "dat-giu-cua-toi/<int:pk>/huy/",
        circulation_views.cancel_hold_view,
        name="cancel_hold",
    ),
    path(
        "dang-ky-thong-bao/<str:pk>/",
        circulation_views.subscribe_availability_view,
        name="subscribe_availability",
    ),
    path(
        "dang-ky-thong-bao/<int:pk>/huy/",
        circulation_views.cancel_subscription_view,
        name="cancel_subscription",
    ),
    path(
        "thong-bao-cua-toi/",
        circulation_views.my_notifications_view,
        name="my_notifications",
    ),
    path(
        "thong-bao-cua-toi/<int:pk>/da-doc/",
        circulation_views.mark_notification_read_view,
        name="mark_notification_read",
    ),
    path(
        "lich-su-muon/",
        circulation_views.my_loan_history_view,
        name="my_loan_history",
    ),
    path(
        "lich-su-muon/<int:pk>/",
        circulation_views.my_loan_detail_view,
        name="my_loan_detail",
    ),
    # UC-08..UC-11: Nghiệp vụ quầy (Thủ thư, Quản trị viên)
    path(
        "luu-thong/giao-sach/",
        circulation_views.issue_lookup_view,
        name="issue_lookup",
    ),
    path(
        "luu-thong/giao-sach/<int:reader_pk>/",
        circulation_views.issue_confirm_view,
        name="issue_confirm",
    ),
    path(
        "luu-thong/giao-sach/bao-mat-tren-ke/<int:hold_pk>/",
        circulation_views.issue_cancel_missing_view,
        name="issue_cancel_missing",
    ),
    path(
        "luu-thong/tra-sach/",
        circulation_views.return_lookup_view,
        name="return_lookup",
    ),
    path(
        "luu-thong/tra-sach/<int:pk>/",
        circulation_views.return_process_view,
        name="return_process",
    ),
    path(
        "luu-thong/boi-thuong/",
        circulation_views.compensation_list_view,
        name="compensation_list",
    ),
    path(
        "luu-thong/boi-thuong/<int:pk>/hoan-tat/",
        circulation_views.compensation_complete_view,
        name="compensation_complete",
    ),
    path(
        "luu-thong/gia-han/",
        circulation_views.renewal_lookup_view,
        name="renewal_lookup",
    ),
    path(
        "luu-thong/gia-han/<int:pk>/duyet/",
        circulation_views.renewal_approve_view,
        name="renewal_approve",
    ),
    path(
        "luu-thong/gia-han/<int:pk>/tu-choi/",
        circulation_views.renewal_reject_view,
        name="renewal_reject",
    ),
    # UC-22, UC-25: Kiểm kê & Báo cáo (Quản lý thư viện, Quản trị viên)
    path(
        "kiem-ke/",
        inventory_report_views.inventory_list_view,
        name="inventory_list",
    ),
    path(
        "kiem-ke/bat-dau/",
        inventory_report_views.inventory_start_view,
        name="inventory_start",
    ),
    path(
        "kiem-ke/<int:pk>/",
        inventory_report_views.inventory_session_view,
        name="inventory_session",
    ),
    path(
        "kiem-ke/<int:pk>/quet/",
        inventory_report_views.inventory_scan_view,
        name="inventory_scan",
    ),
    path(
        "kiem-ke/<int:pk>/xac-nhan/",
        inventory_report_views.inventory_confirm_view,
        name="inventory_confirm",
    ),
    path(
        "kiem-ke/<int:pk>/huy/",
        inventory_report_views.inventory_cancel_view,
        name="inventory_cancel",
    ),
    path(
        "bao-cao/",
        inventory_report_views.report_view,
        name="reports",
    ),
    # UC-23, UC-24: Quản lý nhân viên & phân quyền (Quản trị viên)
    path("nhan-vien/", staff_mgmt_views.staff_list_view, name="staff_list"),
    path(
        "nhan-vien/them/",
        staff_mgmt_views.staff_create_view,
        name="staff_create",
    ),
    path(
        "nhan-vien/phan-quyen/",
        staff_mgmt_views.role_matrix_view,
        name="role_matrix",
    ),
    path(
        "nhan-vien/<int:pk>/",
        staff_mgmt_views.staff_detail_view,
        name="staff_detail",
    ),
    path(
        "nhan-vien/<int:pk>/doi-vai-tro/",
        staff_mgmt_views.staff_change_role_view,
        name="staff_change_role",
    ),
    path(
        "nhan-vien/<int:pk>/vo-hieu-hoa/",
        staff_mgmt_views.staff_deactivate_view,
        name="staff_deactivate",
    ),
    path(
        "nhan-vien/<int:pk>/cap-lai-mat-khau/",
        staff_mgmt_views.staff_reset_password_view,
        name="staff_reset_password",
    ),
]
