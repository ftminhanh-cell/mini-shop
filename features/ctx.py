"""Ngữ cảnh dùng chung: app.py gán các helper (db, decorator...) vào đây lúc khởi động.

Các module trong package `features` không import app.py (tránh vòng lặp import);
chúng đọc helper qua `ctx.<tên>` tại thời điểm gọi hàm.
"""


class _Ctx:
    pass


ctx = _Ctx()


def configure(**kwargs):
    for key, value in kwargs.items():
        setattr(ctx, key, value)
