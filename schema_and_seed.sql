-- Mini Shop Database Schema (MySQL 8.0 / MariaDB)
-- Lưu ý: Ứng dụng tự động tạo database, bảng và dữ liệu mẫu khi chạy python app.py

CREATE DATABASE IF NOT EXISTS `mini_shop_db` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE `mini_shop_db`;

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
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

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
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS categories (
        id INT AUTO_INCREMENT PRIMARY KEY,
        name VARCHAR(100) NOT NULL,
        slug VARCHAR(120) NOT NULL UNIQUE,
        icon VARCHAR(50) NOT NULL DEFAULT 'tag'
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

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
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS product_variants (
        id INT AUTO_INCREMENT PRIMARY KEY,
        product_id INT NOT NULL,
        color VARCHAR(60) NOT NULL DEFAULT 'Mặc định',
        size VARCHAR(40) NOT NULL DEFAULT 'Tiêu chuẩn',
        sku_code VARCHAR(80) DEFAULT '',
        price INT NOT NULL,
        stock INT NOT NULL DEFAULT 0,
        CONSTRAINT fk_variants_product FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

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
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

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
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS user_vouchers (
        id INT AUTO_INCREMENT PRIMARY KEY,
        user_id INT NOT NULL,
        voucher_id INT NOT NULL,
        is_used TINYINT(1) NOT NULL DEFAULT 0,
        saved_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
        UNIQUE KEY uq_user_voucher (user_id, voucher_id),
        CONSTRAINT fk_uv_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
        CONSTRAINT fk_uv_voucher FOREIGN KEY (voucher_id) REFERENCES vouchers(id) ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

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
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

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
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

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
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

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
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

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
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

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
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS notifications (
        id INT AUTO_INCREMENT PRIMARY KEY,
        user_id INT NOT NULL,
        title VARCHAR(160) NOT NULL,
        content VARCHAR(255) NOT NULL,
        link VARCHAR(200) DEFAULT '/',
        is_read TINYINT(1) NOT NULL DEFAULT 0,
        created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
        CONSTRAINT fk_notif_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

