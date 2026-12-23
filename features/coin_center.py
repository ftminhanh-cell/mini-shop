"""Trung tâm xu: thử thách 7 ngày theo đơn mua, nhiệm vụ gắn với giá trị thật cho shop/sàn, ngân sách xu mỗi ngày.

Nguyên tắc: xu là chi phí thật của sàn nên MỌI quà tự động đều
  - cần một hành vi tạo giá trị (đơn đã GIAO thành công, đánh giá có ảnh, khách mới của shop, xác minh tài khoản...),
  - do máy chủ tự tính (trình duyệt không tự báo kết quả),
  - bị giới hạn theo ngày/tuần/tháng và bởi NGÂN SÁCH XU MỖI NGÀY do admin đặt.
"""
from datetime import date, datetime, timedelta

from flask import flash, jsonify, redirect, render_template, request, session, url_for

from .ctx import ctx

DEFAULTS = {
    "daily_budget": 200000,      # tổng xu thưởng tự động tối đa mỗi ngày (toàn sàn)
    "streak_min_order": 100000,  # giá trị hàng tối thiểu mỗi ngày để được 1 ô
    "streak_reward_3": 2000, "streak_reward_5": 3000, "streak_reward_7": 5000,
    "mission_verify": 500,
    "mission_review": 300, "review_weekly_cap": 5,
    "mission_newshop": 800, "newshop_monthly_cap": 3,
    "mission_flash": 500, "flash_weekly_cap": 2,
}
SETTING_LABELS = {
    "daily_budget": "Ngân sách xu thưởng tự động mỗi ngày (toàn sàn)",
    "streak_min_order": "Thử thách 7 ngày: giá trị hàng tối thiểu mỗi ngày (đ)",
    "streak_reward_3": "Thưởng khi đủ 3 ngày (xu)", "streak_reward_5": "Thưởng khi đủ 5 ngày (xu)",
    "streak_reward_7": "Thưởng khi đủ 7 ngày (xu)",
    "mission_verify": "Nhiệm vụ xác minh email + SĐT (xu, 1 lần)",
    "mission_review": "Đánh giá có ảnh (xu / lượt)", "review_weekly_cap": "Số lượt đánh giá có thưởng mỗi tuần",
    "mission_newshop": "Mua lần đầu tại shop mới (xu / lượt)", "newshop_monthly_cap": "Số lượt shop mới có thưởng mỗi tháng",
    "mission_flash": "Mua hàng Flash Sale (xu / lượt)", "flash_weekly_cap": "Số lượt Flash Sale có thưởng mỗi tuần",
}
MAX_VALUE = 100_000_000
STAGES = (3, 5, 7)
CLAIM_GRACE_DAYS = 10     # còn nhận được quà của chu kỳ cũ trong 10 ngày (chờ đơn được giao)
REVIEW_MIN_CHARS = 15


def _to_date(v):
    if isinstance(v, (bytes, bytearray)):
        v = v.decode()
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    return datetime.strptime(str(v)[:10], "%Y-%m-%d").date()


def get_settings(cur):
    cur.execute("SELECT setting_key, setting_value FROM coin_settings")
    cfg = dict(DEFAULTS)
    for r in cur.fetchall():
        if r["setting_key"] in DEFAULTS:
            try:
                cfg[r["setting_key"]] = int(r["setting_value"])
            except ValueError:
                pass
    return cfg


def budget_used_today(cur):
    cur.execute("SELECT COALESCE(SUM(amount),0) AS n FROM coin_claims WHERE DATE(created_at)=CURDATE()")
    return int(cur.fetchone()["n"])


# ---------------------------------------------------------------- thử thách 7 ngày
def _day_totals(cur, uid, since):
    cur.execute("""SELECT DATE(o.order_date) AS dd,
                          SUM(o.total_amount - o.discount_amount) AS goods,
                          SUM(CASE WHEN o.status='Da giao' THEN o.total_amount - o.discount_amount ELSE 0 END) AS confirmed
                   FROM orders o WHERE o.user_id=%s AND o.status<>'Da huy' AND o.order_date>=%s
                   GROUP BY DATE(o.order_date)""", (uid, since))
    return {_to_date(r["dd"]): (float(r["goods"] or 0), float(r["confirmed"] or 0)) for r in cur.fetchall()}


