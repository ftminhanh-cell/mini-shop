"""Tài khoản: quên mật khẩu, xác minh email/số điện thoại (OTP), sổ địa chỉ."""
import os
import re
import secrets
from datetime import datetime, timedelta

from flask import flash, redirect, render_template, request, session, url_for
from werkzeug.security import generate_password_hash

from . import util
from .ctx import ctx

PHONE_RE = re.compile(r"^0\d{9}$")
MAX_ADDRESSES = 10


def _base_url():
    return os.getenv("APP_BASE_URL", "").rstrip("/") or request.host_url.rstrip("/")


def issue_token(cur, user_id, purpose, minutes, meta=None, raw=None):
    """Tạo token dùng một lần (chỉ lưu hash). Token cũ cùng mục đích bị vô hiệu."""
    raw = raw or util.new_token()
    cur.execute("UPDATE auth_tokens SET used_at=NOW() WHERE user_id=%s AND purpose=%s AND used_at IS NULL",
                (user_id, purpose))
    cur.execute("""INSERT INTO auth_tokens (user_id, purpose, token_hash, meta, expires_at)
                   VALUES (%s,%s,%s,%s,%s)""",
                (user_id, purpose, util.hash_token(raw), meta, datetime.now() + timedelta(minutes=minutes)))
    return raw


def find_token(cur, raw, purpose, user_id=None):
    sql = """SELECT * FROM auth_tokens WHERE token_hash=%s AND purpose=%s
             AND used_at IS NULL AND expires_at>NOW()"""
    params = [util.hash_token(raw), purpose]
    if user_id is not None:
        sql += " AND user_id=%s"
        params.append(user_id)
    cur.execute(sql, params)
    return cur.fetchone()


def user_verification(cur, user_id):
    cur.execute("""SELECT email, phone, email_verified_email, phone_verified_phone, coin_balance
                   FROM users WHERE user_id=%s""", (user_id,))
    u = cur.fetchone() or {}
    return {
        "email": u.get("email"), "phone": u.get("phone"),
        "email_verified": bool(u.get("email") and u.get("email") == u.get("email_verified_email")),
        "phone_verified": bool(u.get("phone") and u.get("phone") == u.get("phone_verified_phone")),
        "coins": u.get("coin_balance") or 0,
    }


def send_verification_email(user_id):
    """Tạo token xác minh và gửi email. Trả về (đã_gửi, link)."""
    with ctx.db() as (conn, cur):
        cur.execute("SELECT email, full_name FROM users WHERE user_id=%s", (user_id,))
        u = cur.fetchone()
        if not u:
            return False, None
        raw = issue_token(cur, user_id, "verify_email", 60 * 24, meta=u["email"])
    link = _base_url() + url_for("verify_email", token=raw)
    sent = util.send_mail(u["email"], "Xác minh email Mini Shop",
                          f"Xin chào {u['full_name']},\n\nBấm vào liên kết sau để xác minh email (hiệu lực 24 giờ):\n{link}\n")
    return sent, link


def on_registered(user_id):
    """Gọi sau khi đăng ký thành công; không làm hỏng luồng đăng ký nếu gửi mail lỗi."""
    try:
        send_verification_email(user_id)
    except Exception as exc:  # noqa: BLE001
        print(f"[verify] không gửi được email xác minh: {exc}")


