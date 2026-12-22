import json
from contextlib import contextmanager
from datetime import datetime, timedelta
import mysql.connector
from werkzeug.security import generate_password_hash
from config import DB_CONFIG


@contextmanager
def db():
    """Context manager cung cấp kết nối và cursor dictionary cho MySQL."""
    conn = mysql.connector.connect(**DB_CONFIG)
    cur = conn.cursor(dictionary=True)
    try:
        yield conn, cur
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()
        conn.close()


SCHEMA_STATEMENTS = [
    """
    CREATE TABLE IF NOT EXISTS users (
        id INT AUTO_INCREMENT PRIMARY KEY,
        full_name VARCHAR(120) NOT NULL,
        email VARCHAR(150) NOT NULL UNIQUE,
        phone VARCHAR(25) DEFAULT '',
        password_hash VARCHAR(255) NOT NULL,
        role ENUM('buyer', 'seller', 'admin') NOT NULL DEFAULT 'buyer',
        avatar_color VARCHAR(20) NOT NULL DEFAULT '#1d63dc',
        is_active TINYINT(1) NOT NULL DEFAULT 1,
        created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """,
    """
    CREATE TABLE IF NOT EXISTS shops (
        id INT AUTO_INCREMENT PRIMARY KEY,
        owner_id INT NOT NULL,
        name VARCHAR(150) NOT NULL,
        slug VARCHAR(160) NOT NULL UNIQUE,
        description TEXT,
        city VARCHAR(80) NOT NULL DEFAULT 'Hà Nội',
        address_detail VARCHAR(255) DEFAULT '',
        status ENUM('active', 'pending', 'suspended') NOT NULL DEFAULT 'active',
        rating_avg DECIMAL(3,2) NOT NULL DEFAULT 5.00,
        response_rate INT NOT NULL DEFAULT 98,
        created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
        CONSTRAINT fk_shops_owner FOREIGN KEY (owner_id) REFERENCES users(id) ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """,
    """
    CREATE TABLE IF NOT EXISTS categories (
        id INT AUTO_INCREMENT PRIMARY KEY,
        name VARCHAR(100) NOT NULL,
        slug VARCHAR(120) NOT NULL UNIQUE,
        icon VARCHAR(50) NOT NULL DEFAULT 'tag'
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """,
    """
    CREATE TABLE IF NOT EXISTS products (
        id INT AUTO_INCREMENT PRIMARY KEY,
        shop_id INT NOT NULL,
        category_id INT NOT NULL,
        name VARCHAR(220) NOT NULL,
        description TEXT,
        base_price INT NOT NULL,
        original_price INT NOT NULL,
        image_url VARCHAR(255) NOT NULL,
        gallery_json TEXT,
        is_flash_sale TINYINT(1) NOT NULL DEFAULT 0,
        flash_sale_price INT DEFAULT NULL,
        flash_sale_stock INT NOT NULL DEFAULT 0,
        flash_sale_sold INT NOT NULL DEFAULT 0,
        flash_sale_end DATETIME DEFAULT NULL,
        sold_count INT NOT NULL DEFAULT 0,
        rating_avg DECIMAL(3,2) NOT NULL DEFAULT 5.00,
        rating_count INT NOT NULL DEFAULT 0,
        status ENUM('active', 'hidden') NOT NULL DEFAULT 'active',
        created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
        CONSTRAINT fk_products_shop FOREIGN KEY (shop_id) REFERENCES shops(id) ON DELETE CASCADE,
        CONSTRAINT fk_products_category FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE RESTRICT
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """,
    """
    CREATE TABLE IF NOT EXISTS product_variants (
        id INT AUTO_INCREMENT PRIMARY KEY,
        product_id INT NOT NULL,
        color VARCHAR(60) NOT NULL DEFAULT 'Mặc định',
        size VARCHAR(40) NOT NULL DEFAULT 'Tiêu chuẩn',
        sku_code VARCHAR(80) DEFAULT '',
        price INT NOT NULL,
        stock INT NOT NULL DEFAULT 0,
        CONSTRAINT fk_variants_product FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """,
    """
    CREATE TABLE IF NOT EXISTS user_addresses (
        id INT AUTO_INCREMENT PRIMARY KEY,
        user_id INT NOT NULL,
        recipient_name VARCHAR(120) NOT NULL,
        phone VARCHAR(25) NOT NULL,
        city VARCHAR(80) NOT NULL,
        district VARCHAR(80) NOT NULL,
        ward VARCHAR(80) NOT NULL,
        street_address VARCHAR(255) NOT NULL,
        is_default TINYINT(1) NOT NULL DEFAULT 0,
        CONSTRAINT fk_addr_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """,
    """
    CREATE TABLE IF NOT EXISTS vouchers (
        id INT AUTO_INCREMENT PRIMARY KEY,
        shop_id INT DEFAULT NULL,
        code VARCHAR(40) NOT NULL UNIQUE,
        title VARCHAR(180) NOT NULL,
        discount_type ENUM('fixed', 'percent', 'freeship') NOT NULL DEFAULT 'fixed',
        discount_value INT NOT NULL DEFAULT 0,
        max_discount INT NOT NULL DEFAULT 0,
        min_order_value INT NOT NULL DEFAULT 0,
        usage_limit INT NOT NULL DEFAULT 100,
        used_count INT NOT NULL DEFAULT 0,
        valid_until DATETIME NOT NULL,
        is_active TINYINT(1) NOT NULL DEFAULT 1,
        CONSTRAINT fk_vouchers_shop FOREIGN KEY (shop_id) REFERENCES shops(id) ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """,
    """
    CREATE TABLE IF NOT EXISTS user_vouchers (
        id INT AUTO_INCREMENT PRIMARY KEY,
        user_id INT NOT NULL,
        voucher_id INT NOT NULL,
        is_used TINYINT(1) NOT NULL DEFAULT 0,
        saved_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
        UNIQUE KEY uq_user_voucher (user_id, voucher_id),
        CONSTRAINT fk_uv_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
        CONSTRAINT fk_uv_voucher FOREIGN KEY (voucher_id) REFERENCES vouchers(id) ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """,
    """
    CREATE TABLE IF NOT EXISTS cart_items (
        id INT AUTO_INCREMENT PRIMARY KEY,
        user_id INT NOT NULL,
        product_id INT NOT NULL,
        variant_id INT DEFAULT NULL,
        quantity INT NOT NULL DEFAULT 1,
        selected TINYINT(1) NOT NULL DEFAULT 1,
        created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
        CONSTRAINT fk_cart_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
        CONSTRAINT fk_cart_product FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE,
        CONSTRAINT fk_cart_variant FOREIGN KEY (variant_id) REFERENCES product_variants(id) ON DELETE SET NULL
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """,
    """
    CREATE TABLE IF NOT EXISTS orders (
        id INT AUTO_INCREMENT PRIMARY KEY,
        order_code VARCHAR(40) NOT NULL UNIQUE,
        order_group_code VARCHAR(40) NOT NULL,
        user_id INT NOT NULL,
        shop_id INT NOT NULL,
        recipient_name VARCHAR(120) NOT NULL,
        recipient_phone VARCHAR(25) NOT NULL,
        shipping_address VARCHAR(255) NOT NULL,
        shipping_city VARCHAR(80) NOT NULL,
        subtotal INT NOT NULL DEFAULT 0,
        shipping_fee INT NOT NULL DEFAULT 0,
        shop_voucher_code VARCHAR(40) DEFAULT NULL,
        shop_discount INT NOT NULL DEFAULT 0,
        platform_voucher_code VARCHAR(40) DEFAULT NULL,
        platform_discount INT NOT NULL DEFAULT 0,
        total_amount INT NOT NULL DEFAULT 0,
        payment_method ENUM('cod', 'vietqr') NOT NULL DEFAULT 'cod',
        payment_status ENUM('unpaid', 'paid', 'refunded') NOT NULL DEFAULT 'unpaid',
        status ENUM('pending', 'confirmed', 'shipping', 'completed', 'cancelled', 'return_requested', 'returned') NOT NULL DEFAULT 'pending',
        note VARCHAR(255) DEFAULT '',
        created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
        CONSTRAINT fk_orders_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
        CONSTRAINT fk_orders_shop FOREIGN KEY (shop_id) REFERENCES shops(id) ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """,
    """
    CREATE TABLE IF NOT EXISTS order_items (
        id INT AUTO_INCREMENT PRIMARY KEY,
        order_id INT NOT NULL,
        product_id INT NOT NULL,
        variant_id INT DEFAULT NULL,
        product_name VARCHAR(220) NOT NULL,
        variant_label VARCHAR(120) DEFAULT '',
        product_image VARCHAR(255) NOT NULL,
        unit_price INT NOT NULL,
        quantity INT NOT NULL DEFAULT 1,
        reviewed TINYINT(1) NOT NULL DEFAULT 0,
        CONSTRAINT fk_oi_order FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE,
        CONSTRAINT fk_oi_product FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """,
    """
    CREATE TABLE IF NOT EXISTS reviews (
        id INT AUTO_INCREMENT PRIMARY KEY,
        order_item_id INT NOT NULL,
        product_id INT NOT NULL,
        user_id INT NOT NULL,
        shop_id INT NOT NULL,
        rating TINYINT NOT NULL DEFAULT 5,
        comment TEXT,
        image_url VARCHAR(255) DEFAULT '',
        shop_reply TEXT DEFAULT NULL,
        replied_at DATETIME DEFAULT NULL,
        created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
        CONSTRAINT fk_rev_oi FOREIGN KEY (order_item_id) REFERENCES order_items(id) ON DELETE CASCADE,
        CONSTRAINT fk_rev_product FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE,
        CONSTRAINT fk_rev_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
        CONSTRAINT fk_rev_shop FOREIGN KEY (shop_id) REFERENCES shops(id) ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """,
    """
    CREATE TABLE IF NOT EXISTS return_requests (
        id INT AUTO_INCREMENT PRIMARY KEY,
        order_id INT NOT NULL,
        user_id INT NOT NULL,
        shop_id INT NOT NULL,
        reason VARCHAR(150) NOT NULL,
        description TEXT,
        evidence_image VARCHAR(255) DEFAULT '',
        refund_amount INT NOT NULL DEFAULT 0,
        status ENUM('pending', 'approved', 'rejected', 'admin_escalated') NOT NULL DEFAULT 'pending',
        shop_note VARCHAR(255) DEFAULT '',
        created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
        CONSTRAINT fk_ret_order FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE,
        CONSTRAINT fk_ret_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
        CONSTRAINT fk_ret_shop FOREIGN KEY (shop_id) REFERENCES shops(id) ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """,
    """
    CREATE TABLE IF NOT EXISTS chat_messages (
        id INT AUTO_INCREMENT PRIMARY KEY,
        sender_id INT NOT NULL,
        receiver_id INT NOT NULL,
        shop_id INT NOT NULL,
        product_id INT DEFAULT NULL,
        message TEXT NOT NULL,
        is_read TINYINT(1) NOT NULL DEFAULT 0,
        created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
        CONSTRAINT fk_chat_sender FOREIGN KEY (sender_id) REFERENCES users(id) ON DELETE CASCADE,
        CONSTRAINT fk_chat_receiver FOREIGN KEY (receiver_id) REFERENCES users(id) ON DELETE CASCADE,
        CONSTRAINT fk_chat_shop FOREIGN KEY (shop_id) REFERENCES shops(id) ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """,
    """
    CREATE TABLE IF NOT EXISTS notifications (
        id INT AUTO_INCREMENT PRIMARY KEY,
        user_id INT NOT NULL,
        title VARCHAR(160) NOT NULL,
        content VARCHAR(255) NOT NULL,
        link VARCHAR(200) DEFAULT '/',
        is_read TINYINT(1) NOT NULL DEFAULT 0,
        created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
        CONSTRAINT fk_notif_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """,
]


