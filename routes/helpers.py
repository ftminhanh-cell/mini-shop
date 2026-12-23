import os
import uuid
from functools import wraps
from flask import session, redirect, url_for, flash, request
from werkzeug.utils import secure_filename
from config import UPLOAD_FOLDER, ALLOWED_EXTENSIONS
from database import db


def format_vnd(value):
    try:
        val = int(round(float(value or 0)))
        return f"{val:,}".replace(",", ".") + "₫"
    except Exception:
        return "0₫"


def get_current_user():
    uid = session.get("user_id")
    if not uid:
        return None
    with db() as (conn, cur):
        cur.execute("SELECT * FROM users WHERE id = %s AND is_active = 1", (uid,))
        return cur.fetchone()


def get_user_shop(user_id):
    if not user_id:
        return None
    with db() as (conn, cur):
        cur.execute("SELECT * FROM shops WHERE owner_id = %s LIMIT 1", (user_id,))
        return cur.fetchone()


def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("user_id"):
            flash("Vui lòng đăng nhập để tiếp tục.", "warning")
            return redirect(url_for("auth.login", next=request.path))
        return fn(*args, **kwargs)
    return wrapper


def seller_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = get_current_user()
        if not user:
            flash("Vui lòng đăng nhập để truy cập Kênh Người Bán.", "warning")
            return redirect(url_for("auth.login", next=request.path))
        shop = get_user_shop(user["id"])
        if not shop:
            flash("Bạn chưa đăng ký gian hàng. Hãy mở gian hàng ngay!", "info")
            return redirect(url_for("seller.open_shop"))
        if shop["status"] == "pending":
            flash("Gian hàng của bạn đang chờ duyệt.", "warning")
            return redirect(url_for("main.index"))
        if shop["status"] == "suspended":
            flash("Gian hàng của bạn hiện đang tạm khóa.", "danger")
            return redirect(url_for("main.index"))
        return fn(*args, **kwargs)
    return wrapper


def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = get_current_user()
        if not user or user["role"] != "admin":
            flash("Bạn không có quyền truy cập khu vực Quản trị Sàn.", "danger")
            return redirect(url_for("main.index"))
        return fn(*args, **kwargs)
    return wrapper


def create_notification(cur, user_id, title, content, link="/"):
    cur.execute(
        "INSERT INTO notifications (user_id, title, content, link) VALUES (%s, %s, %s, %s)",
        (user_id, title[:160], content[:255], link[:200]),
    )


def calc_shipping_fee(shop_city, dest_city):
    if not shop_city or not dest_city:
        return 25000
    return 15000 if shop_city.strip().lower() == dest_city.strip().lower() else 30000


def calc_voucher_discount(voucher, subtotal, shipping_fee=0):
    if not voucher or not voucher.get("is_active"):
        return 0
    if subtotal < int(voucher.get("min_order_value", 0)):
        return 0
    dtype = voucher["discount_type"]
    val = int(voucher["discount_value"])
    max_d = int(voucher.get("max_discount") or 0)

    if dtype == "fixed":
        return min(val, subtotal)
    elif dtype == "percent":
        disc = int(subtotal * val / 100)
        if max_d > 0:
            disc = min(disc, max_d)
        return min(disc, subtotal)
    elif dtype == "freeship":
        cap = max_d if max_d > 0 else val
        return min(val, cap, shipping_fee)
    return 0


def save_uploaded_image(file_storage):
    if not file_storage or not file_storage.filename:
        return ""
    filename = secure_filename(file_storage.filename)
    if "." not in filename:
        return ""
    ext = filename.rsplit(".", 1)[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        return ""
    os.makedirs(UPLOAD_FOLDER, exist_ok=True)
    new_name = f"{uuid.uuid4().hex[:12]}.{ext}"
    file_storage.save(os.path.join(UPLOAD_FOLDER, new_name))
    return f"/static/uploads/{new_name}"
