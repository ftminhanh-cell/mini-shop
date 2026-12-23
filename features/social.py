"""Theo dõi shop, báo cáo vi phạm, gợi ý sản phẩm, gợi ý tìm kiếm, theo dõi lượt xem."""
from decimal import Decimal

from flask import flash, jsonify, redirect, render_template, request, session, url_for

from . import commerce, reviews, util
from .ctx import ctx

REPORT_REASONS = ["Hàng giả / nhái", "Sai mô tả", "Lừa đảo", "Nội dung không phù hợp", "Hàng cấm / vi phạm pháp luật", "Khác"]
RECENT_MAX = 12


# ---------------------------------------------------------------- theo dõi lượt xem & đã xem gần đây
def track_product_view(cur, product_id, seller_user_id):
    recent = [x for x in session.get("recent", []) if x != product_id]
    session["recent"] = ([product_id] + recent)[:RECENT_MAX]
    viewer = session.get("user", {}).get("id") if session.get("user", {}).get("role") == "user" else None
    counted = session.get("viewed", [])
    if product_id in counted or (viewer and viewer == seller_user_id):
        return
    cur.execute("""INSERT INTO product_views (product_id, view_date, views) VALUES (%s, CURDATE(), 1)
                   ON DUPLICATE KEY UPDATE views=views+1""", (product_id,))
    session["viewed"] = (counted + [product_id])[-40:]


def _products_by_ids(cur, ids):
    if not ids:
        return []
    marks = ",".join(["%s"] * len(ids))
    cur.execute(f"""SELECT p.product_id, p.product_name, p.image_url, MIN(v.price) AS min_price
                    FROM products p JOIN product_vari v ON v.product_id=p.product_id
                    WHERE p.product_id IN ({marks}) AND p.approval_status='Da duyet'
                    GROUP BY p.product_id, p.product_name, p.image_url""", ids)
    by_id = {r["product_id"]: r for r in cur.fetchall()}
    return [by_id[i] for i in ids if i in by_id]


SOLD_SQL = """(SELECT COALESCE(SUM(od.quantity),0) FROM order_details od
               JOIN product_vari vv ON vv.vari_id=od.vari_id
               JOIN orders oo ON oo.order_id=od.order_id AND oo.status<>'Da huy'
               WHERE vv.product_id=p.product_id)"""


