"""Tiện ích nhỏ: giới hạn tốc độ, token, gửi email/SMS (cấu hình qua biến môi trường)."""
import hashlib
import json
import os
import secrets
import smtplib
import ssl
import string
import threading
import time
import urllib.request
import urllib.parse
from collections import defaultdict, deque
from email.message import EmailMessage

_lock = threading.Lock()
_hits = defaultdict(deque)


def rate_limited(key, limit, window_seconds):
    """True nếu `key` đã vượt `limit` lần trong `window_seconds`. Lưu trong bộ nhớ của tiến trình."""
    now = time.time()
    with _lock:
        if len(_hits) > 5000:  # dọn khóa cũ
            for k in [k for k, q in _hits.items() if not q or now - q[-1] > 3600]:
                _hits.pop(k, None)
        q = _hits[key]
        while q and now - q[0] > window_seconds:
            q.popleft()
        if len(q) >= limit:
            return True
        q.append(now)
        return False


def new_token():
    return secrets.token_urlsafe(32)


def hash_token(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def dev_mode():
    return os.getenv("FLASK_DEBUG", "0") == "1" or os.getenv("SHOW_DEV_LINKS", "0") == "1"


def send_mail(to_addr, subject, body):
    """Gửi email qua SMTP nếu đã cấu hình SMTP_HOST. Trả True nếu gửi được."""
    host = os.getenv("SMTP_HOST", "").strip()
    if not host:
        print(f"[MAIL - chưa cấu hình SMTP] Tới: {to_addr} | {subject}\n{body}\n")
        return False
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = os.getenv("SMTP_FROM") or os.getenv("SMTP_USER") or "no-reply@minishop.local"
    msg["To"] = to_addr
    msg.set_content(body)
    port = int(os.getenv("SMTP_PORT", "587"))
    user, pwd = os.getenv("SMTP_USER", ""), os.getenv("SMTP_PASSWORD", "")
    try:
        if os.getenv("SMTP_SSL", "0") == "1":
            with smtplib.SMTP_SSL(host, port, context=ssl.create_default_context(), timeout=15) as s:
                if user:
                    s.login(user, pwd)
                s.send_message(msg)
        else:
            with smtplib.SMTP(host, port, timeout=15) as s:
                s.starttls(context=ssl.create_default_context())
                if user:
                    s.login(user, pwd)
                s.send_message(msg)
        return True
    except Exception as exc:  # noqa: BLE001 - không để lỗi mail làm hỏng luồng chính
        print(f"[MAIL] Gửi thất bại tới {to_addr}: {exc}")
        return False


def send_sms(phone, message):
    """Gửi SMS qua webhook (SMS_WEBHOOK_URL nhận JSON {to, message}). Không cấu hình -> in ra console."""
    url = os.getenv("SMS_WEBHOOK_URL", "").strip()
    if not url:
        # Không ghi OTP hoặc số điện thoại ra log server khi chưa cấu hình SMS gateway.
        print("[SMS] Chưa cấu hình SMS_WEBHOOK_URL; không gửi OTP.")
        return False
    req = urllib.request.Request(url, data=json.dumps({"to": phone, "message": message}).encode("utf-8"),
                                 headers={"Content-Type": "application/json"}, method="POST")
    token = os.getenv("SMS_WEBHOOK_TOKEN", "")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return 200 <= resp.status < 300
    except Exception as exc:  # noqa: BLE001
        print(f"[SMS] Gửi thất bại tới {phone}: {exc}")
        return False


def allocate(total, weights):
    """Chia số nguyên `total` theo tỷ lệ `weights`, tổng các phần luôn đúng bằng `total`."""
    total = int(total)
    wsum = sum(weights)
    if total <= 0 or wsum <= 0:
        return [0] * len(weights)
    raw = [total * w / wsum for w in weights]
    parts = [int(x) for x in raw]
    left = total - sum(parts)
    order = sorted(range(len(weights)), key=lambda i: raw[i] - parts[i], reverse=True)
    for i in order[:left]:
        parts[i] += 1
    return parts


def esms_send_otp(phone, message_template=None):
    """Yêu cầu eSMS tự sinh và gửi OTP; không nhận/lưu mã OTP dạng rõ ở website."""
    api_key = os.getenv("ESMS_API_KEY", "").strip()
    secret_key = os.getenv("ESMS_SECRET_KEY", "").strip()
    brandname = os.getenv("ESMS_BRANDNAME", "").strip()
    if not all((api_key, secret_key, brandname)):
        return False, "Thiếu ESMS_API_KEY, ESMS_SECRET_KEY hoặc ESMS_BRANDNAME."
    params = {
        "Phone": phone, "ApiKey": api_key, "SecretKey": secret_key,
        "TimeAlive": "5", "NumCharOfCode": "6", "Brandname": brandname,
        "Type": "2", "IsNumber": "1",
        "message": message_template or "{OTP} la ma xac minh Mini Shop cua ban. Hieu luc 5 phut.",
    }
    url = "https://rest.esms.vn/MainService.svc/json/SendMessageAutoGenCode_V4_get?" + urllib.parse.urlencode(params)
    try:
        req = urllib.request.Request(url, headers={"Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        if str(data.get("CodeResult")) == "100":
            return True, "Đã gửi OTP qua eSMS."
        return False, str(data.get("ErrorMessage") or data.get("CodeResult") or "eSMS từ chối gửi OTP.")
    except Exception as exc:
        return False, f"Không kết nối được eSMS: {exc}"


def esms_check_otp(phone, code):
    """Kiểm tra OTP với eSMS; mã chỉ hợp lệ khi eSMS trả CodeResult=100."""
    api_key = os.getenv("ESMS_API_KEY", "").strip()
    secret_key = os.getenv("ESMS_SECRET_KEY", "").strip()
    if not api_key or not secret_key:
        return False, "Chưa cấu hình thông tin eSMS."
    params = {"ApiKey": api_key, "SecretKey": secret_key, "Phone": phone, "Code": code}
    url = "https://rest.esms.vn/MainService.svc/json/CheckCodeGen_V4_get?" + urllib.parse.urlencode(params)
    try:
        req = urllib.request.Request(url, headers={"Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        if str(data.get("CodeResult")) == "100":
            return True, "OTP hợp lệ."
        return False, str(data.get("ErrorMessage") or data.get("CodeResult") or "OTP không đúng hoặc đã hết hạn.")
    except Exception as exc:
        return False, f"Không kết nối được eSMS: {exc}"


PASSWORD_RULE = "Mật khẩu tối thiểu 8 ký tự, có ít nhất 1 chữ in hoa và 1 ký tự đặc biệt."


def password_error(pw):
    """Trả về thông báo lỗi nếu mật khẩu chưa đạt chính sách, ngược lại trả về None."""
    if (len(pw) < 8 or not any(c.isupper() for c in pw)
            or not any(c in string.punctuation for c in pw)):
        return PASSWORD_RULE
    return None