def _streak_view(start, days, min_order, today):
    """Dựng 7 ô của một chu kỳ. Ô 'confirmed' khi đơn trong ngày đó ĐÃ GIAO đủ mức; 'pending' khi đã mua nhưng chờ giao."""
    cells, confirmed, pending = [], 0, 0
    for i in range(7):
        d = start + timedelta(days=i)
        goods, conf = days.get(d, (0.0, 0.0))
        if conf >= min_order:
            state = "confirmed"; confirmed += 1
        elif goods >= min_order:
            state = "pending"; pending += 1
        elif d > today:
            state = "future"
        elif d == today:
            state = "today"
        else:
            state = "missed"
        cells.append({"date": d, "label": d.strftime("%d/%m"), "state": state, "goods": goods})
    return cells, confirmed, pending


def streak_state(cur, uid, cfg, today=None):
    """Trả (main, older): main = chu kỳ hiện tại (hoặc None), older = chu kỳ cũ còn hạn nhận quà."""
    today = today or date.today()
    min_order = cfg["streak_min_order"]
    cur.execute("SELECT streak_id, start_date FROM coin_streaks WHERE user_id=%s ORDER BY start_date DESC LIMIT 2", (uid,))
    rows = [{"id": r["streak_id"], "start": _to_date(r["start_date"])} for r in cur.fetchall()]
    days = _day_totals(cur, uid, today - timedelta(days=CLAIM_GRACE_DAYS + 14))
    last_end = rows[0]["start"] + timedelta(days=6) if rows else None
    # chưa có chu kỳ đang mở -> bắt đầu từ ngày đủ điều kiện sớm nhất (trong 7 ngày gần đây, sau chu kỳ trước)
    if last_end is None or today > last_end:
        cands = sorted(d for d, (g, _) in days.items()
                       if g >= min_order and d >= today - timedelta(days=6) and (last_end is None or d > last_end))
        if cands:
            cur.execute("INSERT IGNORE INTO coin_streaks (user_id, start_date) VALUES (%s,%s)", (uid, cands[0]))
            cur.execute("SELECT streak_id FROM coin_streaks WHERE user_id=%s AND start_date=%s", (uid, cands[0]))
            rows.insert(0, {"id": cur.fetchone()["streak_id"], "start": cands[0]})
    views = []
    for r in rows:
        end = r["start"] + timedelta(days=6)
        cells, confirmed, pending = _streak_view(r["start"], days, min_order, today)
        views.append({"id": r["id"], "start": r["start"], "end": end, "cells": cells, "confirmed": confirmed,
                      "pending": pending, "open": today <= end, "expired": today > end})
    main = views[0] if views and (views[0]["open"] or (today - views[0]["end"]).days <= CLAIM_GRACE_DAYS) else None
    older = [v for v in views if v["expired"] and (today - v["end"]).days <= CLAIM_GRACE_DAYS]
    today_goods = days.get(today, (0.0, 0.0))[0]
    return main, older, today_goods


# ---------------------------------------------------------------- nhiệm vụ & quà có thể nhận
def _claimed(cur, uid):
    cur.execute("SELECT mission_key, ref_key FROM coin_claims WHERE user_id=%s", (uid,))
    return {(r["mission_key"], r["ref_key"]) for r in cur.fetchall()}


def _count_claims(cur, uid, key, days):
    cur.execute("SELECT COUNT(*) AS n FROM coin_claims WHERE user_id=%s AND mission_key=%s AND created_at>=%s",
                (uid, key, datetime.now() - timedelta(days=days)))
    return int(cur.fetchone()["n"])


