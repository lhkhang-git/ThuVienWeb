"""Định tuyến gốc của dự án."""
from django.urls import include, path

urlpatterns = [
    path("", include("library.urls")),
]
