"""Admin: phân quyền nhân viên, nhật ký thao tác, voucher sàn, xử lý báo cáo, xuất Excel."""
import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from flask import flash, redirect, render_template, request, send_file, session, url_for
from werkzeug.security import generate_password_hash

from . import coin_center, exports, util
from .ctx import ctx

# endpoint -> permission_id (endpoint không có trong bảng: mọi admin đều dùng được)
ENDPOINT_PERMS = {
    "admin_toggle_user": 1,
    "admin_confirm_payment": 4,
    "admin_payment_issue": 4,
    "admin_payment_claims_api": 4,
    "admin_platform_qr": 7,
    "admin_pay_shop_order": 7,
    "approve_seller": 2, "reject_seller": 2,
    "approve_product": 3, "reject_product": 3,
    "admin_add_category": 5, "admin_delete_category": 5, "admin_add_brand": 5, "admin_delete_brand": 5,
    "admin_update_commission": 7, "admin_category_commission": 7, "admin_seller_commission": 7,
    "admin_product_commission": 7, "admin_process_withdrawal": 7, "admin_refund_return": 7,
    "admin_events": 8, "admin_event_create": 8, "admin_event_edit": 8, "admin_event_nomination_review": 8,
    "admin_event_status": 8, "admin_event_delete": 8,
    "admin_tools": 6,  # tab cụ thể kiểm tra thêm bên dưới
    "admin_voucher_create": 6, "admin_voucher_action": 6, "admin_coin_settings": 6, "admin_coin_grant": 6,
    "admin_report_action": 9,
    "admin_staff_create": 10, "admin_staff_status": 10, "admin_staff_role": 10,
    "admin_role_create": 10, "admin_role_permissions": 10,
    "admin_export_revenue": 7,
}
TAB_PERMS = {"vouchers": 6, "coins": 6, "reports": 9, "staff": 10, "audit": 10}
SENSITIVE = {"password", "password2", "new_password", "_csrf"}
USERNAME_RE = re.compile(r"^[A-Za-z0-9_.]{3,30}$")


def admin_has_permission(permission_id):
    """True nếu admin đăng nhập còn hoạt động và có quyền (vai trò 1 = toàn quyền)."""
    u = session.get("user") or {}
    if u.get("role") != "admin":
        return False
    with ctx.db() as (conn, cur):
        cur.execute("SELECT roles_id, status FROM admin_user WHERE admin_id=%s", (u["id"],))
        a = cur.fetchone()
        if not a or a["status"] != "Hoat dong":
            return False
        if a["roles_id"] == 1:
            return True
        cur.execute("SELECT 1 FROM admin_role_permission WHERE roles_id=%s AND permission_id=%s",
                    (a["roles_id"], permission_id))
        return cur.fetchone() is not None


def admin_can(endpoint):
    need = ENDPOINT_PERMS.get(endpoint)
    return True if need is None else admin_has_permission(need)


