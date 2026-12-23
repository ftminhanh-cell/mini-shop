"""Công cụ nâng cao cho người bán: thống kê, combo, đánh giá, tin nhắn nhanh, đăng hàng loạt, in phiếu, xuất Excel."""
import csv
import io
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation

from flask import (flash, g, jsonify, redirect, render_template, request, send_file, session, url_for, Response)

from . import exports
from .ctx import ctx

MAX_BULK_ROWS = 500
MAX_QUICK_REPLIES = 20


def _analytics(cur, seller_id, days):
    since = date.today() - timedelta(days=days - 1)
    cur.execute("""
        SELECT p.product_id, p.product_name,
          (SELECT COALESCE(SUM(pv.views),0) FROM product_views pv
             WHERE pv.product_id=p.product_id AND pv.view_date>=%s) AS views,
          (SELECT COUNT(DISTINCT o.order_id) FROM order_details od
             JOIN product_vari v ON v.vari_id=od.vari_id JOIN orders o ON o.order_id=od.order_id
             WHERE v.product_id=p.product_id AND o.status<>'Da huy' AND o.order_date>=%s) AS orders,
          (SELECT COALESCE(SUM(od.quantity),0) FROM order_details od
             JOIN product_vari v ON v.vari_id=od.vari_id JOIN orders o ON o.order_id=od.order_id
             WHERE v.product_id=p.product_id AND o.status<>'Da huy' AND o.order_date>=%s) AS units,
          (SELECT COALESCE(SUM(od.subtotal),0) FROM order_details od
             JOIN product_vari v ON v.vari_id=od.vari_id JOIN orders o ON o.order_id=od.order_id
             WHERE v.product_id=p.product_id AND o.status='Da giao' AND o.order_date>=%s) AS revenue,
          (SELECT COALESCE(SUM(v.quantity),0) FROM product_vari v WHERE v.product_id=p.product_id) AS stock
        FROM products p WHERE p.seller_id=%s AND p.approval_status='Da duyet'
        ORDER BY views DESC, p.product_id DESC""", (since, since, since, since, seller_id))
    rows = cur.fetchall()
    for r in rows:
        r["views"], r["orders"] = int(r["views"]), int(r["orders"])
        r["conversion"] = round(r["orders"] * 100 / r["views"], 1) if r["views"] else None
    return rows