# ---------------------------------------------------------------- dữ liệu mở rộng cho các trang
def home_extras(cur, user_id=None):
    from . import coin_center
    out = {"flash_sale": None, "recent_products": [], "recommended": [], "coin_cfg": coin_center.get_settings(cur)}
    cur.execute("""
        SELECT ev.event_id, ev.title, ev.end_at, p.product_id, p.product_name, p.image_url,
               ep.discount_percent, ep.flash_stock, ep.flash_sold, MIN(v.price) AS orig
        FROM events ev
        JOIN event_products ep ON ep.event_id=ev.event_id
        JOIN products p ON p.product_id=ep.product_id AND p.approval_status='Da duyet'
        JOIN product_vari v ON v.product_id=p.product_id
        WHERE ev.is_flash=1 AND ev.status='Published' AND NOW() BETWEEN ev.start_at AND ev.end_at
        GROUP BY ev.event_id, ev.title, ev.end_at, p.product_id, p.product_name, p.image_url,
                 ep.discount_percent, ep.flash_stock, ep.flash_sold
        ORDER BY ev.end_at, ep.discount_percent DESC LIMIT 24""")
    rows = cur.fetchall()
    if rows:
        first = rows[0]["event_id"]
        items = []
        for r in rows:
            if r["event_id"] != first:
                continue
            stock, sold = r["flash_stock"], r["flash_sold"] or 0
            r["sale_price"] = (Decimal(r["orig"]) * (100 - Decimal(r["discount_percent"])) / 100).quantize(Decimal("1"))
            r["sold_out"] = stock is not None and sold >= stock
            r["percent_sold"] = min(100, int(sold * 100 / stock)) if stock else None
            items.append(r)
        out["flash_sale"] = {"title": rows[0]["title"], "end_at": rows[0]["end_at"], "items": items[:8]}

    out["recent_products"] = _products_by_ids(cur, session.get("recent", []))
    exclude = [p["product_id"] for p in out["recent_products"]]
    cats = set()
    if out["recent_products"]:
        marks = ",".join(["%s"] * len(exclude))
        cur.execute(f"SELECT DISTINCT category_id FROM products WHERE product_id IN ({marks})", exclude)
        cats |= {r["category_id"] for r in cur.fetchall()}
    if user_id:
        cur.execute("""SELECT p.category_id, p.product_id, MAX(o.order_id) AS last_order FROM orders o
                       JOIN order_details od ON od.order_id=o.order_id
                       JOIN product_vari v ON v.vari_id=od.vari_id JOIN products p ON p.product_id=v.product_id
                       WHERE o.user_id=%s GROUP BY p.category_id, p.product_id
                       ORDER BY last_order DESC LIMIT 30""", (user_id,))
        for r in cur.fetchall():
            cats.add(r["category_id"])
            exclude.append(r["product_id"])
    where = "p.approval_status='Da duyet'"
    params = []
    if cats:
        where += f" AND p.category_id IN ({','.join(['%s'] * len(cats))})"
        params += list(cats)
    if exclude:
        where += f" AND p.product_id NOT IN ({','.join(['%s'] * len(exclude))})"
        params += exclude
    cur.execute(f"""SELECT p.product_id, p.product_name, p.image_url, MIN(v.price) AS min_price, {SOLD_SQL} AS sold
                    FROM products p JOIN product_vari v ON v.product_id=p.product_id
                    WHERE {where} GROUP BY p.product_id, p.product_name, p.image_url
                    ORDER BY sold DESC, p.product_id DESC LIMIT 8""", params)
    out["recommended"] = cur.fetchall()
    out["recommended_title"] = "Gợi ý dành cho bạn" if cats else "Bán chạy nhất"
    if not out["recommended"] and cats:  # không còn sản phẩm cùng danh mục -> hiện bán chạy nhất
        cur.execute(f"""SELECT p.product_id, p.product_name, p.image_url, MIN(v.price) AS min_price, {SOLD_SQL} AS sold
                        FROM products p JOIN product_vari v ON v.product_id=p.product_id
                        WHERE p.approval_status='Da duyet'
                        GROUP BY p.product_id, p.product_name, p.image_url
                        ORDER BY sold DESC, p.product_id DESC LIMIT 8""")
        out["recommended"] = cur.fetchall()
        out["recommended_title"] = "Bán chạy nhất"
    return out


