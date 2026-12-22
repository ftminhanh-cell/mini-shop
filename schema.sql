-- =========================================================
-- MINI E-COMMERCE - CSDL HOÀN CHỈNH
-- MySQL 8.0.16+
-- =========================================================

SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS = 0;

CREATE DATABASE IF NOT EXISTS ecommerce_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE ecommerce_db;

CREATE TABLE admin_roles (
    roles_id INT AUTO_INCREMENT PRIMARY KEY,
    roles_name VARCHAR(100) NOT NULL UNIQUE,
    description VARCHAR(255)
) ENGINE=InnoDB;

CREATE TABLE admin_user (
    admin_id INT AUTO_INCREMENT PRIMARY KEY,
    user_admin VARCHAR(100) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    full_name VARCHAR(100) NOT NULL,
    phone VARCHAR(20),
    email VARCHAR(150) UNIQUE,
    roles_id INT NOT NULL,
    status VARCHAR(30) NOT NULL DEFAULT 'Hoat dong',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_admin_role FOREIGN KEY (roles_id) REFERENCES admin_roles(roles_id)
) ENGINE=InnoDB;

CREATE TABLE admin_permission (
    permission_id INT AUTO_INCREMENT PRIMARY KEY,
    permission_name VARCHAR(100) NOT NULL UNIQUE,
    description VARCHAR(255)
) ENGINE=InnoDB;

