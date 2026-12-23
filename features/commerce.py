"""Thương mại: voucher sàn/freeship, xu thưởng, Flash Sale, combo mua kèm, lịch sử trạng thái đơn.

Nguyên tắc tiền: giảm giá do SÀN tài trợ (voucher sàn, freeship, xu) chỉ làm giảm số tiền khách trả
(orders.final_amount / payment.amount). Hoa hồng và tiền shop thực nhận (seller_amount) KHÔNG đổi.
"""
import os
from decimal import Decimal, ROUND_HALF_UP

from flask import jsonify, render_template, request, session

from . import util
from .ctx import ctx

COIN_EARN_PERCENT = Decimal(os.getenv("COIN_EARN_PERCENT", "1"))   # % giá trị hàng hoàn xu khi giao thành công
COIN_MAX_PERCENT = int(os.getenv("COIN_MAX_PERCENT", "50"))        # tối đa % giá trị hàng được trả bằng xu

STATUS_NOTES = {
    "Cho xac nhan": "Đơn hàng được tạo, chờ shop xác nhận",
    "Da xac nhan": "Shop đã xác nhận đơn hàng",
    "Dang giao": "Đơn hàng đã giao cho đơn vị vận chuyển",
    "Da giao": "Giao hàng thành công",
    "Da huy": "Đơn hàng đã bị hủy",
}


# ---------------------------------------------------------------- lịch sử trạng thái
def log_status(cur, order_id, status, note=None):
    cur.execute("INSERT INTO order_status_history (order_id, status, note) VALUES (%s,%s,%s)",
                (order_id, status, (note or STATUS_NOTES.get(status, status))[:255]))


def order_history(cur, order_id):
    cur.execute("""SELECT status, note, created_at FROM order_status_history
                   WHERE order_id=%s ORDER BY history_id""", (order_id,))
    return cur.fetchall()


def on_status_change(cur, order_id, new_status, note=None):
    """Gọi mỗi khi đơn đổi trạng thái (tạo đơn dùng log_status trực tiếp)."""
    log_status(cur, order_id, new_status, note)
    if new_status == "Da huy":
        refund_coins(cur, order_id)
        restore_flash(cur, order_id)
    elif new_status == "Da giao":
        award_coins(cur, order_id)


# ---------------------------------------------------------------- xu thưởng
def refund_coins(cur, order_id):
    cur.execute("SELECT user_id, coin_used FROM orders WHERE order_id=%s", (order_id,))
    o = cur.fetchone()
    if not o or not o["coin_used"]:
        return
    cur.execute("""INSERT IGNORE INTO coin_transactions (user_id, order_id, tx_type, amount, note)
                   VALUES (%s,%s,'refund',%s,%s)""",
                (o["user_id"], order_id, o["coin_used"], f"Hoàn xu do hủy đơn #{order_id}"))
    if cur.rowcount == 1:
        cur.execute("UPDATE users SET coin_balance=coin_balance+%s WHERE user_id=%s", (o["coin_used"], o["user_id"]))


def award_coins(cur, order_id):
    cur.execute("""SELECT user_id, total_amount, discount_amount, platform_discount, coin_used
                   FROM orders WHERE order_id=%s""", (order_id,))
    o = cur.fetchone()
    if not o:
        return 0
    base = (Decimal(o["total_amount"]) - Decimal(o["discount_amount"])
            - Decimal(o["platform_discount"]) - Decimal(o["coin_used"]))
    coins = int(max(Decimal(0), base) * COIN_EARN_PERCENT / Decimal(100))
    if coins <= 0:
        return 0
    cur.execute("""INSERT IGNORE INTO coin_transactions (user_id, order_id, tx_type, amount, note)
                   VALUES (%s,%s,'earn',%s,%s)""",
                (o["user_id"], order_id, coins, f"Thưởng xu từ đơn hàng #{order_id}"))
    if cur.rowcount == 1:
        cur.execute("UPDATE users SET coin_balance=coin_balance+%s WHERE user_id=%s", (coins, o["user_id"]))
        cur.execute("UPDATE orders SET coin_earned=%s WHERE order_id=%s", (coins, order_id))
        ctx.notify_user(cur, o["user_id"], "Bạn nhận được xu thưởng",
                        f"+{coins:,} xu từ đơn hàng #{order_id}. 1 xu = 1 đ khi thanh toán.".replace(",", "."),
                        "/account/coins")
    return coins