def product_extras(cur, product_id, product, star=None, user_id=None):
    revs, stats = reviews.product_reviews(cur, product_id, star)
    # Khách mua sản phẩm này cũng mua
    cur.execute("""
        SELECT p.product_id, p.product_name, p.image_url, MIN(v.price) AS min_price, COUNT(DISTINCT od1.order_id) AS score
        FROM order_details od1
        JOIN product_vari v1 ON v1.vari_id=od1.vari_id
        JOIN orders o ON o.order_id=od1.order_id AND o.status<>'Da huy'
        JOIN order_details od2 ON od2.order_id=od1.order_id AND od2.order_detail_id<>od1.order_detail_id
        JOIN product_vari v2 ON v2.vari_id=od2.vari_id
        JOIN products p ON p.product_id=v2.product_id AND p.approval_status='Da duyet'
        JOIN product_vari v ON v.product_id=p.product_id
        WHERE v1.product_id=%s AND p.product_id<>%s
        GROUP BY p.product_id, p.product_name, p.image_url ORDER BY score DESC LIMIT 6""", (product_id, product_id))
    also = cur.fetchall()
    if len(also) < 4:
        skip = [product_id] + [a["product_id"] for a in also]
        cur.execute(f"""SELECT p.product_id, p.product_name, p.image_url, MIN(v.price) AS min_price, {SOLD_SQL} AS sold
                        FROM products p JOIN product_vari v ON v.product_id=p.product_id
                        WHERE p.approval_status='Da duyet' AND p.category_id=%s
                          AND p.product_id NOT IN ({','.join(['%s'] * len(skip))})
                        GROUP BY p.product_id, p.product_name, p.image_url
                        ORDER BY sold DESC LIMIT %s""", [product["category_id"]] + skip + [6 - len(also)])
        also += cur.fetchall()

    cur.execute("""SELECT ev.end_at, ep.flash_stock, ep.flash_sold, ep.discount_percent
                   FROM event_products ep JOIN events ev ON ev.event_id=ep.event_id
                   WHERE ep.product_id=%s AND ev.is_flash=1 AND ev.status='Published'
                     AND NOW() BETWEEN ev.start_at AND ev.end_at
                   ORDER BY ep.discount_percent DESC LIMIT 1""", (product_id,))
    flash_info = cur.fetchone()
    if flash_info and flash_info["flash_stock"] is not None:
        flash_info["left"] = max(0, flash_info["flash_stock"] - (flash_info["flash_sold"] or 0))
        flash_info["percent_sold"] = min(100, int((flash_info["flash_sold"] or 0) * 100 / flash_info["flash_stock"])) \
            if flash_info["flash_stock"] else 0
        if flash_info["left"] <= 0:
            flash_info = None

    deals = [d for d in commerce.active_deals(cur, product["seller_id"]) if product_id in d["product_ids"]]
    followers, following = shop_follow_state(cur, product["seller_id"], user_id)
    return {"reviews": revs, "review_stats": stats, "review_filter": star or "", "also_bought": also,
            "flash_info": flash_info, "bundle_deals": deals, "followers": followers, "is_following": following}


def shop_follow_state(cur, seller_id, user_id=None):
    cur.execute("SELECT COUNT(*) AS n FROM shop_follows WHERE seller_id=%s", (seller_id,))
    count = int(cur.fetchone()["n"])
    following = False
    if user_id:
        cur.execute("SELECT 1 FROM shop_follows WHERE seller_id=%s AND user_id=%s", (seller_id, user_id))
        following = cur.fetchone() is not None
    return count, following


def notify_followers(cur, seller_id, title, message, url=None):
    cur.execute("""INSERT INTO notifications (user_id, title, message, target_url)
                   SELECT user_id, %s, %s, %s FROM shop_follows WHERE seller_id=%s""",
                (title[:160], message[:500], url, seller_id))


def _like(q):
    return "%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


