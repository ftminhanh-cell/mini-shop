import json
from datetime import datetime
from flask import Blueprint, render_template, request, abort, redirect, url_for, flash, session
from database import db
from routes.helpers import create_notification

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def index():
    q = request.args.get("q", "").strip()
    cat_slug = request.args.get("category", "").strip()
    city = request.args.get("city", "").strip()
    min_price = request.args.get("min_price", "").strip()
    max_price = request.args.get("max_price", "").strip()
    min_rating = request.args.get("min_rating", "").strip()
    only_flash = request.args.get("flash", "").strip()
    sort = request.args.get("sort", "popular").strip()

    with db() as (conn, cur):
        cur.execute("SELECT * FROM categories ORDER BY id ASC")
        categories = cur.fetchall()

        cur.execute("SELECT DISTINCT city FROM shops WHERE status = 'active' ORDER BY city ASC")
        cities = [r["city"] for r in cur.fetchall()]

        # Flash sale nổi bật trang chủ
        cur.execute(
            """SELECT p.*, s.name AS shop_name, s.city AS shop_city
               FROM products p
               JOIN shops s ON p.shop_id = s.id
               WHERE p.status = 'active' AND s.status = 'active'
                 AND p.is_flash_sale = 1 AND p.flash_sale_price IS NOT NULL
                 AND (p.flash_sale_end IS NULL OR p.flash_sale_end > NOW())
               ORDER BY p.flash_sale_sold DESC
               LIMIT 6"""
        )
        flash_products = cur.fetchall()

        # Truy vấn danh sách sản phẩm với bộ lọc đa điều kiện
        sql = """
            SELECT p.*, s.name AS shop_name, s.city AS shop_city, c.name AS category_name,
                   COALESCE(p.flash_sale_price, p.base_price) AS effective_price
            FROM products p
            JOIN shops s ON p.shop_id = s.id
            JOIN categories c ON p.category_id = c.id
            WHERE p.status = 'active' AND s.status = 'active'
        """
        params = []

        if q:
            sql += " AND (p.name LIKE %s OR p.description LIKE %s OR s.name LIKE %s)"
            like_q = f"%{q}%"
            params.extend([like_q, like_q, like_q])
        if cat_slug:
            sql += " AND c.slug = %s"
            params.append(cat_slug)
        if city:
            sql += " AND s.city = %s"
            params.append(city)
        if min_price.isdigit():
            sql += " AND COALESCE(p.flash_sale_price, p.base_price) >= %s"
            params.append(int(min_price))
        if max_price.isdigit():
            sql += " AND COALESCE(p.flash_sale_price, p.base_price) <= %s"
            params.append(int(max_price))
        if min_rating:
            try:
                sql += " AND p.rating_avg >= %s"
                params.append(float(min_rating))
            except ValueError:
                pass
        if only_flash == "1":
            sql += " AND p.is_flash_sale = 1"

        order_map = {
            "popular": "p.sold_count DESC, p.id DESC",
            "newest": "p.created_at DESC, p.id DESC",
            "price_asc": "effective_price ASC",
            "price_desc": "effective_price DESC",
            "rating": "p.rating_avg DESC, p.rating_count DESC",
        }
        sql += " ORDER BY " + order_map.get(sort, "p.sold_count DESC")

        cur.execute(sql, params)
        products = cur.fetchall()

        # Voucher nổi bật trên sàn
        cur.execute(
            """SELECT v.*, s.name AS shop_name
               FROM vouchers v
               LEFT JOIN shops s ON v.shop_id = s.id
               WHERE v.is_active = 1 AND v.valid_until > NOW() AND v.used_count < v.usage_limit
               ORDER BY v.shop_id IS NULL DESC, v.id DESC
               LIMIT 4"""
        )
        featured_vouchers = cur.fetchall()

        saved_voucher_ids = set()
        if session.get("user_id"):
            cur.execute("SELECT voucher_id FROM user_vouchers WHERE user_id = %s", (session["user_id"],))
            saved_voucher_ids = {r["voucher_id"] for r in cur.fetchall()}

    flash_deadline = None
    if flash_products and flash_products[0].get("flash_sale_end"):
        flash_deadline = flash_products[0]["flash_sale_end"].strftime("%Y-%m-%dT%H:%M:%S")

    return render_template(
        "index.html",
        categories=categories,
        cities=cities,
        flash_products=flash_products,
        flash_deadline=flash_deadline,
        products=products,
        featured_vouchers=featured_vouchers,
        saved_voucher_ids=saved_voucher_ids,
        filters={
            "q": q,
            "category": cat_slug,
            "city": city,
            "min_price": min_price,
            "max_price": max_price,
            "min_rating": min_rating,
            "flash": only_flash,
            "sort": sort,
        },
    )


