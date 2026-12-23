"""Tạo bảng/cột bổ sung (an toàn khi chạy lại) cho các chức năng mở rộng."""

TABLES = [
    """CREATE TABLE IF NOT EXISTS auth_tokens (
        token_id BIGINT AUTO_INCREMENT PRIMARY KEY,
        user_id INT NOT NULL,
        purpose VARCHAR(30) NOT NULL,
        token_hash CHAR(64) NOT NULL,
        meta VARCHAR(150) NULL,
        expires_at DATETIME NOT NULL,
        used_at DATETIME NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        UNIQUE KEY uq_auth_token_hash (token_hash),
        INDEX idx_auth_user_purpose (user_id, purpose),
        CONSTRAINT fk_auth_user FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
    ) ENGINE=InnoDB""",
    """CREATE TABLE IF NOT EXISTS user_addresses (
        address_id INT AUTO_INCREMENT PRIMARY KEY,
        user_id INT NOT NULL,
        receiver_name VARCHAR(100) NOT NULL,
        phone VARCHAR(20) NOT NULL,
        address_line VARCHAR(255) NOT NULL,
        is_default TINYINT(1) NOT NULL DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        INDEX idx_addr_user (user_id),
        CONSTRAINT fk_addr_user FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
    ) ENGINE=InnoDB""",
    """CREATE TABLE IF NOT EXISTS platform_vouchers (
        voucher_id INT AUTO_INCREMENT PRIMARY KEY,
        code VARCHAR(40) NOT NULL UNIQUE,
        title VARCHAR(150) NOT NULL,
        voucher_type VARCHAR(12) NOT NULL DEFAULT 'discount',
        discount_percent DECIMAL(5,2) NOT NULL DEFAULT 0,
        discount_amount DECIMAL(15,2) NOT NULL DEFAULT 0,
        max_discount DECIMAL(15,2) NULL,
        min_order DECIMAL(15,2) NOT NULL DEFAULT 0,
        usage_limit INT NULL,
        per_user_limit INT NOT NULL DEFAULT 1,
        start_date DATETIME NOT NULL,
        end_date DATETIME NOT NULL,
        is_active TINYINT(1) NOT NULL DEFAULT 1,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    ) ENGINE=InnoDB""",
    """CREATE TABLE IF NOT EXISTS platform_voucher_uses (
        use_id BIGINT AUTO_INCREMENT PRIMARY KEY,
        voucher_id INT NOT NULL,
        user_id INT NOT NULL,
        order_id INT NOT NULL,
        checkout_ref VARCHAR(40) NOT NULL,
        amount DECIMAL(15,2) NOT NULL DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        UNIQUE KEY uq_pvu_order (order_id),
        INDEX idx_pvu_voucher (voucher_id, user_id),
        CONSTRAINT fk_pvu_voucher FOREIGN KEY (voucher_id) REFERENCES platform_vouchers(voucher_id) ON DELETE CASCADE,
        CONSTRAINT fk_pvu_order FOREIGN KEY (order_id) REFERENCES orders(order_id) ON DELETE CASCADE
    ) ENGINE=InnoDB""",
    """CREATE TABLE IF NOT EXISTS coin_transactions (
        tx_id BIGINT AUTO_INCREMENT PRIMARY KEY,
        user_id INT NOT NULL,
        order_id INT NULL,
        tx_type VARCHAR(10) NOT NULL,
        amount INT NOT NULL,
        note VARCHAR(200) NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        UNIQUE KEY uq_coin_order_type (order_id, tx_type),
        INDEX idx_coin_user (user_id, tx_id),
        CONSTRAINT fk_coin_user FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
    ) ENGINE=InnoDB""",
    """CREATE TABLE IF NOT EXISTS order_status_history (
        history_id BIGINT AUTO_INCREMENT PRIMARY KEY,
        order_id INT NOT NULL,
        status VARCHAR(30) NOT NULL,
        note VARCHAR(255) NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        INDEX idx_osh_order (order_id, history_id),
        CONSTRAINT fk_osh_order FOREIGN KEY (order_id) REFERENCES orders(order_id) ON DELETE CASCADE
    ) ENGINE=InnoDB""",
    """CREATE TABLE IF NOT EXISTS review_images (
        image_id BIGINT AUTO_INCREMENT PRIMARY KEY,
        review_id INT NOT NULL,
        image_url VARCHAR(255) NOT NULL,
        INDEX idx_ri_review (review_id),
        CONSTRAINT fk_ri_review FOREIGN KEY (review_id) REFERENCES product_review(review_id) ON DELETE CASCADE
    ) ENGINE=InnoDB""",
    """CREATE TABLE IF NOT EXISTS shop_follows (
        user_id INT NOT NULL,
        seller_id INT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        PRIMARY KEY (user_id, seller_id),
        INDEX idx_follow_seller (seller_id),
        CONSTRAINT fk_follow_user FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
        CONSTRAINT fk_follow_seller FOREIGN KEY (seller_id) REFERENCES sellers(seller_id) ON DELETE CASCADE
    ) ENGINE=InnoDB""",
    """CREATE TABLE IF NOT EXISTS product_views (
        product_id INT NOT NULL,
        view_date DATE NOT NULL,
        views INT NOT NULL DEFAULT 0,
        PRIMARY KEY (product_id, view_date),
        CONSTRAINT fk_pview_product FOREIGN KEY (product_id) REFERENCES products(product_id) ON DELETE CASCADE
    ) ENGINE=InnoDB""",
    """CREATE TABLE IF NOT EXISTS seller_quick_replies (
        reply_id INT AUTO_INCREMENT PRIMARY KEY,
        seller_id INT NOT NULL,
        reply_text VARCHAR(300) NOT NULL,
        CONSTRAINT fk_qr_seller FOREIGN KEY (seller_id) REFERENCES sellers(seller_id) ON DELETE CASCADE
    ) ENGINE=InnoDB""",
    """CREATE TABLE IF NOT EXISTS bundle_deals (
        deal_id INT AUTO_INCREMENT PRIMARY KEY,
        seller_id INT NOT NULL,
        title VARCHAR(150) NOT NULL,
        min_qty INT NOT NULL,
        discount_percent DECIMAL(5,2) NOT NULL,
        start_date DATETIME NOT NULL,
        end_date DATETIME NOT NULL,
        is_active TINYINT(1) NOT NULL DEFAULT 1,
        CONSTRAINT fk_bundle_seller FOREIGN KEY (seller_id) REFERENCES sellers(seller_id) ON DELETE CASCADE
    ) ENGINE=InnoDB""",
    """CREATE TABLE IF NOT EXISTS bundle_deal_products (
        deal_id INT NOT NULL,
        product_id INT NOT NULL,
        PRIMARY KEY (deal_id, product_id),
        CONSTRAINT fk_bdp_deal FOREIGN KEY (deal_id) REFERENCES bundle_deals(deal_id) ON DELETE CASCADE,
        CONSTRAINT fk_bdp_product FOREIGN KEY (product_id) REFERENCES products(product_id) ON DELETE CASCADE
    ) ENGINE=InnoDB""",
    """CREATE TABLE IF NOT EXISTS reports (
        report_id BIGINT AUTO_INCREMENT PRIMARY KEY,
        reporter_id INT NOT NULL,
        target_type VARCHAR(10) NOT NULL,
        target_id INT NOT NULL,
        reason VARCHAR(60) NOT NULL,
        detail VARCHAR(1000) NULL,
        status VARCHAR(12) NOT NULL DEFAULT 'Pending',
        admin_note VARCHAR(500) NULL,
        handled_by INT NULL,
        handled_at DATETIME NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        UNIQUE KEY uq_report_once (reporter_id, target_type, target_id),
        INDEX idx_report_status (status, created_at),
        CONSTRAINT fk_report_user FOREIGN KEY (reporter_id) REFERENCES users(user_id) ON DELETE CASCADE
    ) ENGINE=InnoDB""",
    """CREATE TABLE IF NOT EXISTS coin_settings (
        setting_key VARCHAR(40) PRIMARY KEY,
        setting_value VARCHAR(100) NOT NULL
    ) ENGINE=InnoDB""",
    """CREATE TABLE IF NOT EXISTS coin_claims (
        claim_id BIGINT AUTO_INCREMENT PRIMARY KEY,
        user_id INT NOT NULL,
        mission_key VARCHAR(40) NOT NULL,
        ref_key VARCHAR(60) NOT NULL,
        amount INT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        UNIQUE KEY uq_coin_claim (user_id, mission_key, ref_key),
        INDEX idx_coin_claim_day (created_at),
        CONSTRAINT fk_claim_user FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
    ) ENGINE=InnoDB""",
    """CREATE TABLE IF NOT EXISTS coin_streaks (
        streak_id INT AUTO_INCREMENT PRIMARY KEY,
        user_id INT NOT NULL,
        start_date DATE NOT NULL,
        UNIQUE KEY uq_streak_user_start (user_id, start_date),
        CONSTRAINT fk_streak_user FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
    ) ENGINE=InnoDB""",
    """CREATE TABLE IF NOT EXISTS admin_audit_log (
        log_id BIGINT AUTO_INCREMENT PRIMARY KEY,
        admin_id INT NOT NULL,
        admin_name VARCHAR(100) NOT NULL,
        endpoint VARCHAR(80) NOT NULL,
        path VARCHAR(255) NOT NULL,
        ip VARCHAR(64) NULL,
        detail VARCHAR(700) NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        INDEX idx_audit_admin (admin_id, log_id)
    ) ENGINE=InnoDB""",
    """CREATE TABLE IF NOT EXISTS shop_payouts (
        order_id INT NOT NULL,
        seller_id INT NOT NULL,
        amount DECIMAL(15,2) NOT NULL,
        admin_id INT NOT NULL,
        paid_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        PRIMARY KEY (order_id, seller_id)
    ) ENGINE=InnoDB""",
]