def register(app):
    # ------------------------------------------------------------ theo dõi shop
    @app.route("/shop/<int:seller_id>/follow", methods=["POST"])
    @ctx.customer_required
    def shop_follow(seller_id):
        uid = session["user"]["id"]
        with ctx.db() as (conn, cur):
            cur.execute("SELECT user_id FROM sellers WHERE seller_id=%s AND approved_at IS NOT NULL", (seller_id,))
            shop = cur.fetchone()
            if not shop:
                flash("Gian hàng không tồn tại.", "warning")
                return redirect(url_for("index"))
            if shop["user_id"] == uid:
                flash("Bạn không thể theo dõi shop của chính mình.", "info")
            else:
                cur.execute("SELECT 1 FROM shop_follows WHERE user_id=%s AND seller_id=%s", (uid, seller_id))
                if cur.fetchone():
                    cur.execute("DELETE FROM shop_follows WHERE user_id=%s AND seller_id=%s", (uid, seller_id))
                    flash("Đã bỏ theo dõi shop.", "info")
                else:
                    cur.execute("INSERT INTO shop_follows (user_id, seller_id) VALUES (%s,%s)", (uid, seller_id))
                    flash("Đã theo dõi shop. Bạn sẽ nhận thông báo khi shop có sản phẩm/voucher mới.", "success")
        return redirect(request.referrer or url_for("shop_profile", seller_id=seller_id))

    @app.route("/following")
    @ctx.customer_required
    def following_page():
        uid = session["user"]["id"]
        with ctx.db() as (conn, cur):
            cur.execute("""SELECT s.seller_id, s.shop_name, f.created_at,
                           (SELECT COUNT(*) FROM shop_follows f2 WHERE f2.seller_id=s.seller_id) AS followers,
                           (SELECT COUNT(*) FROM products p WHERE p.seller_id=s.seller_id
                               AND p.approval_status='Da duyet') AS product_count
                           FROM shop_follows f JOIN sellers s ON s.seller_id=f.seller_id
                           WHERE f.user_id=%s ORDER BY f.created_at DESC""", (uid,))
            shops = cur.fetchall()
        return render_template("following.html", shops=shops)

    # ------------------------------------------------------------ báo cáo vi phạm
    @app.route("/report", methods=["POST"])
    @ctx.customer_required
    def submit_report():
        uid = session["user"]["id"]
        target_type = request.form.get("target_type")
        target_id = ctx.to_int(request.form.get("target_id"))
        reason = request.form.get("reason", "")
        detail = request.form.get("detail", "").strip()[:1000]
        if target_type not in ("product", "shop") or not target_id or reason not in REPORT_REASONS:
            flash("Dữ liệu báo cáo không hợp lệ.", "danger")
        elif util.rate_limited(("report", uid), 5, 600):
            flash("Bạn gửi báo cáo quá nhanh. Vui lòng thử lại sau.", "warning")
        else:
            with ctx.db() as (conn, cur):
                if target_type == "product":
                    cur.execute("SELECT 1 FROM products WHERE product_id=%s", (target_id,))
                else:
                    cur.execute("SELECT 1 FROM sellers WHERE seller_id=%s", (target_id,))
                if not cur.fetchone():
                    flash("Đối tượng báo cáo không tồn tại.", "warning")
                else:
                    cur.execute("""INSERT IGNORE INTO reports (reporter_id, target_type, target_id, reason, detail)
                                   VALUES (%s,%s,%s,%s,%s)""", (uid, target_type, target_id, reason, detail))
                    flash("Đã gửi báo cáo. Báo cáo sẽ được xem xét sớm." if cur.rowcount == 1
                          else "Bạn đã báo cáo nội dung này rồi.", "success" if cur.rowcount == 1 else "info")
        return redirect(request.referrer or url_for("index"))

    # ------------------------------------------------------------ gợi ý tìm kiếm
    @app.route("/api/search/suggest")
    def search_suggest():
        if util.rate_limited(("suggest", request.remote_addr or "?"), 120, 60):
            return jsonify(items=[])
        q = request.args.get("q", "").strip()[:60]
        items = []
        with ctx.db() as (conn, cur):
            if not q:
                cur.execute(f"""SELECT p.product_id, p.product_name FROM products p
                                WHERE p.approval_status='Da duyet' ORDER BY {SOLD_SQL} DESC, p.product_id DESC LIMIT 6""")
                items = [{"type": "hot", "label": r["product_name"],
                          "url": url_for("index", kw=r["product_name"])} for r in cur.fetchall()]
            else:
                like = _like(q)
                cur.execute("""SELECT product_id, product_name FROM products
                               WHERE approval_status='Da duyet' AND product_name LIKE %s
                               ORDER BY product_name LIMIT 6""", (like,))
                items += [{"type": "product", "label": r["product_name"],
                           "url": url_for("product_detail", product_id=r["product_id"])} for r in cur.fetchall()]
                cur.execute("SELECT categories_id, categories_name FROM categories WHERE categories_name LIKE %s LIMIT 3", (like,))
                items += [{"type": "category", "label": r["categories_name"],
                           "url": url_for("index", cat=r["categories_id"])} for r in cur.fetchall()]
                cur.execute("""SELECT seller_id, shop_name FROM sellers
                               WHERE approved_at IS NOT NULL AND shop_name LIKE %s LIMIT 3""", (like,))
                items += [{"type": "shop", "label": r["shop_name"],
                           "url": url_for("shop_profile", seller_id=r["seller_id"])} for r in cur.fetchall()]
        return jsonify(items=items)