def center_state(cur, uid):
    cfg = get_settings(cur)
    today = date.today()
    claimed = _claimed(cur, uid)
    main, older, today_goods = streak_state(cur, uid, cfg, today)
    used = budget_used_today(cur)
    missions, claimable = [], []

    def add_claim(key, ref, title, amount):
        claimable.append({"mission": key, "ref": str(ref), "title": title, "amount": amount})

    # --- thử thách 7 ngày: quà theo mốc (chu kỳ hiện tại + chu kỳ cũ còn hạn)
    for v in ([main] if main else []) + [o for o in older if not main or o["id"] != main["id"]]:
        for st in STAGES:
            if v["confirmed"] >= st and ("streak_%d" % st, str(v["id"])) not in claimed:
                add_claim(f"streak_{st}", v["id"], f"Thử thách 7 ngày ({v['start'].strftime('%d/%m')}): đủ {st} ngày mua ≥ "
                          f"{cfg['streak_min_order']:,} đ".replace(",", "."), cfg[f"streak_reward_{st}"])

    # --- xác minh tài khoản (1 lần)
    cur.execute("""SELECT email, phone, email_verified_email, phone_verified_phone FROM users WHERE user_id=%s""", (uid,))
    u = cur.fetchone() or {}
    verified = bool(u.get("email") and u.get("email") == u.get("email_verified_email")
                    and u.get("phone") and u.get("phone") == u.get("phone_verified_phone"))
    done = ("verify", "once") in claimed
    missions.append({"key": "verify", "icon": "bi-patch-check", "title": "Xác minh email và số điện thoại",
                     "why": "Tài khoản thật giúp shop liên hệ giao hàng và giúp sàn ngăn tài khoản ảo.",
                     "reward": cfg["mission_verify"], "status": "done" if done else ("claimable" if verified else "locked"),
                     "hint": "" if verified else "Xác minh cả email và số điện thoại trong Tài khoản."})
    if verified and not done:
        add_claim("verify", "once", "Xác minh email và số điện thoại", cfg["mission_verify"])

    # --- đánh giá có ảnh
    left = cfg["review_weekly_cap"] - _count_claims(cur, uid, "review", 7)
    cur.execute("""SELECT r.review_id, p.product_name FROM product_review r
                   JOIN order_details od ON od.order_detail_id=r.order_detail_id
                   JOIN product_vari v ON v.vari_id=od.vari_id JOIN products p ON p.product_id=v.product_id
                   WHERE r.user_id=%s AND r.created_at>=%s AND CHAR_LENGTH(r.comment)>=%s
                     AND EXISTS (SELECT 1 FROM review_images ri WHERE ri.review_id=r.review_id)
                   ORDER BY r.review_id DESC LIMIT 20""", (uid, datetime.now() - timedelta(days=30), REVIEW_MIN_CHARS))
    items = [r for r in cur.fetchall() if ("review", str(r["review_id"])) not in claimed][:max(0, left)]
    for r in items:
        add_claim("review", r["review_id"], f"Đánh giá có ảnh: {r['product_name']}", cfg["mission_review"])
    missions.append({"key": "review", "icon": "bi-camera", "title": "Đánh giá có ảnh thật",
                     "why": "Ảnh và nhận xét thật giúp shop bán được hàng và giúp khách khác chọn đúng sản phẩm.",
                     "reward": cfg["mission_review"], "status": "claimable" if items else ("capped" if left <= 0 else "locked"),
                     "hint": (f"Tuần này đã nhận đủ {cfg['review_weekly_cap']} lượt." if left <= 0 else
                              f"Viết đánh giá ≥ {REVIEW_MIN_CHARS} ký tự kèm ít nhất 1 ảnh cho đơn đã giao.")})

    # --- mua lần đầu tại shop mới
    left = cfg["newshop_monthly_cap"] - _count_claims(cur, uid, "newshop", 30)
    cur.execute("""SELECT o.order_id, s.shop_name FROM orders o
                   JOIN order_details od ON od.order_id=o.order_id
                   JOIN product_vari v ON v.vari_id=od.vari_id JOIN products p ON p.product_id=v.product_id
                   JOIN sellers s ON s.seller_id=p.seller_id
                   WHERE o.user_id=%s AND o.status='Da giao' AND o.order_date>=%s
                     AND NOT EXISTS (SELECT 1 FROM orders o2 JOIN order_details d2 ON d2.order_id=o2.order_id
                                     JOIN product_vari v2 ON v2.vari_id=d2.vari_id JOIN products p2 ON p2.product_id=v2.product_id
                                     WHERE o2.user_id=o.user_id AND p2.seller_id=p.seller_id
                                       AND o2.order_id<o.order_id AND o2.status<>'Da huy')
                   GROUP BY o.order_id, s.shop_name
                   HAVING SUM(od.subtotal) >= %s ORDER BY o.order_id DESC LIMIT 20""",
                (uid, datetime.now() - timedelta(days=30), cfg["streak_min_order"]))
    items = [r for r in cur.fetchall() if ("newshop", str(r["order_id"])) not in claimed][:max(0, left)]
    for r in items:
        add_claim("newshop", r["order_id"], f"Lần đầu mua tại {r['shop_name']} (đơn #{r['order_id']})", cfg["mission_newshop"])
    missions.append({"key": "newshop", "icon": "bi-shop-window", "title": "Mua lần đầu tại một shop mới",
                     "why": "Shop có thêm khách mới, sàn có thêm đơn thật.",
                     "reward": cfg["mission_newshop"], "status": "claimable" if items else ("capped" if left <= 0 else "locked"),
                     "hint": (f"Tháng này đã nhận đủ {cfg['newshop_monthly_cap']} lượt." if left <= 0 else
                              f"Mua đơn ≥ {cfg['streak_min_order']:,} đ tại shop bạn chưa từng mua và đơn được giao thành công.".replace(",", "."))})

    # --- mua hàng Flash Sale
    left = cfg["flash_weekly_cap"] - _count_claims(cur, uid, "flash", 7)
    cur.execute("""SELECT DISTINCT o.order_id FROM orders o JOIN order_details od ON od.order_id=o.order_id
                   WHERE o.user_id=%s AND o.status='Da giao' AND od.flash_event_id IS NOT NULL AND o.order_date>=%s
                   ORDER BY o.order_id DESC LIMIT 20""", (uid, datetime.now() - timedelta(days=14)))
    items = [r for r in cur.fetchall() if ("flash", str(r["order_id"])) not in claimed][:max(0, left)]
    for r in items:
        add_claim("flash", r["order_id"], f"Mua hàng Flash Sale (đơn #{r['order_id']})", cfg["mission_flash"])
    missions.append({"key": "flash", "icon": "bi-lightning-charge", "title": "Mua sản phẩm Flash Sale",
                     "why": "Giúp shop xả hàng đúng chiến dịch và giúp sàn chạy sự kiện hiệu quả.",
                     "reward": cfg["mission_flash"], "status": "claimable" if items else ("capped" if left <= 0 else "locked"),
                     "hint": (f"Tuần này đã nhận đủ {cfg['flash_weekly_cap']} lượt." if left <= 0 else
                              "Mua sản phẩm đang Flash Sale và đơn được giao thành công.")})

    stages = []
    if main:
        for st in STAGES:
            is_claimed = (f"streak_{st}", str(main["id"])) in claimed
            stages.append({"stage": st, "reward": cfg[f"streak_reward_{st}"], "ref": main["id"],
                           "status": "claimed" if is_claimed else ("claimable" if main["confirmed"] >= st else "locked")})
    cur.execute("SELECT coin_balance FROM users WHERE user_id=%s", (uid,))
    balance = int((cur.fetchone() or {}).get("coin_balance") or 0)
    budget_left = max(0, cfg["daily_budget"] - used)
    return {"cfg": cfg, "balance": balance, "streak": main, "stages": stages, "today_goods": today_goods,
            "missions": missions, "claimable": claimable, "budget_left": budget_left,
            "budget_pct": int(budget_left * 100 / cfg["daily_budget"]) if cfg["daily_budget"] else 0, "today": today}