def register(app):
    # ------------------------------------------------------------ nhật ký thao tác
    @app.after_request
    def audit_admin_actions(resp):
        try:
            u = session.get("user") or {}
            if (u.get("role") == "admin" and request.method == "POST" and request.endpoint
                    and request.path.startswith("/admin") and resp.status_code < 400):
                detail = ", ".join(f"{k}={str(v)[:60]}" for k, v in request.form.items()
                                   if k not in SENSITIVE)[:700]
                with ctx.db() as (conn, cur):
                    cur.execute("""INSERT INTO admin_audit_log (admin_id, admin_name, endpoint, path, ip, detail)
                                   VALUES (%s,%s,%s,%s,%s,%s)""",
                                (u["id"], u.get("name", "")[:100], request.endpoint[:80], request.path[:255],
                                 (request.remote_addr or "")[:64], detail or None))
        except Exception as exc:  # noqa: BLE001 - ghi log không được làm hỏng phản hồi
            print(f"[audit] {exc}")
        return resp

    # ------------------------------------------------------------ trang công cụ admin
    @app.route("/admin/tools")
    @ctx.admin_required
    def admin_tools():
        tab = request.args.get("tab", "vouchers")
        if tab not in TAB_PERMS:
            tab = "vouchers"
        if not admin_has_permission(TAB_PERMS[tab]):
            flash("Bạn không có quyền truy cập mục này.", "danger")
            return redirect(url_for("admin_panel"))
        data = {}
        with ctx.db() as (conn, cur):
            if tab == "vouchers":
                cur.execute("""SELECT v.*, (NOW() BETWEEN v.start_date AND v.end_date) AS running,
                               (SELECT COUNT(DISTINCT u.checkout_ref) FROM platform_voucher_uses u
                                  JOIN orders o ON o.order_id=u.order_id
                                  WHERE u.voucher_id=v.voucher_id AND o.status<>'Da huy') AS used
                               FROM platform_vouchers v ORDER BY v.voucher_id DESC""")
                data["vouchers"] = cur.fetchall()
                cur.execute("""SELECT COALESCE(SUM(platform_discount),0) AS voucher, COALESCE(SUM(ship_discount),0) AS ship,
                                      COALESCE(SUM(coin_used),0) AS coin, COALESCE(SUM(coin_earned),0) AS earned
                               FROM orders WHERE status='Da giao'""")
                data["promo_cost"] = cur.fetchone()
            elif tab == "coins":
                data.update(coin_center.admin_overview(cur))
            elif tab == "reports":
                cur.execute("""SELECT r.*, u.full_name AS reporter,
                               CASE WHEN r.target_type='product'
                                    THEN (SELECT product_name FROM products WHERE product_id=r.target_id)
                                    ELSE (SELECT shop_name FROM sellers WHERE seller_id=r.target_id) END AS target_name
                               FROM reports r JOIN users u ON u.user_id=r.reporter_id
                               ORDER BY (r.status='Pending') DESC, r.report_id DESC LIMIT 100""")
                data["reports"] = cur.fetchall()
            elif tab == "staff":
                cur.execute("""SELECT a.admin_id, a.user_admin, a.full_name, a.email, a.phone, a.status, a.roles_id, r.roles_name
                               FROM admin_user a JOIN admin_roles r ON r.roles_id=a.roles_id ORDER BY a.admin_id""")
                data["staff"] = cur.fetchall()
                cur.execute("SELECT * FROM admin_roles ORDER BY roles_id")
                data["roles"] = cur.fetchall()
                cur.execute("SELECT * FROM admin_permission ORDER BY permission_id")
                data["permissions"] = cur.fetchall()
                cur.execute("SELECT roles_id, permission_id FROM admin_role_permission")
                data["role_perms"] = {(r["roles_id"], r["permission_id"]) for r in cur.fetchall()}
            elif tab == "audit":
                admin_id = request.args.get("admin", type=int)
                if admin_id:
                    cur.execute("SELECT * FROM admin_audit_log WHERE admin_id=%s ORDER BY log_id DESC LIMIT 200", (admin_id,))
                else:
                    cur.execute("SELECT * FROM admin_audit_log ORDER BY log_id DESC LIMIT 200")
                data["logs"] = cur.fetchall()
                cur.execute("SELECT admin_id, full_name FROM admin_user ORDER BY full_name")
                data["admins"] = cur.fetchall()
                data["admin_filter"] = admin_id
        return render_template("admin_tools.html", tab=tab, **data)

    # ------------------------------------------------------------ voucher sàn
    @app.route("/admin/tools/vouchers/create", methods=["POST"])
    @ctx.admin_required
    def admin_voucher_create():
        try:
            code = re.sub(r"[^A-Z0-9_-]", "", request.form.get("code", "").upper())[:40]
            title = request.form.get("title", "").strip()[:150]
            vtype = request.form.get("voucher_type", "discount")
            pct = Decimal(request.form.get("discount_percent") or "0")
            amount = Decimal(request.form.get("discount_amount") or "0")
            max_d = request.form.get("max_discount", "").strip()
            max_discount = Decimal(max_d) if max_d else None
            min_order = Decimal(request.form.get("min_order") or "0")
            limit = request.form.get("usage_limit", "").strip()
            usage_limit = int(limit) if limit else None
            per_user = int(request.form.get("per_user_limit") or "1")
            start = datetime.strptime(request.form.get("start_date", ""), "%Y-%m-%dT%H:%M")
            end = datetime.strptime(request.form.get("end_date", ""), "%Y-%m-%dT%H:%M")
            if len(code) < 4 or not title:
                raise ValueError("Mã voucher tối thiểu 4 ký tự (A-Z, 0-9) và phải có tên.")
            if vtype not in ("discount", "freeship"):
                raise ValueError("Loại voucher không hợp lệ.")
            if vtype == "discount" and not ((Decimal(0) < pct <= Decimal(100)) or amount > 0):
                raise ValueError("Voucher giảm giá cần % giảm (1-100) hoặc số tiền giảm.")
            if min(pct, amount, min_order) < 0 or per_user < 1 or (usage_limit is not None and usage_limit < 1):
                raise ValueError("Giá trị không được âm; lượt dùng tối thiểu là 1.")
            if end <= start:
                raise ValueError("Thời gian kết thúc phải sau thời gian bắt đầu.")
            with ctx.db() as (conn, cur):
                cur.execute("""INSERT INTO platform_vouchers (code, title, voucher_type, discount_percent, discount_amount,
                               max_discount, min_order, usage_limit, per_user_limit, start_date, end_date)
                               VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                            (code, title, vtype, pct if vtype == "discount" else 0, amount, max_discount,
                             min_order, usage_limit, per_user, start, end))
            flash(f"Đã tạo voucher sàn {code}.", "success")
        except (InvalidOperation, ValueError) as err:
            flash(str(err) if isinstance(err, ValueError) and "time data" not in str(err)
                  else "Dữ liệu voucher không hợp lệ.", "danger")
        except ctx.dberr.IntegrityError:
            flash("Mã voucher đã tồn tại.", "danger")
        return redirect(url_for("admin_tools", tab="vouchers"))

    @app.route("/admin/tools/vouchers/<int:voucher_id>/<action>", methods=["POST"])
    @ctx.admin_required
    def admin_voucher_action(voucher_id, action):
        with ctx.db() as (conn, cur):
            if action == "toggle":
                cur.execute("UPDATE platform_vouchers SET is_active=1-is_active WHERE voucher_id=%s", (voucher_id,))
            elif action == "delete":
                cur.execute("SELECT COUNT(*) AS n FROM platform_voucher_uses WHERE voucher_id=%s", (voucher_id,))
                if cur.fetchone()["n"]:
                    flash("Voucher đã được sử dụng nên không thể xóa. Hãy tắt voucher thay vì xóa.", "warning")
                else:
                    cur.execute("DELETE FROM platform_vouchers WHERE voucher_id=%s", (voucher_id,))
        return redirect(url_for("admin_tools", tab="vouchers"))

    # ------------------------------------------------------------ báo cáo vi phạm
    @app.route("/admin/tools/reports/<int:report_id>/<action>", methods=["POST"])
    @ctx.admin_required
    def admin_report_action(report_id, action):
        note = request.form.get("admin_note", "").strip()[:500]
        if action not in ("resolve", "reject", "hide"):
            flash("Thao tác không hợp lệ.", "danger")
            return redirect(url_for("admin_tools", tab="reports"))
        with ctx.db() as (conn, cur):
            cur.execute("SELECT * FROM reports WHERE report_id=%s FOR UPDATE", (report_id,))
            r = cur.fetchone()
            if not r or r["status"] != "Pending":
                flash("Báo cáo đã được xử lý.", "info")
                return redirect(url_for("admin_tools", tab="reports"))
            status = "Rejected" if action == "reject" else "Resolved"
            if action == "hide":
                if r["target_type"] != "product":
                    flash("Chỉ có thể ẩn sản phẩm.", "warning")
                    return redirect(url_for("admin_tools", tab="reports"))
                cur.execute("""SELECT s.user_id, p.product_name FROM products p JOIN sellers s ON s.seller_id=p.seller_id
                               WHERE p.product_id=%s""", (r["target_id"],))
                p = cur.fetchone()
                cur.execute("UPDATE products SET approval_status='Tu choi' WHERE product_id=%s", (r["target_id"],))
                if p:
                    ctx.notify_user(cur, p["user_id"], "Sản phẩm bị gỡ do vi phạm",
                                    f"Sản phẩm '{p['product_name']}' đã bị gỡ sau khi có báo cáo vi phạm. {note}".strip(), "/seller")
            cur.execute("""UPDATE reports SET status=%s, admin_note=%s, handled_by=%s, handled_at=NOW()
                           WHERE report_id=%s""", (status, note or None, session["user"]["id"], report_id))
            ctx.notify_user(cur, r["reporter_id"], "Báo cáo của bạn đã được xử lý",
                            "Cảm ơn bạn đã báo cáo. " + ("Chúng tôi đã xử lý nội dung vi phạm." if status == "Resolved"
                                                         else "Sau khi xem xét, chưa ghi nhận vi phạm."))
        flash("Đã xử lý báo cáo.", "success")
        return redirect(url_for("admin_tools", tab="reports"))

    # ------------------------------------------------------------ nhân viên & phân quyền
    def _active_superadmins(cur, excluding=None):
        sql = "SELECT COUNT(*) AS n FROM admin_user WHERE roles_id=1 AND status='Hoat dong'"
        params = []
        if excluding:
            sql += " AND admin_id<>%s"
            params.append(excluding)
        cur.execute(sql, params)
        return cur.fetchone()["n"]

    @app.route("/admin/tools/staff/create", methods=["POST"])
    @ctx.admin_required
    def admin_staff_create():
        f = {k: request.form.get(k, "").strip() for k in ("user_admin", "password", "full_name", "email", "phone")}
        role_id = ctx.to_int(request.form.get("roles_id"))
        if not USERNAME_RE.match(f["user_admin"]):
            flash("Tên đăng nhập 3-30 ký tự: chữ, số, dấu chấm, gạch dưới.", "danger")
        elif util.password_error(f["password"]):
            flash(util.PASSWORD_RULE, "danger")
        elif len(f["full_name"]) < 2 or not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", f["email"]):
            flash("Vui lòng nhập họ tên và email hợp lệ.", "danger")
        else:
            try:
                with ctx.db() as (conn, cur):
                    cur.execute("SELECT 1 FROM users WHERE username=%s", (f["user_admin"],))
                    if cur.fetchone():
                        raise ValueError("Tên đăng nhập đã được khách hàng sử dụng.")
                    cur.execute("SELECT 1 FROM admin_roles WHERE roles_id=%s", (role_id,))
                    if not cur.fetchone():
                        raise ValueError("Vai trò không tồn tại.")
                    cur.execute("""INSERT INTO admin_user (user_admin, password_hash, full_name, phone, email, roles_id)
                                   VALUES (%s,%s,%s,%s,%s,%s)""",
                                (f["user_admin"], generate_password_hash(f["password"]), f["full_name"],
                                 f["phone"] or None, f["email"], role_id))
                flash("Đã tạo tài khoản nhân viên.", "success")
            except ValueError as err:
                flash(str(err), "danger")
            except ctx.dberr.IntegrityError:
                flash("Tên đăng nhập hoặc email đã tồn tại.", "danger")
        return redirect(url_for("admin_tools", tab="staff"))

    @app.route("/admin/tools/staff/<int:admin_id>/status", methods=["POST"])
    @ctx.admin_required
    def admin_staff_status(admin_id):
        if admin_id == session["user"]["id"]:
            flash("Bạn không thể tự khóa tài khoản của mình.", "warning")
            return redirect(url_for("admin_tools", tab="staff"))
        with ctx.db() as (conn, cur):
            cur.execute("SELECT roles_id, status FROM admin_user WHERE admin_id=%s FOR UPDATE", (admin_id,))
            a = cur.fetchone()
            if a:
                if a["status"] == "Hoat dong" and a["roles_id"] == 1 and _active_superadmins(cur, admin_id) == 0:
                    flash("Phải còn ít nhất một quản trị viên toàn quyền đang hoạt động.", "warning")
                else:
                    cur.execute("UPDATE admin_user SET status=%s WHERE admin_id=%s",
                                ("Khoa" if a["status"] == "Hoat dong" else "Hoat dong", admin_id))
                    flash("Đã cập nhật trạng thái tài khoản.", "success")
        return redirect(url_for("admin_tools", tab="staff"))

    @app.route("/admin/tools/staff/<int:admin_id>/role", methods=["POST"])
    @ctx.admin_required
    def admin_staff_role(admin_id):
        role_id = ctx.to_int(request.form.get("roles_id"))
        if admin_id == session["user"]["id"]:
            flash("Bạn không thể tự đổi vai trò của mình.", "warning")
            return redirect(url_for("admin_tools", tab="staff"))
        with ctx.db() as (conn, cur):
            cur.execute("SELECT 1 FROM admin_roles WHERE roles_id=%s", (role_id,))
            ok_role = cur.fetchone()
            cur.execute("SELECT roles_id FROM admin_user WHERE admin_id=%s FOR UPDATE", (admin_id,))
            a = cur.fetchone()
            if not ok_role or not a:
                flash("Dữ liệu không hợp lệ.", "danger")
            elif a["roles_id"] == 1 and role_id != 1 and _active_superadmins(cur, admin_id) == 0:
                flash("Phải còn ít nhất một quản trị viên toàn quyền.", "warning")
            else:
                cur.execute("UPDATE admin_user SET roles_id=%s WHERE admin_id=%s", (role_id, admin_id))
                flash("Đã đổi vai trò.", "success")
        return redirect(url_for("admin_tools", tab="staff"))

    @app.route("/admin/tools/roles/create", methods=["POST"])
    @ctx.admin_required
    def admin_role_create():
        name = request.form.get("roles_name", "").strip()[:100]
        if len(name) < 2:
            flash("Vui lòng nhập tên vai trò.", "warning")
        else:
            try:
                with ctx.db() as (conn, cur):
                    cur.execute("INSERT INTO admin_roles (roles_name, description) VALUES (%s,%s)",
                                (name, request.form.get("description", "").strip()[:255] or None))
                flash("Đã tạo vai trò mới. Hãy tích quyền cho vai trò này.", "success")
            except ctx.dberr.IntegrityError:
                flash("Tên vai trò đã tồn tại.", "danger")
        return redirect(url_for("admin_tools", tab="staff"))

    @app.route("/admin/tools/roles/<int:role_id>/permissions", methods=["POST"])
    @ctx.admin_required
    def admin_role_permissions(role_id):
        if role_id == 1:
            flash("Vai trò quản trị viên luôn có toàn quyền.", "info")
            return redirect(url_for("admin_tools", tab="staff"))
        wanted = {ctx.to_int(x) for x in request.form.getlist("permission_id")} - {None}
        with ctx.db() as (conn, cur):
            cur.execute("SELECT permission_id FROM admin_permission")
            valid = {r["permission_id"] for r in cur.fetchall()}
            cur.execute("DELETE FROM admin_role_permission WHERE roles_id=%s", (role_id,))
            for pid in wanted & valid:
                cur.execute("INSERT INTO admin_role_permission (roles_id, permission_id) VALUES (%s,%s)", (role_id, pid))
        flash("Đã cập nhật quyền của vai trò.", "success")
        return redirect(url_for("admin_tools", tab="staff"))

    # ------------------------------------------------------------ xuất Excel doanh thu toàn sàn
    @app.route("/admin/export/revenue.xlsx")
    @ctx.admin_required
    def admin_export_revenue():
        key, start, buckets, fmt, labels = ctx.revenue_buckets(request.args.get("range", "30"))
        sel, grp = ctx.bucket_sql(key)
        with ctx.db() as (conn, cur):
            cur.execute(f"""SELECT {sel}, COALESCE(SUM(od.subtotal),0) AS revenue,
                                   COALESCE(SUM(od.commission_amount),0) AS commission, COUNT(DISTINCT o.order_id) AS orders
                            FROM orders o JOIN order_details od ON od.order_id=o.order_id
                            WHERE o.status='Da giao' AND o.order_date>=%s GROUP BY {grp}""", (start,))
            rows = cur.fetchall()
            cur.execute("""SELECT o.order_id, o.order_date, u.full_name, o.total_amount, o.discount_amount,
                                  o.platform_discount + o.ship_discount + o.coin_used AS platform_cost, o.final_amount
                           FROM orders o JOIN users u ON u.user_id=o.user_id
                           WHERE o.status='Da giao' AND o.order_date>=%s ORDER BY o.order_id DESC""", (start,))
            detail = [[r["order_id"], r["order_date"].strftime("%d/%m/%Y %H:%M"), r["full_name"], float(r["total_amount"]),
                       float(r["discount_amount"]), float(r["platform_cost"]), float(r["final_amount"])]
                      for r in cur.fetchall()]
        buf = exports.build_revenue_workbook(
            "Báo cáo doanh thu toàn sàn", labels, ctx.fill_series(rows, buckets, "revenue"),
            ctx.fill_series(rows, buckets, "commission"), [int(x) for x in ctx.fill_series(rows, buckets, "orders")],
            "Hoa hồng sàn", ["Mã đơn", "Ngày đặt", "Khách hàng", "Tiền hàng (đ)", "Giảm giá shop (đ)",
                             "Sàn tài trợ (đ)", "Khách trả (đ)"], detail)
        return send_file(buf, as_attachment=True, download_name=f"doanh-thu-san-{key}-{date.today().isoformat()}.xlsx",
                         mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