CREATE TABLE admin_role_permission (
    roles_id INT NOT NULL,
    permission_id INT NOT NULL,
    PRIMARY KEY (roles_id, permission_id),
    CONSTRAINT fk_arp_role FOREIGN KEY (roles_id) REFERENCES admin_roles(roles_id) ON DELETE CASCADE,
    CONSTRAINT fk_arp_permission FOREIGN KEY (permission_id) REFERENCES admin_permission(permission_id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE user_rank (
    rank_id INT AUTO_INCREMENT PRIMARY KEY,
    rank_name VARCHAR(50) NOT NULL UNIQUE,
    min_spent DECIMAL(15,2) NOT NULL DEFAULT 0,
    discount_rate DECIMAL(5,2) NOT NULL DEFAULT 0,
    CONSTRAINT chk_rank_min_spent CHECK (min_spent >= 0),
    CONSTRAINT chk_rank_discount CHECK (discount_rate BETWEEN 0 AND 100)
) ENGINE=InnoDB;

CREATE TABLE users (
    user_id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(100) NOT NULL UNIQUE,
    pass_hash VARCHAR(255) NOT NULL,
    full_name VARCHAR(100) NOT NULL,
    phone VARCHAR(20),
    email VARCHAR(150) NOT NULL UNIQUE,
    address VARCHAR(255),
    avatar_url VARCHAR(255) NULL,
    rank_id INT NULL,
    status VARCHAR(30) NOT NULL DEFAULT 'Hoat dong',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_users_rank FOREIGN KEY (rank_id) REFERENCES user_rank(rank_id) ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE TABLE sellers (
    seller_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL UNIQUE,
    shop_name VARCHAR(150) NOT NULL,
    shop_description TEXT NULL,
    approved_by INT NULL,
    tax_code VARCHAR(50),
    cccd VARCHAR(20),
    address VARCHAR(255),
    registered_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    approved_at TIMESTAMP NULL,
    commission_rate DECIMAL(5,2) NULL,
    CONSTRAINT chk_seller_commission CHECK (commission_rate IS NULL OR commission_rate BETWEEN 0 AND 100),
    CONSTRAINT fk_seller_user FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
    CONSTRAINT fk_seller_admin FOREIGN KEY (approved_by) REFERENCES admin_user(admin_id) ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE TABLE warehouses (
    warehouses_id INT AUTO_INCREMENT PRIMARY KEY,
    seller_id INT NOT NULL,
    warehouse_name VARCHAR(150) NOT NULL,
    address VARCHAR(255) NOT NULL,
    CONSTRAINT fk_warehouse_seller FOREIGN KEY (seller_id) REFERENCES sellers(seller_id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE categories (
    categories_id INT AUTO_INCREMENT PRIMARY KEY,
    parent_id INT NULL,
    categories_name VARCHAR(150) NOT NULL,
    slug VARCHAR(180) NOT NULL UNIQUE,
    commission_rate DECIMAL(5,2) NULL,
    CONSTRAINT chk_category_commission CHECK (commission_rate IS NULL OR commission_rate BETWEEN 0 AND 100),
    CONSTRAINT fk_category_parent FOREIGN KEY (parent_id) REFERENCES categories(categories_id) ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE TABLE brands (
    brand_id INT AUTO_INCREMENT PRIMARY KEY,
    brand_name VARCHAR(150) NOT NULL UNIQUE,
    company_name VARCHAR(150),
    contact_name VARCHAR(100)
) ENGINE=InnoDB;

CREATE TABLE products (
    product_id INT AUTO_INCREMENT PRIMARY KEY,
    category_id INT NOT NULL,
    approved_by INT NULL,
    seller_id INT NOT NULL,
    brand_id INT NULL,
    product_name VARCHAR(255) NOT NULL,
    description TEXT,
    image_url VARCHAR(255) DEFAULT NULL,
    commission_rate DECIMAL(5,2) NULL,
    approval_status VARCHAR(30) NOT NULL DEFAULT 'Cho duyet',
    approved_at TIMESTAMP NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_product_category FOREIGN KEY (category_id) REFERENCES categories(categories_id),
    CONSTRAINT fk_product_admin FOREIGN KEY (approved_by) REFERENCES admin_user(admin_id) ON DELETE SET NULL,
    CONSTRAINT fk_product_seller FOREIGN KEY (seller_id) REFERENCES sellers(seller_id),
    CONSTRAINT fk_product_brand FOREIGN KEY (brand_id) REFERENCES brands(brand_id) ON DELETE SET NULL,
    CONSTRAINT chk_product_commission CHECK (commission_rate IS NULL OR commission_rate BETWEEN 0 AND 100)
) ENGINE=InnoDB;

CREATE TABLE product_vari (
    vari_id INT AUTO_INCREMENT PRIMARY KEY,
    product_id INT NOT NULL,
    sku VARCHAR(100) NOT NULL UNIQUE,
    size VARCHAR(50),
    color VARCHAR(50),
    price DECIMAL(15,2) NOT NULL,
    quantity INT NOT NULL DEFAULT 0,
    CONSTRAINT chk_vari_price CHECK (price >= 0),
    CONSTRAINT chk_vari_quantity CHECK (quantity >= 0),
    CONSTRAINT fk_vari_product FOREIGN KEY (product_id) REFERENCES products(product_id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE promotion (
    promotion_id INT AUTO_INCREMENT PRIMARY KEY,
    seller_id INT NOT NULL,
    code VARCHAR(50) NOT NULL UNIQUE,
    discount_percent DECIMAL(5,2) NOT NULL DEFAULT 0,
    discount_amount DECIMAL(15,2) NOT NULL DEFAULT 0,
    start_date DATETIME NOT NULL,
    end_date DATETIME NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    CONSTRAINT chk_promotion_percent CHECK (discount_percent BETWEEN 0 AND 100),
    CONSTRAINT chk_promotion_amount CHECK (discount_amount >= 0),
    CONSTRAINT chk_promotion_dates CHECK (end_date >= start_date),
    CONSTRAINT fk_promotion_seller FOREIGN KEY (seller_id) REFERENCES sellers(seller_id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE promotion_product (
    promotion_id INT NOT NULL,
    product_id INT NOT NULL,
    PRIMARY KEY (promotion_id, product_id),
    CONSTRAINT fk_pp_promotion FOREIGN KEY (promotion_id) REFERENCES promotion(promotion_id) ON DELETE CASCADE,
    CONSTRAINT fk_pp_product FOREIGN KEY (product_id) REFERENCES products(product_id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE purchase_orders (
    po_id INT AUTO_INCREMENT PRIMARY KEY,
    seller_id INT NOT NULL,
    warehouse_id INT NOT NULL,
    order_date DATETIME DEFAULT CURRENT_TIMESTAMP,
    total_amount DECIMAL(15,2) NOT NULL DEFAULT 0,
    status VARCHAR(30) NOT NULL DEFAULT 'Da nhap kho',
    CONSTRAINT chk_po_total CHECK (total_amount >= 0),
    CONSTRAINT fk_po_seller FOREIGN KEY (seller_id) REFERENCES sellers(seller_id),
    CONSTRAINT fk_po_warehouse FOREIGN KEY (warehouse_id) REFERENCES warehouses(warehouses_id)
) ENGINE=InnoDB;

CREATE TABLE purchase_order_details (
    po_id INT NOT NULL,
    vari_id INT NOT NULL,
    quantity INT NOT NULL,
    unit_cost DECIMAL(15,2) NOT NULL,
    PRIMARY KEY (po_id, vari_id),
    CONSTRAINT chk_pod_quantity CHECK (quantity > 0),
    CONSTRAINT chk_pod_cost CHECK (unit_cost >= 0),
    CONSTRAINT fk_pod_po FOREIGN KEY (po_id) REFERENCES purchase_orders(po_id) ON DELETE CASCADE,
    CONSTRAINT fk_pod_vari FOREIGN KEY (vari_id) REFERENCES product_vari(vari_id)
) ENGINE=InnoDB;

CREATE TABLE orders (
    order_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    order_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    total_amount DECIMAL(15,2) NOT NULL DEFAULT 0,
    discount_amount DECIMAL(15,2) NOT NULL DEFAULT 0,
    final_amount DECIMAL(15,2) NOT NULL DEFAULT 0,
    status VARCHAR(30) NOT NULL DEFAULT 'Cho xac nhan',
    shipping_address VARCHAR(255) NOT NULL,
    CONSTRAINT chk_order_amounts CHECK (total_amount >= 0 AND discount_amount >= 0 AND final_amount >= 0),
    CONSTRAINT fk_order_user FOREIGN KEY (user_id) REFERENCES users(user_id)
) ENGINE=InnoDB;

CREATE TABLE order_details (
    order_detail_id INT AUTO_INCREMENT PRIMARY KEY,
    order_id INT NOT NULL,
    vari_id INT NOT NULL,
    quantity INT NOT NULL,
    unit_price DECIMAL(15,2) NOT NULL,
    subtotal DECIMAL(15,2) NOT NULL,
    commission_rate DECIMAL(5,2) NOT NULL DEFAULT 5.00,
    commission_amount DECIMAL(15,2) NOT NULL DEFAULT 0,
    seller_amount DECIMAL(15,2) NOT NULL DEFAULT 0,
    CONSTRAINT chk_od_quantity CHECK (quantity > 0),
    CONSTRAINT chk_od_price CHECK (unit_price >= 0),
    CONSTRAINT chk_od_subtotal CHECK (subtotal >= 0),
    CONSTRAINT fk_od_order FOREIGN KEY (order_id) REFERENCES orders(order_id) ON DELETE CASCADE,
    CONSTRAINT fk_od_vari FOREIGN KEY (vari_id) REFERENCES product_vari(vari_id)
) ENGINE=InnoDB;

CREATE TABLE platform_settings (
    setting_id TINYINT PRIMARY KEY,
    commission_rate DECIMAL(5,2) NOT NULL DEFAULT 5.00,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT chk_platform_commission CHECK (commission_rate BETWEEN 0 AND 100)
) ENGINE=InnoDB;

CREATE TABLE seller_wallet (
    seller_id INT PRIMARY KEY,
    balance DECIMAL(15,2) NOT NULL DEFAULT 0,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_wallet_seller FOREIGN KEY (seller_id) REFERENCES sellers(seller_id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE commission_records (
    commission_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    order_detail_id INT NOT NULL UNIQUE,
    seller_id INT NOT NULL,
    order_id INT NOT NULL,
    commission_base DECIMAL(15,2) NOT NULL,
    commission_rate DECIMAL(5,2) NOT NULL,
    commission_amount DECIMAL(15,2) NOT NULL,
    seller_amount DECIMAL(15,2) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_comm_od FOREIGN KEY (order_detail_id) REFERENCES order_details(order_detail_id),
    CONSTRAINT fk_comm_seller FOREIGN KEY (seller_id) REFERENCES sellers(seller_id),
    CONSTRAINT fk_comm_order FOREIGN KEY (order_id) REFERENCES orders(order_id)
) ENGINE=InnoDB;

CREATE TABLE withdrawal_requests (
    withdrawal_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    seller_id INT NOT NULL,
    amount DECIMAL(15,2) NOT NULL,
    bank_name VARCHAR(120) NOT NULL,
    account_number VARCHAR(50) NOT NULL,
    account_name VARCHAR(120) NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'Cho duyet',
    admin_note VARCHAR(255),
    requested_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    processed_at TIMESTAMP NULL,
    CONSTRAINT fk_withdraw_seller FOREIGN KEY (seller_id) REFERENCES sellers(seller_id)
) ENGINE=InnoDB;

CREATE TABLE wallet_transactions (
    transaction_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    seller_id INT NOT NULL,
    order_detail_id INT NULL,
    withdrawal_id BIGINT NULL,
    transaction_type VARCHAR(30) NOT NULL,
    amount DECIMAL(15,2) NOT NULL,
    note VARCHAR(255),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_wallet_tx_seller (seller_id, created_at),
    CONSTRAINT fk_wtx_seller FOREIGN KEY (seller_id) REFERENCES sellers(seller_id)
) ENGINE=InnoDB;

CREATE TABLE notifications (
    notification_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    title VARCHAR(160) NOT NULL,
    message VARCHAR(500) NOT NULL,
    target_url VARCHAR(255) NULL,
    is_read BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_notification_user (user_id, is_read, created_at),
    CONSTRAINT fk_notification_user FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE return_requests (
    return_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    order_id INT NOT NULL,
    order_detail_id INT NOT NULL,
    user_id INT NOT NULL,
    seller_id INT NOT NULL,
    quantity INT NOT NULL,
    reason VARCHAR(500) NOT NULL,
    evidence_url VARCHAR(255) NULL,
    status VARCHAR(30) NOT NULL DEFAULT 'Cho xu ly',
    seller_note VARCHAR(500) NULL,
    refund_amount DECIMAL(15,2) NULL,
    refund_reference VARCHAR(150) NULL,
    refunded_at TIMESTAMP NULL,
    requested_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    processed_at TIMESTAMP NULL,
    INDEX idx_return_seller (seller_id, status, requested_at),
    CONSTRAINT fk_return_order FOREIGN KEY (order_id) REFERENCES orders(order_id),
    CONSTRAINT fk_return_detail FOREIGN KEY (order_detail_id) REFERENCES order_details(order_detail_id),
    CONSTRAINT fk_return_user FOREIGN KEY (user_id) REFERENCES users(user_id),
    CONSTRAINT fk_return_seller FOREIGN KEY (seller_id) REFERENCES sellers(seller_id)
) ENGINE=InnoDB;

CREATE TABLE commission_refunds (
    refund_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    return_id BIGINT NOT NULL UNIQUE,
    seller_id INT NOT NULL,
    commission_amount DECIMAL(15,2) NOT NULL DEFAULT 0,
    seller_amount DECIMAL(15,2) NOT NULL DEFAULT 0,
    total_refund DECIMAL(15,2) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_comm_refund_return FOREIGN KEY (return_id) REFERENCES return_requests(return_id),
    CONSTRAINT fk_comm_refund_seller FOREIGN KEY (seller_id) REFERENCES sellers(seller_id)
) ENGINE=InnoDB;

CREATE TABLE events (
    event_id INT AUTO_INCREMENT PRIMARY KEY,
    title VARCHAR(180) NOT NULL,
    slug VARCHAR(200) NOT NULL UNIQUE,
    description TEXT NULL,
    banner_url VARCHAR(255) NULL,
    start_at DATETIME NOT NULL,
    end_at DATETIME NOT NULL,
    status ENUM('Draft','Published','Cancelled') NOT NULL DEFAULT 'Draft',
    created_by INT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_event_dates (status,start_at,end_at),
    CONSTRAINT fk_event_admin FOREIGN KEY (created_by) REFERENCES users(user_id) ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE TABLE event_products (
    event_id INT NOT NULL,
    product_id INT NOT NULL,
    discount_percent DECIMAL(5,2) NOT NULL DEFAULT 0,
    PRIMARY KEY (event_id, product_id),
    CONSTRAINT fk_event_product_event FOREIGN KEY (event_id) REFERENCES events(event_id) ON DELETE CASCADE,
    CONSTRAINT fk_event_product_product FOREIGN KEY (product_id) REFERENCES products(product_id) ON DELETE CASCADE,
    CHECK (discount_percent BETWEEN 0 AND 90)
) ENGINE=InnoDB;

CREATE TABLE event_nominations (
    nomination_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    event_id INT NOT NULL,
    product_id INT NOT NULL,
    seller_id INT NOT NULL,
    discount_percent DECIMAL(5,2) NOT NULL,
    committed_stock INT NOT NULL DEFAULT 0,
    status ENUM('Pending','Approved','Rejected','Withdrawn') NOT NULL DEFAULT 'Pending',
    seller_note VARCHAR(500) NULL,
    admin_note VARCHAR(500) NULL,
    reviewed_by INT NULL,
    reviewed_at DATETIME NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uq_event_product_nomination (event_id, product_id),
    INDEX idx_nomination_review (status, created_at),
    CONSTRAINT fk_nom_event FOREIGN KEY (event_id) REFERENCES events(event_id) ON DELETE CASCADE,
    CONSTRAINT fk_nom_product FOREIGN KEY (product_id) REFERENCES products(product_id) ON DELETE CASCADE,
    CONSTRAINT fk_nom_seller FOREIGN KEY (seller_id) REFERENCES sellers(seller_id) ON DELETE CASCADE,
    CONSTRAINT fk_nom_reviewer FOREIGN KEY (reviewed_by) REFERENCES users(user_id) ON DELETE SET NULL,
    CHECK (discount_percent BETWEEN 1 AND 90),
    CHECK (committed_stock >= 0)
) ENGINE=InnoDB;

CREATE TABLE payment (
    payment_id INT AUTO_INCREMENT PRIMARY KEY,
    order_id INT NOT NULL,
    payment_method VARCHAR(50) NOT NULL,
    amount DECIMAL(15,2) NOT NULL,
    payment_status VARCHAR(30) NOT NULL DEFAULT 'Cho thanh toan',
    transaction_code VARCHAR(150),
    paid_at TIMESTAMP NULL,
    CONSTRAINT chk_payment_amount CHECK (amount >= 0),
    CONSTRAINT fk_payment_order FOREIGN KEY (order_id) REFERENCES orders(order_id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE payment_events (
    event_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    payment_id INT NOT NULL,
    provider VARCHAR(20) NOT NULL,
    provider_transaction_id VARCHAR(150) NULL,
    event_type VARCHAR(50) NOT NULL,
    payload JSON NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_payment_event_payment (payment_id, created_at),
    UNIQUE KEY uq_payment_provider_tx (provider, provider_transaction_id),
    CONSTRAINT fk_payment_event_payment FOREIGN KEY (payment_id) REFERENCES payment(payment_id)
) ENGINE=InnoDB;

CREATE TABLE shipping_method (
    shipping_method_id INT AUTO_INCREMENT PRIMARY KEY,
    provider_name VARCHAR(100) NOT NULL,
    base_cost DECIMAL(15,2) NOT NULL DEFAULT 0,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    CONSTRAINT chk_ship_cost CHECK (base_cost >= 0)
) ENGINE=InnoDB;

CREATE TABLE shipment (
    shipment_id INT AUTO_INCREMENT PRIMARY KEY,
    shipping_method_id INT NOT NULL,
    order_id INT NOT NULL,
    tracking_code VARCHAR(100) UNIQUE,
    shipped_date TIMESTAMP NULL,
    delivered_date TIMESTAMP NULL,
    shipping_status VARCHAR(30) NOT NULL DEFAULT 'Cho lay hang',
    CONSTRAINT fk_shipment_method FOREIGN KEY (shipping_method_id) REFERENCES shipping_method(shipping_method_id),
    CONSTRAINT fk_shipment_order FOREIGN KEY (order_id) REFERENCES orders(order_id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE product_review (
    review_id INT AUTO_INCREMENT PRIMARY KEY,
    order_detail_id INT NOT NULL,
    user_id INT NOT NULL,
    rating INT NOT NULL,
    comment TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_review_rating CHECK (rating BETWEEN 1 AND 5),
    CONSTRAINT fk_review_order_detail FOREIGN KEY (order_detail_id) REFERENCES order_details(order_detail_id) ON DELETE CASCADE,
    CONSTRAINT fk_review_user FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
    CONSTRAINT uq_review_order_detail UNIQUE (order_detail_id)
) ENGINE=InnoDB;

CREATE TABLE cart_items (
    cart_item_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    vari_id INT NOT NULL,
    quantity INT NOT NULL DEFAULT 1,
    added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_cart_quantity CHECK (quantity > 0),
    CONSTRAINT uq_cart_user_vari UNIQUE (user_id, vari_id),
    CONSTRAINT fk_cart_user FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
    CONSTRAINT fk_cart_vari FOREIGN KEY (vari_id) REFERENCES product_vari(vari_id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE wishlist (
    user_id INT NOT NULL,
    product_id INT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (user_id, product_id),
    CONSTRAINT fk_wish_user FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
    CONSTRAINT fk_wish_product FOREIGN KEY (product_id) REFERENCES products(product_id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE chat_conversations (
    conversation_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    seller_id INT NOT NULL,
    last_message_at TIMESTAMP NULL,
    last_message_preview VARCHAR(120) NULL,
    buyer_unread INT NOT NULL DEFAULT 0,
    seller_unread INT NOT NULL DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_chat_pair UNIQUE (user_id, seller_id),
    INDEX idx_chat_seller (seller_id, last_message_at),
    CONSTRAINT fk_chat_user FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
    CONSTRAINT fk_chat_seller FOREIGN KEY (seller_id) REFERENCES sellers(seller_id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE chat_messages (
    message_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    conversation_id INT NOT NULL,
    sender_user_id INT NOT NULL,
    body VARCHAR(1000) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_chat_msg_conv (conversation_id, message_id),
    CONSTRAINT fk_chatmsg_conv FOREIGN KEY (conversation_id) REFERENCES chat_conversations(conversation_id) ON DELETE CASCADE,
    CONSTRAINT fk_chatmsg_sender FOREIGN KEY (sender_user_id) REFERENCES users(user_id) ON DELETE CASCADE
) ENGINE=InnoDB;

INSERT INTO platform_settings (setting_id, commission_rate) VALUES (1, 5.00);

CREATE INDEX idx_products_approval_seller ON products(approval_status, seller_id);
CREATE INDEX idx_product_vari_pid ON product_vari(product_id);
CREATE INDEX idx_orders_user_status ON orders(user_id, status);
CREATE INDEX idx_order_details_order ON order_details(order_id);
CREATE INDEX idx_shipment_order ON shipment(order_id);
CREATE INDEX idx_payment_order ON payment(order_id);
CREATE INDEX idx_cart_user ON cart_items(user_id);

INSERT INTO admin_roles (roles_id, roles_name, description) VALUES
(1, 'Quan tri vien', 'Toan quyen quan ly he thong'),
(2, 'Nhan vien', 'Ho tro van hanh he thong');

INSERT INTO admin_user (admin_id, user_admin, password_hash, full_name, phone, email, roles_id, status) VALUES
(1, 'admin', 'CHANGE_ME_HASH', 'Quan tri he thong', '0900000001', 'admin@example.com', 1, 'Hoat dong');

INSERT INTO admin_permission (permission_id, permission_name, description) VALUES
(1, 'Quan ly tai khoan', 'Them, sua, khoa tai khoan'),
(2, 'Duyet nguoi ban', 'Duyet ho so nguoi ban'),
(3, 'Quan ly san pham', 'Duyet va quan ly san pham'),
(4, 'Quan ly don hang', 'Theo doi va cap nhat don hang'),
(5, 'Quan ly danh muc', 'Them va sua danh muc');

INSERT INTO admin_role_permission (roles_id, permission_id) VALUES
(1,1),(1,2),(1,3),(1,4),(1,5),(2,3),(2,4);

INSERT INTO user_rank (rank_id, rank_name, min_spent, discount_rate) VALUES
(1, 'Thanh vien', 0, 0),
(2, 'Bac', 1000000, 2),
(3, 'Vang', 5000000, 5);

INSERT INTO users (user_id, username, pass_hash, full_name, phone, email, address, rank_id, status) VALUES
(1, 'khachhang01', 'CHANGE_ME_HASH', 'Nguyen Van An', '0911111111', 'an@example.com', 'Cau Giay, Ha Noi', 1, 'Hoat dong'),
(2, 'nguoiban01', 'CHANGE_ME_HASH', 'Tran Thi Binh', '0922222222', 'binh@example.com', 'Dong Da, Ha Noi', 1, 'Hoat dong'),
(3, 'khachhang02', 'CHANGE_ME_HASH', 'Le Minh Chau', '0933333333', 'chau@example.com', 'Ha Dong, Ha Noi', 2, 'Hoat dong');

INSERT INTO sellers (seller_id, user_id, shop_name, shop_description, approved_by, tax_code, cccd, address, approved_at) VALUES
(1, 2, 'Binh Store', 'Chuyên cung cấp thời trang cơ bản, chất liệu cotton thoáng mát và phụ kiện hàng ngày.', 1, '0101234567', '001200000001', 'Dong Da, Ha Noi', NOW());

INSERT INTO warehouses (warehouses_id, seller_id, warehouse_name, address) VALUES
(1, 1, 'Kho Binh Store', 'Dong Da, Ha Noi');

INSERT INTO categories (categories_id, parent_id, categories_name, slug) VALUES
(1, NULL, 'Thoi trang', 'thoi-trang'),
(2, 1, 'Ao', 'ao'),
(3, 1, 'Quan', 'quan'),
(4, NULL, 'Phu kien', 'phu-kien');

INSERT INTO brands (brand_id, brand_name, company_name, contact_name) VALUES
(1, 'Basic Wear', 'Basic Wear Viet Nam', 'Nguyen Hai'),
(2, 'Daily Style', 'Daily Style Co.', 'Pham Linh');

INSERT INTO products (product_id, category_id, approved_by, seller_id, brand_id, product_name, description, approval_status, approved_at) VALUES
(1, 2, 1, 1, 1, 'Ao thun basic', 'Ao thun cotton mac hang ngay, form regular.', 'Da duyet', NOW()),
(2, 3, 1, 1, 2, 'Quan jeans xanh', 'Quan jeans xanh co gian nhe.', 'Da duyet', NOW()),
(3, 4, 1, 1, 1, 'Mu luoi trai', 'Mu luoi trai phong cach don gian.', 'Da duyet', NOW());

INSERT INTO product_vari (vari_id, product_id, sku, size, color, price, quantity) VALUES
(1, 1, 'ATB-TR-M', 'M', 'Trang', 150000, 50),
(2, 1, 'ATB-DEN-L', 'L', 'Den', 155000, 30),
(3, 2, 'QJ-XANH-30', '30', 'Xanh', 320000, 20),
(4, 3, 'MLT-DEN-F', 'Free size', 'Den', 99000, 40);

INSERT INTO promotion (promotion_id, seller_id, code, discount_percent, discount_amount, start_date, end_date, is_active) VALUES
(1, 1, 'WELCOME10', 10, 0, '2026-01-01 00:00:00', '2028-12-31 23:59:59', TRUE);

INSERT INTO promotion_product (promotion_id, product_id) VALUES (1,1), (1,3);

INSERT INTO purchase_orders (po_id, seller_id, warehouse_id, order_date, total_amount, status) VALUES
(1, 1, 1, NOW(), 2700000, 'Da nhap kho');

INSERT INTO purchase_order_details (po_id, vari_id, quantity, unit_cost) VALUES
(1, 1, 20, 80000), (1, 3, 5, 220000);

INSERT INTO orders (order_id, user_id, order_date, total_amount, discount_amount, final_amount, status, shipping_address) VALUES
(1, 1, NOW(), 300000, 30000, 270000, 'Da giao', 'Cau Giay, Ha Noi'),
(2, 3, NOW(), 320000, 0, 320000, 'Cho xac nhan', 'Ha Dong, Ha Noi');

INSERT INTO order_details
(order_detail_id, order_id, vari_id, quantity, unit_price, subtotal, commission_rate, commission_amount, seller_amount) VALUES
(1, 1, 1, 2, 150000, 300000, 5.00, 13500, 256500),
(2, 2, 3, 1, 320000, 320000, 5.00, 16000, 304000);

INSERT INTO commission_records
(order_detail_id, seller_id, order_id, commission_base, commission_rate, commission_amount, seller_amount)
SELECT od.order_detail_id, p.seller_id, od.order_id,
       od.commission_amount + od.seller_amount, od.commission_rate,
       od.commission_amount, od.seller_amount
FROM order_details od
JOIN product_vari v ON v.vari_id=od.vari_id
JOIN products p ON p.product_id=v.product_id
JOIN orders o ON o.order_id=od.order_id
WHERE o.status='Da giao';

INSERT INTO seller_wallet (seller_id, balance)
SELECT seller_id, SUM(seller_amount)
FROM commission_records GROUP BY seller_id;

INSERT INTO wallet_transactions (seller_id, order_detail_id, transaction_type, amount, note)
SELECT seller_id, order_detail_id, 'Cong doanh thu', seller_amount,
       CONCAT('Doanh thu đơn hàng #', order_id, ' sau khi trừ hoa hồng')
FROM commission_records;

INSERT INTO payment (payment_id, order_id, payment_method, amount, payment_status, transaction_code, paid_at) VALUES
(1, 1, 'COD', 270000, 'Da thanh toan', 'COD-DEMO-0001', NOW()),
(2, 2, 'COD', 320000, 'Cho thanh toan', NULL, NULL);

INSERT INTO shipping_method (shipping_method_id, provider_name, base_cost, is_active) VALUES
(1, 'Giao hang tiet kiem', 25000, TRUE),
(2, 'Giao hang nhanh', 35000, TRUE);

INSERT INTO shipment (shipment_id, shipping_method_id, order_id, tracking_code, shipped_date, delivered_date, shipping_status) VALUES
(1, 1, 1, 'DEMO-TRACK-0001', DATE_SUB(NOW(), INTERVAL 2 DAY), NOW(), 'Da giao'),
(2, 2, 2, 'DEMO-TRACK-0002', NULL, NULL, 'Cho lay hang');

INSERT INTO product_review (review_id, order_detail_id, user_id, rating, comment) VALUES
(1, 1, 1, 5, 'San pham dung mo ta, dong goi tot.');

SET FOREIGN_KEY_CHECKS = 1;

-- Ghi chú: các bảng/cột của chức năng mở rộng (voucher sàn, xu, Flash Sale, combo, đánh giá có ảnh, theo dõi shop,
-- báo cáo, phân quyền admin, nhật ký, sổ địa chỉ, xác minh...) được app.py tự tạo khi khởi động
-- (xem features/schema.py), nên không cần chạy thêm script SQL nào.
