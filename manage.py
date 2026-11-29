#!/usr/bin/env python
"""Điểm vào dòng lệnh quản trị của hệ thống quản lý thư viện."""
import os
import sys


def main():
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    from django.core.management import execute_from_command_line

    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
