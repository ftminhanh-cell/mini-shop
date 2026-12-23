"""Các chức năng mở rộng của Mini Shop (tách khỏi app.py để dễ bảo trì).

app.py gọi `features.setup(app, **helpers)` một lần khi khởi động.
"""
from . import account, admin_ext, coin_center, commerce, reviews, schema, seller_ext, social, util  # noqa: F401
from .ctx import configure, ctx  # noqa: F401


def setup(app, **helpers):
    configure(**helpers)
    for module in (account, commerce, coin_center, reviews, social, seller_ext, admin_ext):
        module.register(app)
