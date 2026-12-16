"""Chạy API khi SQL Server của Q1 hỏng, bằng bản khôi phục của Q1 đặt trên máy TD.

Chỉ đổi cấu hình trong tiến trình này: không sửa .env, không ghi mật khẩu ra đĩa.
Các bước đầy đủ và giới hạn: docs/Du-Phong-Q1.md.
"""
import json
import os
import socket
import sys
from pathlib import Path

from dotenv import dotenv_values

API_DIR = Path(__file__).resolve().parent
STANDBY_DB = "QLTTNN_Q1_DUPHONG"


def standby_environment(env: dict) -> dict:
    """Trả các biến ghi đè: Q1 trỏ sang CSDL dự phòng cùng máy chủ với TD."""
    sites = json.loads(env["SITE_DATABASES_JSON"])
    return {
        "SITE_DATABASES_JSON": json.dumps({**sites, "Q1": {**sites["TD"], "name": STANDBY_DB}}),
        # Linked Server nằm trên máy Q1 đã hỏng.
        "TRANSFER_2PC_LINKED_SERVERS_JSON": "{}",
        "TRANSFER_2PC_PULL_LINKED_SERVERS_JSON": "{}",
        # Bản dự phòng không phải Publisher: từ chối ghi môn học để các bản sao không lệch.
        "MONHOC_PUBLISHER_SITE_CODE": "KHONG",
    }


def sql_port_open(config: dict) -> bool:
    host = str(config["host"]).split("\\")[0].split(",")[0]
    host = "127.0.0.1" if host in {".", "(local)"} else host
    try:
        with socket.create_connection((host, int(config.get("port", 1433))), timeout=2):
            return True
    except OSError:
        return False


def main(argv: list[str]) -> None:
    env = {**dotenv_values(API_DIR / ".env"), **os.environ}
    if sql_port_open(json.loads(env["SITE_DATABASES_JSON"])["Q1"]) and "--bo-qua-kiem-tra" not in argv:
        raise SystemExit(
            "SQL Server Q1 vẫn đang chạy. Chạy bản dự phòng lúc này sẽ làm dữ liệu hai bên lệch nhau; "
            "hãy dùng run-local.ps1."
        )
    os.environ.update(standby_environment(env))
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    os.chdir(API_DIR)

    from django.core.management import execute_from_command_line

    print("CHẾ ĐỘ DỰ PHÒNG: Q1 đọc/ghi vào bản sao lưu trên máy TD. Dữ liệu ghi ở đây không tự quay về Q1.")
    execute_from_command_line(["manage.py", "runserver", "127.0.0.1:8001", "--noreload"])


if __name__ == "__main__":
    main(sys.argv[1:])