# (bảng, cột, định nghĩa) - thêm nếu chưa có
ALTERS = [
    "ALTER TABLE users ADD COLUMN coin_balance INT NOT NULL DEFAULT 0",
    "ALTER TABLE users ADD COLUMN email_verified_email VARCHAR(150) NULL",
    "ALTER TABLE users ADD COLUMN phone_verified_phone VARCHAR(20) NULL",
    "ALTER TABLE orders ADD COLUMN platform_discount DECIMAL(15,2) NOT NULL DEFAULT 0",
    "ALTER TABLE orders ADD COLUMN ship_discount DECIMAL(15,2) NOT NULL DEFAULT 0",
    "ALTER TABLE orders ADD COLUMN coin_used INT NOT NULL DEFAULT 0",
    "ALTER TABLE orders ADD COLUMN coin_earned INT NOT NULL DEFAULT 0",
    "ALTER TABLE orders ADD COLUMN platform_voucher_code VARCHAR(40) NULL",
    "ALTER TABLE events ADD COLUMN is_flash TINYINT(1) NOT NULL DEFAULT 0",
    "ALTER TABLE event_products ADD COLUMN flash_stock INT NULL",
    "ALTER TABLE event_products ADD COLUMN flash_sold INT NOT NULL DEFAULT 0",
    "ALTER TABLE order_details ADD COLUMN flash_event_id INT NULL",
    "ALTER TABLE product_review ADD COLUMN seller_reply TEXT NULL",
    "ALTER TABLE product_review ADD COLUMN replied_at TIMESTAMP NULL",
    "ALTER TABLE chat_messages ADD COLUMN image_url VARCHAR(255) NULL",
    "ALTER TABLE sellers ADD COLUMN payout_qr VARCHAR(255) NULL",
    "ALTER TABLE platform_settings ADD COLUMN platform_qr VARCHAR(255) NULL",
    "ALTER TABLE withdrawal_requests ADD COLUMN payout_qr VARCHAR(255) NULL",
    "ALTER TABLE payment ADD COLUMN received_amount DECIMAL(15,2) NOT NULL DEFAULT 0",
    "ALTER TABLE payment ADD COLUMN review_status VARCHAR(20) NULL",
    "ALTER TABLE payment ADD COLUMN review_note VARCHAR(255) NULL",
    "ALTER TABLE payment ADD COLUMN claim_at DATETIME NULL",
]