@main_bp.route("/product/<int:product_id>")
def product_detail(product_id):
    star_filter = request.args.get("star", "").strip()
    has_image = request.args.get("has_image", "").strip()

    with db() as (conn, cur):
        cur.execute(
            """SELECT p.*, s.name AS shop_name, s.slug AS shop_slug, s.city AS shop_city,
                      s.rating_avg AS shop_rating, s.response_rate AS shop_response,
                      s.owner_id AS shop_owner_id, c.name AS category_name, c.slug AS category_slug
               FROM products p
               JOIN shops s ON p.shop_id = s.id
               JOIN categories c ON p.category_id = c.id
               WHERE p.id = %s""",
            (product_id,),
        )
        product = cur.fetchone()
        if not product:
            abort(404)

        cur.execute("SELECT COUNT(*) AS cnt FROM products WHERE shop_id = %s AND status = 'active'", (product["shop_id"],))
        shop_product_count = cur.fetchone()["cnt"]

        cur.execute("SELECT * FROM product_variants WHERE product_id = %s ORDER BY id ASC", (product_id,))
        variants = cur.fetchall()

        # Gallery images
        gallery = [product["image_url"]]
        if product.get("gallery_json"):
            try:
                parsed = json.loads(product["gallery_json"])
                for img in parsed:
                    if img and img not in gallery:
                        gallery.append(img)
            except Exception:
                pass

        # Voucher của Shop
        cur.execute(
            """SELECT * FROM vouchers
               WHERE shop_id = %s AND is_active = 1 AND valid_until > NOW() AND used_count < usage_limit""",
            (product["shop_id"],),
        )
        shop_vouchers = cur.fetchall()

        # Đánh giá sản phẩm có lọc theo sao / có hình ảnh
        rev_sql = """
            SELECT r.*, u.full_name AS user_name, u.avatar_color
            FROM reviews r
            JOIN users u ON r.user_id = u.id
            WHERE r.product_id = %s
        """
        rev_params = [product_id]
        if star_filter.isdigit() and 1 <= int(star_filter) <= 5:
            rev_sql += " AND r.rating = %s"
            rev_params.append(int(star_filter))
        if has_image == "1":
            rev_sql += " AND r.image_url IS NOT NULL AND r.image_url != ''"
        rev_sql += " ORDER BY r.created_at DESC"

        cur.execute(rev_sql, rev_params)
        reviews = cur.fetchall()

        # Sản phẩm tương tự
        cur.execute(
            """SELECT p.*, s.name AS shop_name, s.city AS shop_city
               FROM products p
               JOIN shops s ON p.shop_id = s.id
               WHERE p.category_id = %s AND p.id != %s AND p.status = 'active' AND s.status = 'active'
               LIMIT 4""",
            (product["category_id"], product_id),
        )
        related_products = cur.fetchall()

    return render_template(
        "product_detail.html",
        product=product,
        variants=variants,
        gallery=gallery,
        shop_product_count=shop_product_count,
        shop_vouchers=shop_vouchers,
        reviews=reviews,
        related_products=related_products,
        star_filter=star_filter,
        has_image=has_image,
    )