# ---------------------------------------------------------------- Flash Sale
FLASH_SQL = """SELECT ep.event_id, ep.flash_stock, ep.flash_sold FROM event_products ep
               JOIN events ev ON ev.event_id=ep.event_id AND ev.status='Published' AND ev.is_flash=1
                    AND NOW() BETWEEN ev.start_at AND ev.end_at
               WHERE ep.product_id=%s ORDER BY ep.discount_percent DESC LIMIT 1 FOR UPDATE"""


def reserve_flash(cur, rows, wanted):
    """Trừ suất Flash Sale cho các sản phẩm đang flash. Trả {vari_id: event_id}."""
    per_product = {}
    for vid, qty in wanted.items():
        v = rows[vid]
        per_product.setdefault(v["product_id"], [v["product_name"], 0])
        per_product[v["product_id"]][1] += qty
    flash_map = {}
    for pid, (name, qty) in per_product.items():
        cur.execute(FLASH_SQL, (pid,))
        ep = cur.fetchone()
        if not ep or ep["flash_stock"] is None:
            continue
        remaining = ep["flash_stock"] - ep["flash_sold"]
        if remaining <= 0:
            continue  # hết suất: giá thường đã được áp dụng ở truy vấn giá
        if qty > remaining:
            raise ValueError(f"'{name}' đang Flash Sale, chỉ còn {remaining} suất. Vui lòng giảm số lượng.")
        cur.execute("UPDATE event_products SET flash_sold=flash_sold+%s WHERE event_id=%s AND product_id=%s",
                    (qty, ep["event_id"], pid))
        for vid in wanted:
            if rows[vid]["product_id"] == pid:
                flash_map[vid] = ep["event_id"]
    return flash_map


def restore_flash(cur, order_id):
    cur.execute("""SELECT od.quantity, od.flash_event_id, v.product_id FROM order_details od
                   JOIN product_vari v ON v.vari_id=od.vari_id
                   WHERE od.order_id=%s AND od.flash_event_id IS NOT NULL""", (order_id,))
    for r in cur.fetchall():
        cur.execute("""UPDATE event_products SET flash_sold=CASE WHEN flash_sold>%s THEN flash_sold-%s ELSE 0 END
                       WHERE event_id=%s AND product_id=%s""",
                    (r["quantity"], r["quantity"], r["flash_event_id"], r["product_id"]))


# ---------------------------------------------------------------- combo mua kèm
def active_deals(cur, seller_id):
    cur.execute("""SELECT deal_id, title, min_qty, discount_percent FROM bundle_deals
                   WHERE seller_id=%s AND is_active=1 AND NOW() BETWEEN start_date AND end_date""", (seller_id,))
    deals = cur.fetchall()
    for d in deals:
        cur.execute("SELECT product_id FROM bundle_deal_products WHERE deal_id=%s", (d["deal_id"],))
        d["product_ids"] = {r["product_id"] for r in cur.fetchall()}
    return deals


def apply_bundle_prices(cur, by_seller, wanted):
    """Giảm đơn giá các dòng thuộc combo khi đủ số lượng tối thiểu (shop chịu giảm giá)."""
    for seller_id, vs in by_seller.items():
        best = {}
        for d in active_deals(cur, seller_id):
            qty = sum(wanted[v["vari_id"]] for v in vs if v["product_id"] in d["product_ids"])
            if qty >= d["min_qty"]:
                for pid in d["product_ids"]:
                    best[pid] = max(best.get(pid, Decimal(0)), Decimal(d["discount_percent"]))
        for v in vs:
            pct = best.get(v["product_id"])
            if pct:
                v["price"] = (Decimal(v["price"]) * (Decimal(100) - pct) / Decimal(100)).quantize(Decimal("1"), ROUND_HALF_UP)