PERMISSIONS = [
    (6, "Quan ly khuyen mai", "Voucher san, Flash Sale"),
    (7, "Quan ly tai chinh", "Hoa hong, rut tien, hoan tien"),
    (8, "Quan ly su kien", "Su kien va banner chien dich"),
    (9, "Xu ly bao cao", "Xu ly bao cao vi pham san pham/shop"),
    (10, "Quan tri he thong", "Nhan vien, phan quyen, nhat ky thao tac"),
]


def remove_cod_credits(cur):
    cur.execute("""SELECT wt.seller_id, wt.order_detail_id, wt.amount, od.order_id,
                          COALESCE((SELECT SUM(rf.seller_amount) FROM commission_refunds rf
                              JOIN return_requests rr ON rr.return_id=rf.return_id
                              WHERE rr.order_detail_id=wt.order_detail_id), 0) AS refunded
                   FROM wallet_transactions wt
                   JOIN order_details od ON od.order_detail_id=wt.order_detail_id
                   JOIN payment pm ON pm.order_id=od.order_id AND pm.payment_method='COD'
                   WHERE wt.transaction_type='Cong doanh thu'
                     AND NOT EXISTS (SELECT 1 FROM wallet_transactions x
                         WHERE x.order_detail_id=wt.order_detail_id AND x.transaction_type='Tru COD')
                     AND NOT EXISTS (SELECT 1 FROM shop_payouts sp
                         WHERE sp.order_id=od.order_id AND sp.seller_id=wt.seller_id)""")
    for row in cur.fetchall():
        amount = row["amount"] - row["refunded"]
        cur.execute("UPDATE seller_wallet SET balance=balance-%s WHERE seller_id=%s", (amount, row["seller_id"]))
        cur.execute("""INSERT INTO wallet_transactions (seller_id, order_detail_id, transaction_type, amount, note)
                       VALUES (%s,%s,'Tru COD',%s,%s)""",
                    (row["seller_id"], row["order_detail_id"], -amount,
                     f"Đơn COD #{row['order_id']}: shop đã nhận tiền trực tiếp"))