def claim_reward(cur, uid, mission, ref):
    """Nhận một phần quà. Trả (ok, message). Chạy trong giao dịch của người gọi."""
    state = center_state(cur, uid)
    item = next((c for c in state["claimable"] if c["mission"] == mission and c["ref"] == str(ref)), None)
    if not item:
        return False, "Phần quà này chưa đủ điều kiện hoặc bạn đã nhận rồi."
    if item["amount"] <= 0:
        return False, "Phần quà này hiện đang tắt."
    if item["amount"] > state["budget_left"]:
        return False, "Quà xu hôm nay đã được nhận hết. Hãy quay lại vào ngày mai nhé!"
    try:
        cur.execute("INSERT INTO coin_claims (user_id, mission_key, ref_key, amount) VALUES (%s,%s,%s,%s)",
                    (uid, mission, str(ref), item["amount"]))
    except ctx.dberr.IntegrityError:
        return False, "Bạn đã nhận phần quà này rồi."
    cur.execute("""INSERT INTO coin_transactions (user_id, order_id, tx_type, amount, note)
                   VALUES (%s,NULL,'mission',%s,%s)""", (uid, item["amount"], item["title"][:200]))
    cur.execute("UPDATE users SET coin_balance=coin_balance+%s WHERE user_id=%s", (item["amount"], uid))
    ctx.notify_user(cur, uid, "Bạn nhận được xu thưởng", f"+{item['amount']} xu: {item['title']}", "/account/coins")
    return True, f"Đã nhận +{item['amount']:,} xu!".replace(",", ".")


# ---------------------------------------------------------------- admin
def admin_overview(cur):
    cfg = get_settings(cur)
    cur.execute("""SELECT t.tx_id, t.tx_type, t.amount, t.note, t.created_at, u.username
                   FROM coin_transactions t JOIN users u ON u.user_id=t.user_id
                   WHERE t.tx_type IN ('mission','adjust') ORDER BY t.tx_id DESC LIMIT 50""")
    return {"coin_cfg": cfg, "coin_labels": SETTING_LABELS, "coin_used_today": budget_used_today(cur),
            "coin_log": cur.fetchall()}