# ---------------------------------------------------------------- voucher sàn
def check_voucher_limits(cur, v, user_id):
    cur.execute("""SELECT COUNT(DISTINCT u.checkout_ref) AS n FROM platform_voucher_uses u
                   JOIN orders o ON o.order_id=u.order_id WHERE u.voucher_id=%s AND o.status<>'Da huy'""",
                (v["voucher_id"],))
    if v["usage_limit"] is not None and cur.fetchone()["n"] >= v["usage_limit"]:
        raise ValueError("Voucher đã hết lượt sử dụng.")
    cur.execute("""SELECT COUNT(DISTINCT u.checkout_ref) AS n FROM platform_voucher_uses u
                   JOIN orders o ON o.order_id=u.order_id
                   WHERE u.voucher_id=%s AND u.user_id=%s AND o.status<>'Da huy'""", (v["voucher_id"], user_id))
    if cur.fetchone()["n"] >= v["per_user_limit"]:
        raise ValueError("Bạn đã dùng hết lượt của voucher này.")


def apply_extras(cur, user_id, results, form):
    """Áp voucher sàn / freeship / xu lên các đơn vừa tạo (cùng một lần thanh toán)."""
    code = (form.get("platform_code") or "").strip().upper()
    use_coins = form.get("use_coins") == "1"
    if not results or (not code and not use_coins):
        return
    n = len(results)
    goods = [int(r["goods"]) for r in results]
    ships = [int(r["ship"]) for r in results]
    total_goods, total_ship = sum(goods), sum(ships)
    plat, shipd = [0] * n, [0] * n
    voucher = None

    if code:
        cur.execute("""SELECT * FROM platform_vouchers WHERE code=%s AND is_active=1
                       AND NOW() BETWEEN start_date AND end_date FOR UPDATE""", (code,))
        voucher = cur.fetchone()
        if not voucher:
            raise ValueError("Voucher sàn không hợp lệ hoặc đã hết hạn.")
        check_voucher_limits(cur, voucher, user_id)
        if total_goods < voucher["min_order"]:
            raise ValueError(f"Voucher chỉ áp dụng cho đơn từ {int(voucher['min_order']):,} đ.".replace(",", "."))
        amount, pct = Decimal(voucher["discount_amount"]), Decimal(voucher["discount_percent"])
        if voucher["voucher_type"] == "freeship":
            cap = int(amount) if amount > 0 else total_ship
            shipd = util.allocate(min(total_ship, cap), ships)
        else:
            d = amount if amount > 0 else Decimal(total_goods) * pct / Decimal(100)
            if voucher["max_discount"] is not None:
                d = min(d, Decimal(voucher["max_discount"]))
            plat = util.allocate(min(int(d), total_goods), goods)
        if sum(plat) + sum(shipd) <= 0:
            raise ValueError("Voucher không áp dụng được cho đơn hàng này.")

    coin = [0] * n
    if use_coins:
        cur.execute("SELECT coin_balance FROM users WHERE user_id=%s FOR UPDATE", (user_id,))
        balance = int(cur.fetchone()["coin_balance"] or 0)
        after_goods = [goods[i] - plat[i] for i in range(n)]
        cap = sum(after_goods) * COIN_MAX_PERCENT // 100
        use = min(balance, cap)
        if use > 0:
            coin = util.allocate(use, after_goods)
            cur.execute("UPDATE users SET coin_balance=coin_balance-%s WHERE user_id=%s AND coin_balance>=%s",
                        (sum(coin), user_id, sum(coin)))
            if cur.rowcount != 1:
                raise ValueError("Số dư xu không đủ.")

    checkout_ref = util.new_token()[:32]
    for i, r in enumerate(results):
        extra = plat[i] + shipd[i] + coin[i]
        if not extra:
            continue
        new_final = max(Decimal(0), Decimal(r["final"]) - extra)
        cur.execute("""UPDATE orders SET platform_discount=%s, ship_discount=%s, coin_used=%s, final_amount=%s,
                       platform_voucher_code=%s WHERE order_id=%s""",
                    (plat[i], shipd[i], coin[i], new_final, code if voucher else None, r["order_id"]))
        cur.execute("UPDATE payment SET amount=%s WHERE order_id=%s", (new_final, r["order_id"]))
        if voucher and (plat[i] or shipd[i]):
            cur.execute("""INSERT INTO platform_voucher_uses (voucher_id, user_id, order_id, checkout_ref, amount)
                           VALUES (%s,%s,%s,%s,%s)""",
                        (voucher["voucher_id"], user_id, r["order_id"], checkout_ref, plat[i] + shipd[i]))
        if coin[i]:
            cur.execute("""INSERT INTO coin_transactions (user_id, order_id, tx_type, amount, note)
                           VALUES (%s,%s,'spend',%s,%s)""",
                        (user_id, r["order_id"], -coin[i], f"Dùng xu thanh toán đơn #{r['order_id']}"))
        r["final"] = new_final
        r["discount"] = Decimal(r["discount"]) + extra