def ensure_schema(cur):
    for ddl in TABLES:
        cur.execute(ddl)
    for ddl in ALTERS:
        try:
            cur.execute(ddl)
        except Exception:  # cột đã tồn tại
            pass
    remove_cod_credits(cur)
    for pid, name, desc in PERMISSIONS:
        cur.execute("INSERT IGNORE INTO admin_permission (permission_id, permission_name, description) VALUES (%s,%s,%s)",
                    (pid, name, desc))
    for _, pid in [(1, p[0]) for p in PERMISSIONS]:
        cur.execute("INSERT IGNORE INTO admin_role_permission (roles_id, permission_id) VALUES (1,%s)", (pid,))
    # Lịch sử trạng thái cho các đơn cũ (chạy lại không gây trùng)
    cur.execute("""INSERT INTO order_status_history (order_id, status, note, created_at)
                   SELECT o.order_id, 'Cho xac nhan', 'Đơn hàng được tạo', o.order_date FROM orders o
                   WHERE NOT EXISTS (SELECT 1 FROM order_status_history h WHERE h.order_id=o.order_id)""")
    cur.execute("""INSERT INTO order_status_history (order_id, status, note, created_at)
                   SELECT o.order_id, o.status, 'Cập nhật trước khi có nhật ký chi tiết', o.order_date FROM orders o
                   WHERE o.status<>'Cho xac nhan'
                     AND (SELECT COUNT(*) FROM order_status_history h WHERE h.order_id=o.order_id)=1""")