def register(app):
    @app.route("/account/coins")
    @ctx.customer_required
    def coins_page():
        uid = session["user"]["id"]
        with ctx.db() as (conn, cur):
            state = center_state(cur, uid)
            cur.execute("SELECT * FROM coin_transactions WHERE user_id=%s ORDER BY tx_id DESC LIMIT 60", (uid,))
            txs = cur.fetchall()
        from . import commerce
        return render_template("coins.html", txs=txs, earn_percent=commerce.COIN_EARN_PERCENT,
                               max_percent=commerce.COIN_MAX_PERCENT, **state)

    @app.route("/account/coins/claim", methods=["POST"])
    @ctx.customer_required
    def coins_claim():
        uid = session["user"]["id"]
        with ctx.db() as (conn, cur):
            ok, msg = claim_reward(cur, uid, request.form.get("mission", ""), request.form.get("ref", ""))
        flash(msg, "success" if ok else "warning")
        return redirect(url_for("coins_page") + "#missions")

    @app.route("/api/coins/summary")
    def coins_summary():
        u = session.get("user")
        if not u or u.get("role") != "user":
            return jsonify(ok=False), 401
        with ctx.db() as (conn, cur):
            st = center_state(cur, u["id"])
        s = st["streak"]
        return jsonify(ok=True, balance=st["balance"], claimable=len(st["claimable"]),
                       min_order=st["cfg"]["streak_min_order"], today_goods=st["today_goods"],
                       streak=None if not s else {"confirmed": s["confirmed"], "pending": s["pending"], "open": s["open"],
                                                  "cells": [c["state"] for c in s["cells"]]})

    @app.route("/admin/tools/coins/settings", methods=["POST"])
    @ctx.admin_required
    def admin_coin_settings():
        values = {}
        for key in DEFAULTS:
            raw = request.form.get(key, "").strip()
            if not raw.isdigit() or int(raw) > MAX_VALUE:
                flash(f"Giá trị '{SETTING_LABELS[key]}' phải là số nguyên từ 0 đến {MAX_VALUE:,}.".replace(",", "."), "danger")
                return redirect(url_for("admin_tools", tab="coins"))
            values[key] = int(raw)
        if not values["streak_reward_3"] <= values["streak_reward_5"] <= values["streak_reward_7"]:
            flash("Mức thưởng phải tăng dần theo số ngày (3 ≤ 5 ≤ 7).", "danger")
            return redirect(url_for("admin_tools", tab="coins"))
        with ctx.db() as (conn, cur):
            for key, val in values.items():
                cur.execute("""INSERT INTO coin_settings (setting_key, setting_value) VALUES (%s,%s)
                               ON DUPLICATE KEY UPDATE setting_value=VALUES(setting_value)""", (key, str(val)))
        flash("Đã lưu cấu hình xu & nhiệm vụ.", "success")
        return redirect(url_for("admin_tools", tab="coins"))

    @app.route("/admin/tools/coins/grant", methods=["POST"])
    @ctx.admin_required
    def admin_coin_grant():
        ident = request.form.get("identifier", "").strip()
        note = request.form.get("note", "").strip()[:150]
        try:
            amount = int(request.form.get("amount", ""))
        except ValueError:
            amount = 0
        if not ident or amount == 0 or abs(amount) > 500_000 or len(note) < 3:
            flash("Nhập tên đăng nhập/email, số xu khác 0 (tối đa ±500.000) và lý do (≥ 3 ký tự).", "danger")
            return redirect(url_for("admin_tools", tab="coins"))
        with ctx.db() as (conn, cur):
            cur.execute("SELECT user_id, username, coin_balance FROM users WHERE username=%s OR email=%s LIMIT 1", (ident, ident))
            u = cur.fetchone()
            if not u:
                flash("Không tìm thấy khách hàng.", "warning")
            elif u["coin_balance"] + amount < 0:
                flash(f"Không thể trừ quá số dư hiện có ({u['coin_balance']} xu).", "warning")
            else:
                cur.execute("UPDATE users SET coin_balance=coin_balance+%s WHERE user_id=%s", (amount, u["user_id"]))
                cur.execute("""INSERT INTO coin_transactions (user_id, order_id, tx_type, amount, note)
                               VALUES (%s,NULL,'adjust',%s,%s)""", (u["user_id"], amount, f"Điều chỉnh: {note}"))
                ctx.notify_user(cur, u["user_id"], "Bạn được tặng xu" if amount > 0 else "Xu của bạn được điều chỉnh",
                                f"{'+' if amount > 0 else ''}{amount} xu. Lý do: {note}", "/account/coins")
                flash(f"Đã {'cộng' if amount > 0 else 'trừ'} {abs(amount):,} xu cho {u['username']}.".replace(",", "."), "success")
        return redirect(url_for("admin_tools", tab="coins"))