def register(app):
    # ------------------------------------------------------------ trang công cụ
    @app.route("/seller/tools")
    @ctx.seller_required
    def seller_tools():
        sid = g.seller["seller_id"]
        tab = request.args.get("tab", "analytics")
        days = request.args.get("days", 30, type=int)
        days = days if days in (7, 30, 90) else 30
        with ctx.db() as (conn, cur):
            stats = _analytics(cur, sid, days)
            cur.execute("""SELECT d.*, (SELECT GROUP_CONCAT(p.product_name SEPARATOR ', ') FROM bundle_deal_products bp
                                        JOIN products p ON p.product_id=bp.product_id WHERE bp.deal_id=d.deal_id) AS product_names,
                           (NOW() BETWEEN d.start_date AND d.end_date) AS running
                           FROM bundle_deals d WHERE d.seller_id=%s ORDER BY d.deal_id DESC""", (sid,))
            deals = cur.fetchall()
            cur.execute("""SELECT product_id, product_name FROM products WHERE seller_id=%s
                           AND approval_status='Da duyet' ORDER BY product_name""", (sid,))
            products = cur.fetchall()
            cur.execute("SELECT * FROM seller_quick_replies WHERE seller_id=%s ORDER BY reply_id", (sid,))
            replies = cur.fetchall()
            cur.execute("""SELECT r.review_id, r.rating, r.comment, r.created_at, r.seller_reply, p.product_name, u.full_name
                           FROM product_review r JOIN order_details od ON od.order_detail_id=r.order_detail_id
                           JOIN product_vari v ON v.vari_id=od.vari_id JOIN products p ON p.product_id=v.product_id
                           JOIN users u ON u.user_id=r.user_id WHERE p.seller_id=%s
                           ORDER BY (r.seller_reply IS NULL) DESC, r.created_at DESC LIMIT 50""", (sid,))
            seller_reviews = cur.fetchall()
            cur.execute("SELECT categories_name FROM categories ORDER BY categories_name")
            category_names = [r["categories_name"] for r in cur.fetchall()]
        slow = [s for s in stats if s["orders"] == 0 and (s["stock"] or 0) > 0]
        return render_template("seller_tools.html", tab=tab, days=days, stats=stats, slow=slow, deals=deals,
                               products=products, replies=replies, seller_reviews=seller_reviews,
                               category_names=category_names, max_rows=MAX_BULK_ROWS)

    # ------------------------------------------------------------ combo mua kèm
    @app.route("/seller/bundles/create", methods=["POST"])
    @ctx.seller_required
    def seller_bundle_create():
        sid = g.seller["seller_id"]
        try:
            title = request.form.get("title", "").strip()
            min_qty = ctx.to_int(request.form.get("min_qty"))
            pct = Decimal(request.form.get("discount_percent", "0"))
            start = datetime.strptime(request.form.get("start_date", ""), "%Y-%m-%dT%H:%M")
            end = datetime.strptime(request.form.get("end_date", ""), "%Y-%m-%dT%H:%M")
            pids = {ctx.to_int(x) for x in request.form.getlist("product_ids")} - {None}
            if not title or len(title) > 150:
                raise ValueError("Vui lòng nhập tên chương trình combo.")
            if not min_qty or min_qty < 2 or min_qty > 20:
                raise ValueError("Số lượng tối thiểu của combo từ 2 đến 20.")
            if not (Decimal(1) <= pct <= Decimal(50)):
                raise ValueError("Mức giảm combo từ 1% đến 50%.")
            if end <= start:
                raise ValueError("Thời gian kết thúc phải sau thời gian bắt đầu.")
            if len(pids) < 1:
                raise ValueError("Hãy chọn ít nhất một sản phẩm cho combo.")
            with ctx.db() as (conn, cur):
                marks = ",".join(["%s"] * len(pids))
                cur.execute(f"SELECT product_id FROM products WHERE seller_id=%s AND approval_status='Da duyet' "
                            f"AND product_id IN ({marks})", [sid] + list(pids))
                valid = {r["product_id"] for r in cur.fetchall()}
                if valid != pids:
                    raise ValueError("Có sản phẩm không thuộc shop hoặc chưa được duyệt.")
                cur.execute("""INSERT INTO bundle_deals (seller_id, title, min_qty, discount_percent, start_date, end_date)
                               VALUES (%s,%s,%s,%s,%s,%s)""", (sid, title, min_qty, pct, start, end))
                did = cur.lastrowid
                for pid in valid:
                    cur.execute("INSERT INTO bundle_deal_products (deal_id, product_id) VALUES (%s,%s)", (did, pid))
            flash("Đã tạo chương trình combo.", "success")
        except InvalidOperation:
            flash("Mức giảm không hợp lệ.", "danger")
        except ValueError as err:
            flash(str(err) or "Dữ liệu combo không hợp lệ.", "danger")
        return redirect(url_for("seller_tools", tab="bundles"))

    @app.route("/seller/bundles/<int:deal_id>/<action>", methods=["POST"])
    @ctx.seller_required
    def seller_bundle_action(deal_id, action):
        with ctx.db() as (conn, cur):
            cur.execute("SELECT is_active FROM bundle_deals WHERE deal_id=%s AND seller_id=%s", (deal_id, g.seller["seller_id"]))
            d = cur.fetchone()
            if d and action == "toggle":
                cur.execute("UPDATE bundle_deals SET is_active=%s WHERE deal_id=%s", (0 if d["is_active"] else 1, deal_id))
            elif d and action == "delete":
                cur.execute("DELETE FROM bundle_deals WHERE deal_id=%s", (deal_id,))
        return redirect(url_for("seller_tools", tab="bundles"))

    # ------------------------------------------------------------ tin nhắn nhanh
    @app.route("/seller/quick-replies/add", methods=["POST"])
    @ctx.seller_required
    def seller_reply_add():
        text = request.form.get("reply_text", "").strip()[:300]
        sid = g.seller["seller_id"]
        if len(text) < 2:
            flash("Nội dung tin nhắn nhanh quá ngắn.", "warning")
        else:
            with ctx.db() as (conn, cur):
                cur.execute("SELECT COUNT(*) AS n FROM seller_quick_replies WHERE seller_id=%s", (sid,))
                if cur.fetchone()["n"] >= MAX_QUICK_REPLIES:
                    flash(f"Tối đa {MAX_QUICK_REPLIES} tin nhắn nhanh.", "warning")
                else:
                    cur.execute("INSERT INTO seller_quick_replies (seller_id, reply_text) VALUES (%s,%s)", (sid, text))
                    flash("Đã thêm tin nhắn nhanh.", "success")
        return redirect(url_for("seller_tools", tab="replies"))

    @app.route("/seller/quick-replies/<int:reply_id>/delete", methods=["POST"])
    @ctx.seller_required
    def seller_reply_delete(reply_id):
        with ctx.db() as (conn, cur):
            cur.execute("DELETE FROM seller_quick_replies WHERE reply_id=%s AND seller_id=%s", (reply_id, g.seller["seller_id"]))
        return redirect(url_for("seller_tools", tab="replies"))

    @app.route("/api/chat/quick_replies")
    def chat_quick_replies():
        u = session.get("user")
        if not u or u.get("role") != "user":
            return jsonify(ok=False, replies=[]), 401
        with ctx.db() as (conn, cur):
            cur.execute("""SELECT q.reply_text FROM seller_quick_replies q JOIN sellers s ON s.seller_id=q.seller_id
                           WHERE s.user_id=%s ORDER BY q.reply_id""", (u["id"],))
            return jsonify(ok=True, replies=[r["reply_text"] for r in cur.fetchall()])

    # ------------------------------------------------------------ đăng sản phẩm hàng loạt (CSV)
    @app.route("/seller/products/bulk/template.csv")
    @ctx.seller_required
    def seller_bulk_template():
        out = io.StringIO()
        w = csv.writer(out)
        w.writerow(["product_name", "category", "brand", "description", "sku", "size", "color", "price", "quantity"])
        w.writerow(["Áo thun basic", "Thời trang", "", "Áo cotton 100%", "AT-001-M-DEN", "M", "Đen", "99000", "50"])
        w.writerow(["Áo thun basic", "Thời trang", "", "Áo cotton 100%", "AT-001-L-DEN", "L", "Đen", "99000", "30"])
        return Response("\ufeff" + out.getvalue(), mimetype="text/csv",
                        headers={"Content-Disposition": "attachment; filename=mau-dang-hang-loat.csv"})

    @app.route("/seller/products/bulk", methods=["POST"])
    @ctx.seller_required
    def seller_bulk_upload():
        sid = g.seller["seller_id"]
        f = request.files.get("file")
        if not f or not f.filename.lower().endswith(".csv"):
            flash("Vui lòng chọn file .csv (lưu từ Excel: Save As → CSV UTF-8).", "warning")
            return redirect(url_for("seller_tools", tab="bulk"))
        raw = f.read(1024 * 1024 + 1)
        if len(raw) > 1024 * 1024:
            flash("File quá lớn (tối đa 1MB).", "danger")
            return redirect(url_for("seller_tools", tab="bulk"))
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            flash("File phải được lưu ở định dạng CSV UTF-8.", "danger")
            return redirect(url_for("seller_tools", tab="bulk"))
        reader = csv.DictReader(io.StringIO(text))
        need = {"product_name", "category", "sku", "price", "quantity"}
        if not reader.fieldnames or not need <= {(h or "").strip() for h in reader.fieldnames}:
            flash("File thiếu cột bắt buộc: " + ", ".join(sorted(need)) + ". Hãy tải file mẫu.", "danger")
            return redirect(url_for("seller_tools", tab="bulk"))
        rows = []
        for i, r in enumerate(reader, 2):
            if i - 1 > MAX_BULK_ROWS:
                flash(f"Chỉ xử lý tối đa {MAX_BULK_ROWS} dòng mỗi lần.", "warning")
                break
            rows.append((i, {(k or "").strip(): (v or "").strip() for k, v in r.items()}))

        errors, groups = [], {}
        for line, r in rows:
            if not r.get("product_name"):
                errors.append(f"Dòng {line}: thiếu tên sản phẩm")
                continue
            groups.setdefault(r["product_name"], []).append((line, r))
        created_p = created_v = 0
        with ctx.db() as (conn, cur):
            cur.execute("SELECT categories_id, categories_name FROM categories")
            cats = {c["categories_name"].lower(): c["categories_id"] for c in cur.fetchall()}
            cur.execute("SELECT brand_id, brand_name FROM brands")
            brands = {b["brand_name"].lower(): b["brand_id"] for b in cur.fetchall()}
            seen_sku = set()
            for name, lines in groups.items():
                problems, variants = [], []
                cat_id = cats.get(lines[0][1].get("category", "").lower())
                if not cat_id:
                    problems.append(f"danh mục '{lines[0][1].get('category')}' không tồn tại")
                for line, r in lines:
                    sku = r.get("sku", "")
                    try:
                        price = Decimal(r.get("price", ""))
                        qty = int(r.get("quantity", ""))
                        if price < 0 or qty < 0 or not sku or len(sku) > 100:
                            raise ValueError
                    except (InvalidOperation, ValueError):
                        problems.append(f"dòng {line}: giá/số lượng/SKU không hợp lệ")
                        continue
                    if sku in seen_sku:
                        problems.append(f"dòng {line}: SKU '{sku}' bị trùng trong file")
                        continue
                    cur.execute("SELECT 1 FROM product_vari WHERE sku=%s", (sku,))
                    if cur.fetchone():
                        problems.append(f"dòng {line}: SKU '{sku}' đã tồn tại")
                        continue
                    seen_sku.add(sku)
                    variants.append((sku, r.get("size") or None, r.get("color") or None, price, qty))
                if problems or not variants:
                    errors.append(f"'{name}': " + "; ".join(problems or ["không có biến thể hợp lệ"]))
                    continue
                first = lines[0][1]
                try:
                    cur.execute("""INSERT INTO products (category_id, seller_id, brand_id, product_name, description, approval_status)
                                   VALUES (%s,%s,%s,%s,%s,'Cho duyet')""",
                                (cat_id, sid, brands.get(first.get("brand", "").lower()), name[:255], first.get("description", "")))
                    pid = cur.lastrowid
                    for v in variants:
                        cur.execute("""INSERT INTO product_vari (product_id, sku, size, color, price, quantity)
                                       VALUES (%s,%s,%s,%s,%s,%s)""", (pid,) + v)
                    created_p += 1
                    created_v += len(variants)
                except ctx.dberr.Error as err:
                    errors.append(f"'{name}': lỗi cơ sở dữ liệu ({err})")
        if created_p:
            flash(f"Đã tạo {created_p} sản phẩm ({created_v} biến thể), đang chờ duyệt.", "success")
        for e in errors[:8]:
            flash(e, "warning")
        if len(errors) > 8:
            flash(f"... và {len(errors) - 8} lỗi khác.", "warning")
        if not created_p and not errors:
            flash("File không có dữ liệu.", "warning")
        return redirect(url_for("seller_tools", tab="bulk"))

    # ------------------------------------------------------------ in phiếu giao hàng
    @app.route("/seller/order/<int:order_id>/label")
    @ctx.seller_required
    def seller_order_label(order_id):
        sid = g.seller["seller_id"]
        with ctx.db() as (conn, cur):
            cur.execute("""SELECT o.*, u.full_name, u.phone FROM orders o JOIN users u ON u.user_id=o.user_id
                           WHERE o.order_id=%s AND EXISTS (
                             SELECT 1 FROM order_details od JOIN product_vari v ON v.vari_id=od.vari_id
                             JOIN products p ON p.product_id=v.product_id
                             WHERE od.order_id=o.order_id AND p.seller_id=%s)""", (order_id, sid))
            order = cur.fetchone()
            if not order:
                flash("Không tìm thấy đơn hàng của shop bạn.", "warning")
                return redirect(url_for("seller_channel"))
            cur.execute("""SELECT od.quantity, v.sku, v.size, v.color, p.product_name FROM order_details od
                           JOIN product_vari v ON v.vari_id=od.vari_id JOIN products p ON p.product_id=v.product_id
                           WHERE od.order_id=%s AND p.seller_id=%s""", (order_id, sid))
            items = cur.fetchall()
            cur.execute("""SELECT p.payment_method, p.payment_status, sh.tracking_code, sm.provider_name
                           FROM payment p LEFT JOIN shipment sh ON sh.order_id=p.order_id
                           LEFT JOIN shipping_method sm ON sm.shipping_method_id=sh.shipping_method_id
                           WHERE p.order_id=%s""", (order_id,))
            pay = cur.fetchone() or {}
            cur.execute("SELECT shop_name, address AS shop_address FROM sellers WHERE seller_id=%s", (sid,))
            shop = cur.fetchone()
        cod = order["final_amount"] if pay.get("payment_method") == "COD" and pay.get("payment_status") != "Da thanh toan" else 0
        return render_template("label.html", order=order, items=items, pay=pay, shop=shop, cod=cod)

    # ------------------------------------------------------------ xuất Excel doanh thu
    @app.route("/seller/export/revenue.xlsx")
    @ctx.seller_required
    def seller_export_revenue():
        key, start, buckets, fmt, labels = ctx.revenue_buckets(request.args.get("range", "30"))
        sel, grp = ctx.bucket_sql(key)
        sid = g.seller["seller_id"]
        with ctx.db() as (conn, cur):
            cur.execute(f"""SELECT {sel}, COALESCE(SUM(od.subtotal),0) AS revenue,
                                   COALESCE(SUM(od.seller_amount),0) AS net, COUNT(DISTINCT o.order_id) AS orders
                            FROM orders o JOIN order_details od ON od.order_id=o.order_id
                            JOIN product_vari v ON v.vari_id=od.vari_id JOIN products p ON p.product_id=v.product_id
                            WHERE p.seller_id=%s AND o.status='Da giao' AND o.order_date>=%s GROUP BY {grp}""", (sid, start))
            rows = cur.fetchall()
            cur.execute("""SELECT o.order_id, o.order_date, u.full_name, SUM(od.subtotal) AS revenue,
                                  SUM(od.commission_amount) AS commission, SUM(od.seller_amount) AS net
                           FROM orders o JOIN order_details od ON od.order_id=o.order_id
                           JOIN product_vari v ON v.vari_id=od.vari_id JOIN products p ON p.product_id=v.product_id
                           JOIN users u ON u.user_id=o.user_id
                           WHERE p.seller_id=%s AND o.status='Da giao' AND o.order_date>=%s
                           GROUP BY o.order_id, o.order_date, u.full_name ORDER BY o.order_id DESC""", (sid, start))
            detail = [[r["order_id"], r["order_date"].strftime("%d/%m/%Y %H:%M"), r["full_name"],
                       float(r["revenue"]), float(r["commission"]), float(r["net"])] for r in cur.fetchall()]
        revenue = ctx.fill_series(rows, buckets, "revenue")
        net = ctx.fill_series(rows, buckets, "net")
        orders = [int(x) for x in ctx.fill_series(rows, buckets, "orders")]
        buf = exports.build_revenue_workbook(
            f"Báo cáo doanh thu - {g.seller['shop_name']}", labels, revenue, net, orders, "Thực nhận sau hoa hồng",
            ["Mã đơn", "Ngày đặt", "Khách hàng", "Doanh thu (đ)", "Hoa hồng (đ)", "Thực nhận (đ)"], detail)
        return send_file(buf, as_attachment=True, download_name=f"doanh-thu-{key}-{date.today().isoformat()}.xlsx",
                         mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