def init_db():
    """Tự động tạo Database, toàn bộ bảng và dữ liệu mẫu phong phú nếu chưa có."""
    server_cfg = {k: v for k, v in DB_CONFIG.items() if k != "database"}
    db_name = DB_CONFIG["database"]

    root_conn = mysql.connector.connect(**server_cfg)
    root_cur = root_conn.cursor()
    root_cur.execute(
        f"CREATE DATABASE IF NOT EXISTS `{db_name}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
    )
    root_conn.commit()
    root_cur.close()
    root_conn.close()

    with db() as (conn, cur):
        for stmt in SCHEMA_STATEMENTS:
            cur.execute(stmt)

        cur.execute("SELECT COUNT(*) AS cnt FROM users")
        if cur.fetchone()["cnt"] == 0:
            _seed_data(cur)


def _seed_data(cur):
    pw = generate_password_hash("123456")
    now = datetime.now()
    flash_end = (now + timedelta(hours=6)).strftime("%Y-%m-%d %H:%M:%S")
    voucher_end = (now + timedelta(days=30)).strftime("%Y-%m-%d %H:%M:%S")

    users = [
        ("Lê Minh Châu", "chau@minishop.vn", "0912345678", pw, "seller", "#1d63dc"),
        ("Trần Bảo Anh", "baoanh@minishop.vn", "0987654321", pw, "seller", "#0f766e"),
        ("Quản Trị Viên Sàn", "admin@minishop.vn", "0900000001", pw, "admin", "#4338ca"),
        ("Nguyễn Hoàng Nam", "nam@minishop.vn", "0933445566", pw, "buyer", "#0284c7"),
    ]
    cur.executemany(
        "INSERT INTO users (full_name, email, phone, password_hash, role, avatar_color) VALUES (%s, %s, %s, %s, %s, %s)",
        users,
    )

    shops = [
        (1, "Châu Boutique Official", "chau-boutique-official",
         "Chuyên thời trang tối giản, áo thun cotton 250GSM, quần jeans & phụ kiện trẻ trung.",
         "Hà Nội", "Số 88 Phố Huế, Quận Hai Bà Trưng, Hà Nội", "active", 4.92, 99),
        (2, "Tech & Lifestyle Hub", "tech-lifestyle-hub",
         "Phụ kiện công nghệ thông minh, tai nghe ANC, đồng hồ và đồ tiện ích chính hãng.",
         "TP. Hồ Chí Minh", "Số 120 Nguyễn Thị Minh Khai, Quận 3, TP.HCM", "active", 4.88, 97),
        (4, "Nam Sneaker & Streetwear", "nam-sneaker-streetwear",
         "Giày thể thao năng động, balo chống nước và mũ streetwear (Chờ Admin duyệt).",
         "Đà Nẵng", "Số 45 Lê Duẩn, Quận Hải Châu, Đà Nẵng", "pending", 5.00, 95),
    ]
    cur.executemany(
        """INSERT INTO shops (owner_id, name, slug, description, city, address_detail, status, rating_avg, response_rate)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)""",
        shops,
    )

    categories = [
        ("Thời trang Nam", "thoi-trang-nam", "shirt"),
        ("Thời trang Nữ", "thoi-trang-nu", "sparkles"),
        ("Giày dép & Balo", "giay-dep-balo", "bag"),
        ("Phụ kiện Thời trang", "phu-kien-thoi-trang", "watch"),
        ("Thiết bị Công nghệ", "thiet-bi-cong-nghe", "headphones"),
        ("Đời sống & Tiện ích", "doi-song-tien-ich", "home"),
    ]
    cur.executemany("INSERT INTO categories (name, slug, icon) VALUES (%s, %s, %s)", categories)

    products = [
        (1, 1, "Áo Thun Cotton Basic Form Rộng 250GSM",
         "Chất liệu 100% cotton co giãn 4 chiều, thấm hút mồ hôi vượt trội, cổ bo rib dày dặn không bai dão sau nhiều lần giặt.",
         149000, 220000, "/static/images/products/tee_white.svg",
         json.dumps(["/static/images/products/tee_white.svg", "/static/images/products/hoodie_gray.svg"]),
         1, 99000, 50, 38, flash_end, 420, 4.90, 2),
        (1, 1, "Quần Jeans Nam Slimfit Co Giãn Cao Cấp",
         "Vải denim dệt chéo mềm mại, tôn dáng, đường may tỉ mỉ chuẩn xuất khẩu, dễ phối cùng áo thun hoặc sơ mi.",
         329000, 450000, "/static/images/products/jeans_blue.svg",
         json.dumps(["/static/images/products/jeans_blue.svg"]),
         0, None, 0, 0, None, 215, 4.85, 1),
        (1, 2, "Váy Midi Hoa Nhí Dáng Xòe Thanh Lịch",
         "Thiết kế cổ vuông tinh tế, chất vải voan lụa hai lớp thoáng mát, phù hợp đi làm và dạo phố cuối tuần.",
         289000, 390000, "/static/images/products/dress_summer.svg",
         json.dumps(["/static/images/products/dress_summer.svg"]),
         1, 199000, 30, 21, flash_end, 184, 4.95, 1),
        (1, 1, "Áo Hoodie Nỉ Bông Unisex Street Style",
         "Nỉ bông dày ấm áp, mũ 2 lớp đứng form, túi kangaroo tiện lợi cho mùa thu đông.",
         275000, 360000, "/static/images/products/hoodie_gray.svg",
         json.dumps(["/static/images/products/hoodie_gray.svg", "/static/images/products/tee_white.svg"]),
         0, None, 0, 0, None, 310, 4.88, 0),
        (1, 4, "Mũ Lưỡi Trai Kaki Thêu Nổi 3D",
         "Form mũ chuẩn ôm đầu, khóa kim loại điều chỉnh linh hoạt, chất vải kaki cotton thoáng khí.",
         89000, 135000, "/static/images/products/cap_street.svg",
         json.dumps(["/static/images/products/cap_street.svg"]),
         0, None, 0, 0, None, 540, 4.90, 0),
        (2, 5, "Tai Nghe Bluetooth Chống Ồn Chủ Động ANC Pro",
         "Công nghệ chống ồn chủ động -38dB, pin sử dụng liên tục 30 giờ kèm hộp sạc nhanh Type-C, micro đàm thoại rõ nét.",
         490000, 790000, "/static/images/products/earbuds.svg",
         json.dumps(["/static/images/products/earbuds.svg", "/static/images/products/watch_smart.svg"]),
         1, 349000, 40, 33, flash_end, 612, 4.92, 1),
        (2, 5, "Đồng Hồ Thông Minh Màn Hình AMOLED Nghe Gọi",
         "Màn hình AMOLED 1.78 inch sắc nét, theo dõi nhịp tim SpO2 24/7, hơn 100 chế độ luyện tập và kháng nước IP68.",
         690000, 990000, "/static/images/products/watch_smart.svg",
         json.dumps(["/static/images/products/watch_smart.svg"]),
         1, 529000, 25, 17, flash_end, 290, 4.87, 0),
        (2, 3, "Balo Laptop 15.6 Inch Chống Thấm Nước Đa Ngăn",
         "Ngăn chống sốc dày bảo vệ laptop tối ưu, chất liệu vải Oxford trượt nước, tích hợp cổng sạc USB ngoài tiện lợi.",
         259000, 350000, "/static/images/products/backpack.svg",
         json.dumps(["/static/images/products/backpack.svg", "/static/images/products/bag_cross.svg"]),
         0, None, 0, 0, None, 375, 4.91, 0),
        (2, 3, "Giày Sneaker Thể Thao Đế Êm Siêu Nhẹ",
         "Đế Phylon đàn hồi giảm chấn tốt, thân vải lưới thoáng khí chống hầm bí khi vận động cả ngày.",
         389000, 520000, "/static/images/products/sneaker_run.svg",
         json.dumps(["/static/images/products/sneaker_run.svg"]),
         0, None, 0, 0, None, 198, 4.84, 0),
        (2, 6, "Bình Giữ Nhiệt Inox 316 Hiển Thị Nhiệt Độ 500ml",
         "Lõi inox 316 an toàn tuyệt đối cho sức khỏe, giữ nóng/lạnh lên đến 24 giờ, nắp cảm ứng báo nhiệt độ thông minh.",
         129000, 195000, "/static/images/products/bottle_thermos.svg",
         json.dumps(["/static/images/products/bottle_thermos.svg"]),
         0, None, 0, 0, None, 720, 4.94, 0),
        (2, 6, "Đèn Bàn Học Chống Cận Cảm Ứng 3 Chế Độ Sáng",
         "Ánh sáng chuẩn CRI > 95 không nhấp nháy bảo vệ mắt, cổ đèn xoay 360 độ linh hoạt, tích điện dùng khi mất điện.",
         179000, 250000, "/static/images/products/lamp_desk.svg",
         json.dumps(["/static/images/products/lamp_desk.svg"]),
         0, None, 0, 0, None, 410, 4.89, 0),
        (1, 3, "Túi Đeo Chéo Unisex Phong Cách Tối Giản",
         "Kích thước gọn nhẹ đựng vừa điện thoại, ví tiền, sạc dự phòng; khóa kéo YKK mượt mà bền bỉ.",
         119000, 180000, "/static/images/products/bag_cross.svg",
         json.dumps(["/static/images/products/bag_cross.svg"]),
         0, None, 0, 0, None, 480, 4.86, 0),
    ]
    cur.executemany(
        """INSERT INTO products (
            shop_id, category_id, name, description, base_price, original_price,
            image_url, gallery_json, is_flash_sale, flash_sale_price, flash_sale_stock,
            flash_sale_sold, flash_sale_end, sold_count, rating_avg, rating_count
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
        products,
    )

    variants = [
        (1, "Trắng", "M", "TEE-WHT-M", 149000, 45),
        (1, "Trắng", "L", "TEE-WHT-L", 149000, 38),
        (1, "Đen", "M", "TEE-BLK-M", 149000, 50),
        (1, "Đen", "XL", "TEE-BLK-XL", 159000, 22),
        (2, "Xanh Đậm", "30", "JNS-DK-30", 329000, 25),
        (2, "Xanh Đậm", "32", "JNS-DK-32", 329000, 30),
        (2, "Xanh Nhạt", "31", "JNS-LT-31", 339000, 18),
        (3, "Kem Hoa Nhí", "S", "DRS-CRM-S", 289000, 20),
        (3, "Kem Hoa Nhí", "M", "DRS-CRM-M", 289000, 15),
        (3, "Hồng Pastel", "M", "DRS-PNK-M", 289000, 12),
        (4, "Xám Tiêu", "L", "HD-GRY-L", 275000, 35),
        (4, "Đen", "XL", "HD-BLK-XL", 275000, 28),
        (5, "Đen", "FreeSize", "CAP-BLK", 89000, 60),
        (5, "Be", "FreeSize", "CAP-BEI", 89000, 40),
        (6, "Trắng Sứ", "Bản Chuẩn", "ANC-WHT", 490000, 40),
        (6, "Đen Nhám", "Bản Pro", "ANC-BLK", 520000, 25),
        (7, "Bạc", "Dây Silicon", "WTC-SLV", 690000, 20),
        (7, "Đen", "Dây Thép", "WTC-BLK", 740000, 15),
        (8, "Xanh Navy", "15.6 Inch", "BP-NVY", 259000, 32),
        (8, "Đen", "15.6 Inch", "BP-BLK", 259000, 40),
        (9, "Trắng Xanh", "40", "SNK-40", 389000, 14),
        (9, "Trắng Xanh", "41", "SNK-41", 389000, 18),
        (9, "Trắng Xanh", "42", "SNK-42", 389000, 12),
        (10, "Xanh Ngọc", "500ml", "BTL-GRN", 129000, 55),
        (10, "Đen", "500ml", "BTL-BLK", 129000, 45),
        (11, "Trắng", "Sạc Tích Điện", "LMP-WHT", 179000, 30),
        (12, "Đen", "Tiêu chuẩn", "BAG-BLK", 119000, 50),
        (12, "Xám", "Tiêu chuẩn", "BAG-GRY", 119000, 35),
    ]
    cur.executemany(
        "INSERT INTO product_variants (product_id, color, size, sku_code, price, stock) VALUES (%s, %s, %s, %s, %s, %s)",
        variants,
    )

    addresses = [
        (1, "Lê Minh Châu", "0912345678", "Hà Nội", "Quận Cầu Giấy", "Phường Dịch Vọng Hậu", "Số 144 Xuân Thủy", 1),
        (1, "Lê Minh Châu (Văn phòng)", "0912345678", "Hà Nội", "Quận Ba Đình", "Phường Kim Mã", "Tòa nhà Handi Resco, 521 Kim Mã", 0),
        (4, "Nguyễn Hoàng Nam", "0933445566", "TP. Hồ Chí Minh", "Quận 1", "Phường Bến Nghé", "Số 68 Nguyễn Huệ", 1),
    ]
    cur.executemany(
        """INSERT INTO user_addresses (user_id, recipient_name, phone, city, district, ward, street_address, is_default)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
        addresses,
    )

    vouchers = [
        (None, "MINISHOP30K", "Giảm 30.000đ cho đơn toàn sàn từ 250.000đ", "fixed", 30000, 30000, 250000, 500, 42, voucher_end),
        (None, "SANSALE15", "Giảm 15% tối đa 60.000đ mọi đơn hàng", "percent", 15, 60000, 200000, 300, 88, voucher_end),
        (None, "FREESHIPMAX", "Miễn phí vận chuyển tối đa 30.000đ", "freeship", 30000, 30000, 150000, 1000, 210, voucher_end),
        (1, "CHAUSHOP20", "Voucher Châu Boutique giảm 20.000đ đơn từ 180k", "fixed", 20000, 20000, 180000, 200, 19, voucher_end),
        (2, "TECHHUB50", "Voucher Tech Hub giảm 10% tối đa 50.000đ", "percent", 10, 50000, 300000, 150, 27, voucher_end),
    ]
    cur.executemany(
        """INSERT INTO vouchers (shop_id, code, title, discount_type, discount_value, max_discount, min_order_value, usage_limit, used_count, valid_until)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
        vouchers,
    )

    cur.executemany(
        "INSERT INTO user_vouchers (user_id, voucher_id) VALUES (%s, %s)",
        [(1, 1), (1, 3), (1, 4), (1, 5)],
    )

    cur.executemany(
        "INSERT INTO cart_items (user_id, product_id, variant_id, quantity, selected) VALUES (%s, %s, %s, %s, %s)",
        [
            (1, 1, 1, 2, 1),
            (1, 6, 15, 1, 1),
        ],
    )

    orders_seed = [
        ("MS26111001", "GRP261110", 1, 2, "Lê Minh Châu", "0912345678",
         "Số 144 Xuân Thủy, Phường Dịch Vọng Hậu, Quận Cầu Giấy, Hà Nội", "Hà Nội",
         490000, 30000, "TECHHUB50", 49000, "FREESHIPMAX", 30000, 441000,
         "vietqr", "paid", "completed", "Giao giờ hành chính giúp mình",
         (now - timedelta(days=3)).strftime("%Y-%m-%d %H:%M:%S")),
        ("MS26111202", "GRP261112", 4, 1, "Nguyễn Hoàng Nam", "0933445566",
         "Số 68 Nguyễn Huệ, Phường Bến Nghé, Quận 1, TP. Hồ Chí Minh", "TP. Hồ Chí Minh",
         478000, 30000, "CHAUSHOP20", 20000, None, 0, 488000,
         "cod", "paid", "completed", "",
         (now - timedelta(days=2)).strftime("%Y-%m-%d %H:%M:%S")),
        ("MS26111503", "GRP261115", 4, 1, "Nguyễn Hoàng Nam", "0933445566",
         "Số 68 Nguyễn Huệ, Phường Bến Nghé, Quận 1, TP. Hồ Chí Minh", "TP. Hồ Chí Minh",
         275000, 30000, None, 0, None, 0, 305000,
         "cod", "unpaid", "pending", "Gói kỹ giúp shop nhé",
         (now - timedelta(hours=5)).strftime("%Y-%m-%d %H:%M:%S")),
    ]
    cur.executemany(
        """INSERT INTO orders (
            order_code, order_group_code, user_id, shop_id, recipient_name, recipient_phone,
            shipping_address, shipping_city, subtotal, shipping_fee, shop_voucher_code,
            shop_discount, platform_voucher_code, platform_discount, total_amount,
            payment_method, payment_status, status, note, created_at
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
        orders_seed,
    )

    cur.executemany(
        """INSERT INTO order_items (order_id, product_id, variant_id, product_name, variant_label, product_image, unit_price, quantity, reviewed)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)""",
        [
            (1, 6, 15, "Tai Nghe Bluetooth Chống Ồn Chủ Động ANC Pro", "Trắng Sứ - Bản Chuẩn", "/static/images/products/earbuds.svg", 490000, 1, 1),
            (2, 1, 1, "Áo Thun Cotton Basic Form Rộng 250GSM", "Trắng - M", "/static/images/products/tee_white.svg", 149000, 1, 1),
            (2, 2, 5, "Quần Jeans Nam Slimfit Co Giãn Cao Cấp", "Xanh Đậm - 30", "/static/images/products/jeans_blue.svg", 329000, 1, 1),
            (3, 4, 11, "Áo Hoodie Nỉ Bông Unisex Street Style", "Xám Tiêu - L", "/static/images/products/hoodie_gray.svg", 275000, 1, 0),
        ],
    )

    cur.executemany(
        """INSERT INTO reviews (order_item_id, product_id, user_id, shop_id, rating, comment, image_url, shop_reply, replied_at)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)""",
        [
            (1, 6, 1, 2, 5, "Chống ồn cực kỳ tốt trong tầm giá, pin trâu dùng cả tuần mới phải sạc. Giao hàng nhanh đóng gói chắc chắn!",
             "/static/images/products/earbuds.svg",
             "Tech & Lifestyle Hub cảm ơn bạn Lê Minh Châu đã tin tưởng ủng hộ ạ!", now.strftime("%Y-%m-%d %H:%M:%S")),
            (2, 1, 4, 1, 5, "Vải cotton dày dặn mịn mát, form mặc lên rất đứng dáng, sẽ ủng hộ thêm màu đen.",
             "/static/images/products/tee_white.svg",
             "Cảm ơn Nam nhiều nhé! Châu Boutique luôn sẵn hàng các màu mới ạ.", now.strftime("%Y-%m-%d %H:%M:%S")),
            (3, 2, 4, 1, 5, "Quần jeans co giãn thoải mái, đúng bảng size shop tư vấn.", "", None, None),
        ],
    )

    cur.executemany(
        "INSERT INTO chat_messages (sender_id, receiver_id, shop_id, product_id, message, is_read) VALUES (%s, %s, %s, %s, %s, %s)",
        [
            (1, 2, 2, 6, "Chào shop, tai nghe ANC Pro bản trắng còn sẵn hàng giao trong ngày ở Hà Nội không ạ?", 1),
            (2, 1, 2, 6, "Chào bạn Minh Châu! Dạ bên mình đang có sẵn hàng và hỗ trợ giao nhanh toàn quốc từ 1-2 ngày ạ.", 0),
        ],
    )

    cur.executemany(
        "INSERT INTO notifications (user_id, title, content, link, is_read) VALUES (%s, %s, %s, %s, %s)",
        [
            (1, "Chào mừng đến với Mini Shop!", "Bạn nhận được gói Voucher 30K và Freeship toàn sàn trong ví ưu đãi.", "/events", 0),
            (1, "Đơn hàng #MS26111001 đã hoàn tất", "Đơn hàng Tai Nghe Bluetooth ANC Pro của bạn đã giao thành công.", "/orders", 1),
        ],
    )