def register(app):
    # ------------------------------------------------------------------ quên / đặt lại mật khẩu
    @app.route("/forgot", methods=["GET", "POST"])
    def forgot_password():
        dev_link = None
        if request.method == "POST":
            ident = request.form.get("identifier", "").strip()[:150]
            ip = request.remote_addr or "?"
            if (util.rate_limited(("forgot-ip", ip), 5, 600)
                    or util.rate_limited(("forgot-id", ident.lower()), 3, 900)):
                flash("Bạn thao tác quá nhanh. Vui lòng thử lại sau ít phút.", "warning")
                return render_template("forgot.html", dev_link=None)
            link = email = None
            if ident:
                with ctx.db() as (conn, cur):
                    cur.execute("SELECT user_id, email, status FROM users WHERE username=%s OR email=%s LIMIT 1",
                                (ident, ident))
                    u = cur.fetchone()
                    if u and u["status"] == "Hoat dong":
                        raw = issue_token(cur, u["user_id"], "reset", 30)
                        link = _base_url() + url_for("reset_password", token=raw)
                        email = u["email"]
            if link:
                sent = util.send_mail(email, "Đặt lại mật khẩu Mini Shop",
                                      f"Bạn (hoặc ai đó) vừa yêu cầu đặt lại mật khẩu.\n"
                                      f"Liên kết có hiệu lực 30 phút:\n{link}\n\nNếu không phải bạn, hãy bỏ qua email này.")
                if not sent and util.dev_mode():
                    dev_link = link
            flash("Nếu tài khoản tồn tại, hướng dẫn đặt lại mật khẩu đã được gửi tới email đã đăng ký.", "info")
        return render_template("forgot.html", dev_link=dev_link)

    @app.route("/reset/<token>", methods=["GET", "POST"])
    def reset_password(token):
        with ctx.db() as (conn, cur):
            row = find_token(cur, token, "reset")
            if not row:
                flash("Liên kết không hợp lệ hoặc đã hết hạn. Vui lòng yêu cầu lại.", "warning")
                return redirect(url_for("forgot_password"))
            if request.method == "POST":
                pw = request.form.get("password", "")
                pw2 = request.form.get("password2", "")
                if util.password_error(pw):
                    flash(util.PASSWORD_RULE, "danger")
                elif pw != pw2:
                    flash("Hai mật khẩu không khớp.", "danger")
                else:
                    cur.execute("UPDATE users SET pass_hash=%s WHERE user_id=%s",
                                (generate_password_hash(pw), row["user_id"]))
                    cur.execute("UPDATE auth_tokens SET used_at=NOW() WHERE user_id=%s AND purpose='reset'",
                                (row["user_id"],))
                    ctx.notify_user(cur, row["user_id"], "Mật khẩu đã được thay đổi",
                                    "Mật khẩu tài khoản của bạn vừa được đặt lại. Nếu không phải bạn, hãy liên hệ hỗ trợ.")
                    flash("Đặt lại mật khẩu thành công. Hãy đăng nhập bằng mật khẩu mới.", "success")
                    return redirect(url_for("login"))
        return render_template("reset.html", token=token)

    # ------------------------------------------------------------------ xác minh email
    @app.route("/verify/email/send", methods=["POST"])
    @ctx.customer_required
    def verify_email_send():
        uid = session["user"]["id"]
        if util.rate_limited(("verify-mail", uid), 3, 3600):
            flash("Bạn đã yêu cầu gửi lại quá nhiều lần. Vui lòng thử lại sau.", "warning")
        else:
            sent, link = send_verification_email(uid)
            if sent:
                flash("Đã gửi email xác minh. Vui lòng kiểm tra hộp thư (kể cả mục spam).", "success")
            elif util.dev_mode():
                flash(f"Chưa cấu hình SMTP (chế độ phát triển). Liên kết xác minh: {link}", "info")
            else:
                flash("Hệ thống chưa gửi được email. Vui lòng thử lại sau.", "warning")
        return redirect(request.referrer or url_for("profile"))

    @app.route("/verify/email/<token>")
    def verify_email(token):
        with ctx.db() as (conn, cur):
            row = find_token(cur, token, "verify_email")
            if not row:
                flash("Liên kết xác minh không hợp lệ hoặc đã hết hạn.", "warning")
                return redirect(url_for("index"))
            cur.execute("SELECT email FROM users WHERE user_id=%s", (row["user_id"],))
            u = cur.fetchone()
            if not u or u["email"] != row["meta"]:
                flash("Email đã thay đổi kể từ khi gửi liên kết. Vui lòng yêu cầu gửi lại.", "warning")
                return redirect(url_for("index"))
            cur.execute("UPDATE users SET email_verified_email=email WHERE user_id=%s", (row["user_id"],))
            cur.execute("UPDATE auth_tokens SET used_at=NOW() WHERE token_id=%s", (row["token_id"],))
        flash("Xác minh email thành công!", "success")
        return redirect(url_for("profile") if session.get("user") else url_for("login"))

    # ------------------------------------------------------------------ xác minh số điện thoại (OTP)
    @app.route("/verify/phone", methods=["GET", "POST"])
    @ctx.customer_required
    def verify_phone():
        uid = session["user"]["id"]
        dev_code = None
        with ctx.db() as (conn, cur):
            info = user_verification(cur, uid)
            if request.method == "POST":
                action = request.form.get("action")
                provider = os.getenv("SMS_PROVIDER", "esms").strip().lower()
                if info["phone_verified"]:
                    flash("Số điện thoại đã được xác minh.", "info")
                elif not info["phone"] or not PHONE_RE.match(info["phone"]):
                    flash("Hãy cập nhật số điện thoại hợp lệ trong hồ sơ trước.", "warning")
                elif action == "send":
                    if util.rate_limited(("otp-send", uid), 3, 600):
                        flash("Bạn đã yêu cầu mã quá nhiều lần. Vui lòng đợi vài phút.", "warning")
                    elif provider == "esms":
                        # eSMS tự sinh OTP; website chỉ lưu dấu yêu cầu đã gửi, không lưu mã rõ.
                        sent, detail = util.esms_send_otp(info["phone"])
                        if sent:
                            issue_token(cur, uid, "phone_otp_esms", 5, meta=info["phone"],
                                        raw=f"esms:{uid}:{secrets.token_urlsafe(24)}")
                            flash("Đã gửi mã OTP tới số điện thoại. Mã có hiệu lực 5 phút.", "success")
                        else:
                            flash("Không gửi được OTP qua eSMS. Kiểm tra cấu hình/API: " + detail, "danger")
                    elif provider == "webhook":
                        code = f"{secrets.randbelow(10 ** 6):06d}"
                        issue_token(cur, uid, "phone_otp", 5, meta=info["phone"], raw=f"otp:{uid}:{code}")
                        webhook_url = os.getenv("SMS_WEBHOOK_URL", "").strip()
                        sent = util.send_sms(info["phone"], f"Ma xac minh Mini Shop cua ban la {code}. Hieu luc 5 phut.")
                        if sent:
                            flash("Đã gửi mã xác minh tới số điện thoại của bạn.", "success")
                        else:
                            message = ("Chưa cấu hình SMS_WEBHOOK_URL trong file .env."
                                       if not webhook_url else
                                       "Gateway SMS không gửi được tin nhắn. Kiểm tra URL, token và nhật ký máy chủ.")
                            flash(message, "warning")
                            if util.dev_mode() and not webhook_url:
                                dev_code = code
                    else:
                        flash("SMS_PROVIDER không hợp lệ. Hãy đặt là esms hoặc webhook trong file .env.", "danger")
                elif action == "verify":
                    if util.rate_limited(("otp-try", uid), 6, 600):
                        flash("Bạn nhập sai quá nhiều lần. Vui lòng đợi vài phút rồi yêu cầu mã mới.", "warning")
                    else:
                        code = re.sub(r"\D", "", request.form.get("code", ""))[:6]
                        if provider == "esms":
                            cur.execute("""SELECT * FROM auth_tokens WHERE user_id=%s AND purpose='phone_otp_esms'
                                           AND meta=%s AND used_at IS NULL AND expires_at>NOW()
                                           ORDER BY token_id DESC LIMIT 1""", (uid, info["phone"]))
                            pending = cur.fetchone()
                            valid, detail = util.esms_check_otp(info["phone"], code) if pending and len(code) == 6 else (False, "Bạn cần yêu cầu mã OTP mới hoặc mã đã hết hạn.")
                            if valid:
                                cur.execute("UPDATE users SET phone_verified_phone=phone WHERE user_id=%s", (uid,))
                                cur.execute("UPDATE auth_tokens SET used_at=NOW() WHERE user_id=%s AND purpose='phone_otp_esms' AND used_at IS NULL", (uid,))
                                flash("Xác minh số điện thoại thành công!", "success")
                                return redirect(url_for("profile"))
                            flash("OTP không hợp lệ hoặc đã hết hạn. " + detail, "danger")
                        else:
                            row = find_token(cur, f"otp:{uid}:{code}", "phone_otp", uid) if len(code) == 6 else None
                            if row and row["meta"] == info["phone"]:
                                cur.execute("UPDATE users SET phone_verified_phone=phone WHERE user_id=%s", (uid,))
                                cur.execute("UPDATE auth_tokens SET used_at=NOW() WHERE token_id=%s", (row["token_id"],))
                                flash("Xác minh số điện thoại thành công!", "success")
                                return redirect(url_for("profile"))
                            flash("Mã không đúng hoặc đã hết hạn.", "danger")
        return render_template("verify_phone.html", info=info, dev_code=dev_code)

    # ------------------------------------------------------------------ sổ địa chỉ
    def _sync_profile_address(cur, uid):
        cur.execute("SELECT address_line FROM user_addresses WHERE user_id=%s AND is_default=1 LIMIT 1", (uid,))
        d = cur.fetchone()
        if d:
            cur.execute("UPDATE users SET address=%s WHERE user_id=%s", (d["address_line"], uid))

    @app.route("/account/addresses")
    @ctx.customer_required
    def address_book():
        uid = session["user"]["id"]
        with ctx.db() as (conn, cur):
            cur.execute("SELECT COUNT(*) AS n FROM user_addresses WHERE user_id=%s", (uid,))
            if cur.fetchone()["n"] == 0:  # tự tạo từ địa chỉ trong hồ sơ
                cur.execute("SELECT full_name, phone, address FROM users WHERE user_id=%s", (uid,))
                u = cur.fetchone()
                if u and u["address"]:
                    cur.execute("""INSERT INTO user_addresses (user_id, receiver_name, phone, address_line, is_default)
                                   VALUES (%s,%s,%s,%s,1)""", (uid, u["full_name"], u["phone"] or "", u["address"]))
            cur.execute("SELECT * FROM user_addresses WHERE user_id=%s ORDER BY is_default DESC, address_id DESC", (uid,))
            addresses = cur.fetchall()
        return render_template("addresses.html", addresses=addresses, max_addresses=MAX_ADDRESSES)

    @app.route("/account/addresses/save", methods=["POST"])
    @ctx.customer_required
    def address_save():
        uid = session["user"]["id"]
        aid = ctx.to_int(request.form.get("address_id"))
        name = request.form.get("receiver_name", "").strip()
        phone = request.form.get("phone", "").strip()
        line = request.form.get("address_line", "").strip()
        make_default = request.form.get("is_default") == "1"
        if len(name) < 2 or len(name) > 100:
            flash("Vui lòng nhập tên người nhận (2-100 ký tự).", "danger")
        elif not PHONE_RE.match(phone):
            flash("Số điện thoại gồm 10 chữ số, bắt đầu bằng 0.", "danger")
        elif len(line) < 5 or len(line) > 200:
            flash("Địa chỉ cần từ 5 đến 200 ký tự.", "danger")
        else:
            with ctx.db() as (conn, cur):
                cur.execute("SELECT COUNT(*) AS n FROM user_addresses WHERE user_id=%s", (uid,))
                count = cur.fetchone()["n"]
                if aid:
                    cur.execute("SELECT 1 FROM user_addresses WHERE address_id=%s AND user_id=%s", (aid, uid))
                    if not cur.fetchone():
                        flash("Không tìm thấy địa chỉ.", "warning")
                        return redirect(url_for("address_book"))
                    cur.execute("""UPDATE user_addresses SET receiver_name=%s, phone=%s, address_line=%s
                                   WHERE address_id=%s AND user_id=%s""", (name, phone, line, aid, uid))
                else:
                    if count >= MAX_ADDRESSES:
                        flash(f"Bạn chỉ lưu tối đa {MAX_ADDRESSES} địa chỉ.", "warning")
                        return redirect(url_for("address_book"))
                    cur.execute("""INSERT INTO user_addresses (user_id, receiver_name, phone, address_line, is_default)
                                   VALUES (%s,%s,%s,%s,0)""", (uid, name, phone, line))
                    aid = cur.lastrowid
                    if count == 0:
                        make_default = True
                if make_default:
                    cur.execute("UPDATE user_addresses SET is_default=0 WHERE user_id=%s", (uid,))
                    cur.execute("UPDATE user_addresses SET is_default=1 WHERE address_id=%s", (aid,))
                    _sync_profile_address(cur, uid)
            flash("Đã lưu địa chỉ.", "success")
        return redirect(url_for("address_book"))

    @app.route("/account/addresses/<int:address_id>/default", methods=["POST"])
    @ctx.customer_required
    def address_default(address_id):
        uid = session["user"]["id"]
        with ctx.db() as (conn, cur):
            cur.execute("SELECT 1 FROM user_addresses WHERE address_id=%s AND user_id=%s", (address_id, uid))
            if cur.fetchone():
                cur.execute("UPDATE user_addresses SET is_default=0 WHERE user_id=%s", (uid,))
                cur.execute("UPDATE user_addresses SET is_default=1 WHERE address_id=%s", (address_id,))
                _sync_profile_address(cur, uid)
                flash("Đã đặt làm địa chỉ mặc định.", "success")
        return redirect(url_for("address_book"))

    @app.route("/account/addresses/<int:address_id>/delete", methods=["POST"])
    @ctx.customer_required
    def address_delete(address_id):
        uid = session["user"]["id"]
        with ctx.db() as (conn, cur):
            cur.execute("SELECT is_default FROM user_addresses WHERE address_id=%s AND user_id=%s", (address_id, uid))
            row = cur.fetchone()
            if row:
                cur.execute("DELETE FROM user_addresses WHERE address_id=%s AND user_id=%s", (address_id, uid))
                if row["is_default"]:
                    cur.execute("SELECT address_id FROM user_addresses WHERE user_id=%s ORDER BY address_id LIMIT 1", (uid,))
                    nxt = cur.fetchone()
                    if nxt:
                        cur.execute("UPDATE user_addresses SET is_default=1 WHERE address_id=%s", (nxt["address_id"],))
                        _sync_profile_address(cur, uid)
                flash("Đã xóa địa chỉ.", "info")
        return redirect(url_for("address_book"))
