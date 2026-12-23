from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from werkzeug.security import generate_password_hash, check_password_hash
from database import db
from features.util import PASSWORD_RULE, password_error
from routes.helpers import login_required

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        next_url = request.form.get("next") or request.args.get("next") or url_for("main.index")

        with db() as (conn, cur):
            cur.execute("SELECT * FROM users WHERE email = %s", (email,))
            user = cur.fetchone()

        if not user or not check_password_hash(user["password_hash"], password):
            flash("Email hoặc mật khẩu chưa chính xác.", "danger")
            return render_template("login.html", email=email)

        if not user["is_active"]:
            flash("Tài khoản của bạn đã bị khóa.", "danger")
            return render_template("login.html", email=email)

        session["user_id"] = user["id"]
        flash(f"Xin chào {user['full_name']}! Chào mừng quay lại Mini Shop.", "success")
        return redirect(next_url)

    return render_template("login.html")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = request.form.get("phone", "").strip()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")

        if not full_name or not email or password_error(password):
            flash(f"Vui lòng nhập đầy đủ thông tin. {PASSWORD_RULE}", "warning")
            return render_template("register.html", full_name=full_name, email=email, phone=phone)

        if password != confirm:
            flash("Mật khẩu xác nhận không khớp.", "danger")
            return render_template("register.html", full_name=full_name, email=email, phone=phone)

        with db() as (conn, cur):
            cur.execute("SELECT id FROM users WHERE email = %s", (email,))
            if cur.fetchone():
                flash("Email này đã được đăng ký tài khoản.", "danger")
                return render_template("register.html", full_name=full_name, email=email, phone=phone)

            pw_hash = generate_password_hash(password)
            cur.execute(
                "INSERT INTO users (full_name, email, phone, password_hash, role) VALUES (%s, %s, %s, %s, 'buyer')",
                (full_name, email, phone, pw_hash),
            )
            new_uid = cur.lastrowid
            cur.execute(
                "INSERT INTO user_vouchers (user_id, voucher_id) SELECT %s, id FROM vouchers WHERE shop_id IS NULL AND is_active = 1 LIMIT 2",
                (new_uid,),
            )

        session["user_id"] = new_uid
        flash("Đăng ký tài khoản thành công! Bạn đã được tặng sẵn Voucher chào mừng.", "success")
        return redirect(url_for("main.index"))

    return render_template("register.html")


@auth_bp.route("/logout")
def logout():
    session.clear()
    flash("Bạn đã đăng xuất khỏi hệ thống.", "info")
    return redirect(url_for("main.index"))


@auth_bp.route("/account", methods=["GET", "POST"])
@login_required
def profile():
    uid = session["user_id"]
    with db() as (conn, cur):
        if request.method == "POST":
            action = request.form.get("action")
            if action == "update_info":
                full_name = request.form.get("full_name", "").strip()
                phone = request.form.get("phone", "").strip()
                if full_name:
                    cur.execute("UPDATE users SET full_name = %s, phone = %s WHERE id = %s", (full_name, phone, uid))
                    flash("Đã cập nhật thông tin tài khoản.", "success")

            elif action == "add_address":
                rec = request.form.get("recipient_name", "").strip()
                ph = request.form.get("phone", "").strip()
                city = request.form.get("city", "").strip()
                district = request.form.get("district", "").strip()
                ward = request.form.get("ward", "").strip()
                street = request.form.get("street_address", "").strip()
                is_def = 1 if request.form.get("is_default") == "1" else 0
                if rec and ph and city and street:
                    if is_def:
                        cur.execute("UPDATE user_addresses SET is_default = 0 WHERE user_id = %s", (uid,))
                    cur.execute(
                        """INSERT INTO user_addresses (user_id, recipient_name, phone, city, district, ward, street_address, is_default)
                           VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
                        (uid, rec, ph, city, district, ward, street, is_def),
                    )
                    flash("Đã thêm địa chỉ nhận hàng mới.", "success")

            elif action == "set_default_address":
                addr_id = int(request.form.get("address_id", 0))
                cur.execute("UPDATE user_addresses SET is_default = 0 WHERE user_id = %s", (uid,))
                cur.execute("UPDATE user_addresses SET is_default = 1 WHERE id = %s AND user_id = %s", (addr_id, uid))
                flash("Đã đặt địa chỉ mặc định.", "success")

            elif action == "delete_address":
                addr_id = int(request.form.get("address_id", 0))
                cur.execute("DELETE FROM user_addresses WHERE id = %s AND user_id = %s", (addr_id, uid))
                flash("Đã xóa địa chỉ nhận hàng.", "info")

            return redirect(url_for("auth.profile"))

        cur.execute("SELECT * FROM users WHERE id = %s", (uid,))
        user = cur.fetchone()

        cur.execute("SELECT * FROM user_addresses WHERE user_id = %s ORDER BY is_default DESC, id DESC", (uid,))
        addresses = cur.fetchall()

        cur.execute(
            """SELECT uv.*, v.code, v.title, v.discount_type, v.discount_value, v.max_discount,
                      v.min_order_value, v.valid_until, s.name AS shop_name
               FROM user_vouchers uv
               JOIN vouchers v ON uv.voucher_id = v.id
               LEFT JOIN shops s ON v.shop_id = s.id
               WHERE uv.user_id = %s
               ORDER BY uv.is_used ASC, v.valid_until ASC""",
            (uid,),
        )
        my_vouchers = cur.fetchall()

        cur.execute("SELECT * FROM notifications WHERE user_id = %s ORDER BY created_at DESC LIMIT 20", (uid,))
        notifications = cur.fetchall()
        cur.execute("UPDATE notifications SET is_read = 1 WHERE user_id = %s", (uid,))

    return render_template(
        "profile.html",
        user=user,
        addresses=addresses,
        my_vouchers=my_vouchers,
        notifications=notifications,
    )