# ---------------------------------------------------------------- dữ liệu cho giỏ hàng / trang xu
def cart_extras(cur, user_id, seller_ids):
    cur.execute("SELECT * FROM user_addresses WHERE user_id=%s ORDER BY is_default DESC, address_id DESC", (user_id,))
    addresses = cur.fetchall()
    cur.execute("SELECT coin_balance FROM users WHERE user_id=%s", (user_id,))
    coins = int((cur.fetchone() or {}).get("coin_balance") or 0)
    cur.execute("""SELECT code, title, voucher_type, discount_percent, discount_amount, max_discount, min_order, end_date
                   FROM platform_vouchers WHERE is_active=1 AND NOW() BETWEEN start_date AND end_date
                   ORDER BY voucher_id DESC LIMIT 6""")
    vouchers = cur.fetchall()
    deals = []
    for sid in seller_ids:
        for d in active_deals(cur, sid):
            deals.append({"seller_id": sid, "title": d["title"], "min_qty": d["min_qty"],
                          "percent": float(d["discount_percent"]), "product_ids": sorted(d["product_ids"])})
    return {"addresses": addresses, "coin_balance": coins, "platform_vouchers": vouchers,
            "bundle_deals": deals, "coin_max_percent": COIN_MAX_PERCENT}


def register(app):
    @app.route("/api/platform-voucher/preview", methods=["POST"])
    def platform_voucher_preview():
        u = session.get("user")
        if not u or u.get("role") != "user":
            return jsonify(ok=False, message="Vui lòng đăng nhập."), 401
        code = ((request.get_json(silent=True) or {}).get("code") or "").strip().upper()
        if not code:
            return jsonify(ok=False, message="Hãy nhập mã voucher.")
        with ctx.db() as (conn, cur):
            cur.execute("""SELECT * FROM platform_vouchers WHERE code=%s AND is_active=1
                           AND NOW() BETWEEN start_date AND end_date""", (code,))
            v = cur.fetchone()
            if not v:
                return jsonify(ok=False, message="Voucher không hợp lệ hoặc đã hết hạn.")
            try:
                check_voucher_limits(cur, v, u["id"])
            except ValueError as err:
                return jsonify(ok=False, message=str(err))
        return jsonify(ok=True, code=code, type=v["voucher_type"], percent=float(v["discount_percent"]),
                       amount=float(v["discount_amount"]),
                       max_discount=float(v["max_discount"]) if v["max_discount"] is not None else None,
                       min_order=float(v["min_order"]), title=v["title"])
