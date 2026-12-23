"""Đánh giá: ảnh đính kèm, lọc theo sao, phản hồi của shop."""
from flask import flash, g, redirect, request, url_for

from .ctx import ctx

MAX_REVIEW_IMAGES = 3


def save_review_images(cur, review_id, files):
    """Lưu tối đa 3 ảnh cho đánh giá. Lỗi ảnh -> xóa ảnh đã lưu rồi ném ValueError."""
    saved = []
    try:
        for f in [x for x in files if x and x.filename][:MAX_REVIEW_IMAGES]:
            name = ctx.validate_and_save_image(f)
            if name:
                saved.append(name)
                cur.execute("INSERT INTO review_images (review_id, image_url) VALUES (%s,%s)", (review_id, name))
    except ValueError:
        for name in saved:
            ctx.remove_upload(name)
        raise


def product_reviews(cur, product_id, star=None):
    """Trả (danh_sách_đánh_giá, thống_kê). star: 1-5 hoặc 'img' (chỉ đánh giá có ảnh)."""
    where, params = "v.product_id=%s", [product_id]
    if star in ("1", "2", "3", "4", "5"):
        where += " AND r.rating=%s"
        params.append(int(star))
    elif star == "img":
        where += " AND EXISTS (SELECT 1 FROM review_images ri WHERE ri.review_id=r.review_id)"
    cur.execute(f"""
        SELECT r.review_id, r.rating, r.comment, u.full_name, r.created_at, r.seller_reply, r.replied_at
        FROM product_review r
        JOIN order_details od ON od.order_detail_id=r.order_detail_id
        JOIN product_vari v ON v.vari_id=od.vari_id
        JOIN users u ON u.user_id=r.user_id
        WHERE {where} ORDER BY r.created_at DESC, r.review_id DESC LIMIT 100""", params)
    reviews = cur.fetchall()
    if reviews:
        marks = ",".join(["%s"] * len(reviews))
        cur.execute(f"SELECT review_id, image_url FROM review_images WHERE review_id IN ({marks}) ORDER BY image_id",
                    [r["review_id"] for r in reviews])
        imgs = {}
        for row in cur.fetchall():
            imgs.setdefault(row["review_id"], []).append(row["image_url"])
        for r in reviews:
            r["images"] = imgs.get(r["review_id"], [])

    cur.execute("""SELECT r.rating, COUNT(*) AS n FROM product_review r
                   JOIN order_details od ON od.order_detail_id=r.order_detail_id
                   JOIN product_vari v ON v.vari_id=od.vari_id
                   WHERE v.product_id=%s GROUP BY r.rating""", (product_id,))
    counts = {i: 0 for i in range(1, 6)}
    for row in cur.fetchall():
        counts[int(row["rating"])] = int(row["n"])
    cur.execute("""SELECT COUNT(DISTINCT r.review_id) AS n FROM product_review r
                   JOIN review_images ri ON ri.review_id=r.review_id
                   JOIN order_details od ON od.order_detail_id=r.order_detail_id
                   JOIN product_vari v ON v.vari_id=od.vari_id WHERE v.product_id=%s""", (product_id,))
    stats = {"counts": counts, "total": sum(counts.values()), "with_images": int(cur.fetchone()["n"])}
    return reviews, stats


def register(app):
    @app.route("/seller/review/<int:review_id>/reply", methods=["POST"])
    @ctx.seller_required
    def seller_review_reply(review_id):
        text = request.form.get("reply", "").strip()[:1000]
        if len(text) < 2:
            flash("Vui lòng nhập nội dung phản hồi.", "warning")
            return redirect(url_for("seller_tools", tab="reviews"))
        with ctx.db() as (conn, cur):
            cur.execute("""SELECT r.review_id, r.user_id, p.product_id, p.product_name FROM product_review r
                           JOIN order_details od ON od.order_detail_id=r.order_detail_id
                           JOIN product_vari v ON v.vari_id=od.vari_id
                           JOIN products p ON p.product_id=v.product_id
                           WHERE r.review_id=%s AND p.seller_id=%s""", (review_id, g.seller["seller_id"]))
            r = cur.fetchone()
            if not r:
                flash("Không tìm thấy đánh giá của shop bạn.", "warning")
            else:
                cur.execute("UPDATE product_review SET seller_reply=%s, replied_at=NOW() WHERE review_id=%s",
                            (text, review_id))
                ctx.notify_user(cur, r["user_id"], "Shop đã phản hồi đánh giá của bạn",
                                f"Shop đã trả lời đánh giá về '{r['product_name']}'.",
                                f"/product/{r['product_id']}")
                flash("Đã gửi phản hồi.", "success")
        return redirect(url_for("seller_tools", tab="reviews"))