@main_bp.route("/shop/<slug>")
def shop_detail(slug):
    sort = request.args.get("sort", "popular")
    with db() as (conn, cur):
        cur.execute("SELECT * FROM shops WHERE slug = %s", (slug,))
        shop = cur.fetchone()
        if not shop:
            abort(404)

        order_clause = {
            "popular": "sold_count DESC",
            "newest": "created_at DESC",
            "price_asc": "COALESCE(flash_sale_price, base_price) ASC",
            "price_desc": "COALESCE(flash_sale_price, base_price) DESC",
        }.get(sort, "sold_count DESC")

        cur.execute(
            f"SELECT * FROM products WHERE shop_id = %s AND status = 'active' ORDER BY {order_clause}",
            (shop["id"],),
        )
        products = cur.fetchall()

        cur.execute(
            """SELECT * FROM vouchers
               WHERE shop_id = %s AND is_active = 1 AND valid_until > NOW() AND used_count < usage_limit""",
            (shop["id"],),
        )
        vouchers = cur.fetchall()

        saved_ids = set()
        if session.get("user_id"):
            cur.execute("SELECT voucher_id FROM user_vouchers WHERE user_id = %s", (session["user_id"],))
            saved_ids = {r["voucher_id"] for r in cur.fetchall()}

    return render_template(
        "shop_detail.html",
        shop=shop,
        products=products,
        vouchers=vouchers,
        saved_ids=saved_ids,
        sort=sort,
    )


@main_bp.route("/events")
def events():
    with db() as (conn, cur):
        cur.execute(
            """SELECT p.*, s.name AS shop_name, s.city AS shop_city
               FROM products p
               JOIN shops s ON p.shop_id = s.id
               WHERE p.status = 'active' AND s.status = 'active' AND p.is_flash_sale = 1
               ORDER BY p.flash_sale_sold DESC"""
        )
        flash_products = cur.fetchall()

        cur.execute(
            """SELECT v.*, s.name AS shop_name
               FROM vouchers v
               LEFT JOIN shops s ON v.shop_id = s.id
               WHERE v.is_active = 1 AND v.valid_until > NOW() AND v.used_count < v.usage_limit
               ORDER BY v.shop_id IS NULL DESC, v.id DESC"""
        )
        all_vouchers = cur.fetchall()

        saved_ids = set()
        if session.get("user_id"):
            cur.execute("SELECT voucher_id FROM user_vouchers WHERE user_id = %s", (session["user_id"],))
            saved_ids = {r["voucher_id"] for r in cur.fetchall()}

    flash_deadline = None
    if flash_products and flash_products[0].get("flash_sale_end"):
        flash_deadline = flash_products[0]["flash_sale_end"].strftime("%Y-%m-%dT%H:%M:%S")

    return render_template(
        "events.html",
        flash_products=flash_products,
        flash_deadline=flash_deadline,
        all_vouchers=all_vouchers,
        saved_ids=saved_ids,
    )


@main_bp.route("/vouchers/save/<int:voucher_id>", methods=["POST"])
def save_voucher(voucher_id):
    uid = session.get("user_id")
    if not uid:
        flash("Vui lòng đăng nhập để lưu Voucher vào ví!", "warning")
        return redirect(url_for("auth.login", next=request.referrer or "/events"))

    with db() as (conn, cur):
        cur.execute("SELECT * FROM vouchers WHERE id = %s AND is_active = 1", (voucher_id,))
        v = cur.fetchone()
        if not v:
            flash("Mã giảm giá không tồn tại.", "danger")
        else:
            cur.execute(
                "INSERT IGNORE INTO user_vouchers (user_id, voucher_id) VALUES (%s, %s)",
                (uid, voucher_id),
            )
            flash(f"Đã lưu mã {v['code']} vào Ví Voucher của bạn!", "success")

    return redirect(request.referrer or url_for("main.events"))
