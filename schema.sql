-- =============================================
-- SHOPSPHERE - E-COMMERCE MANAGEMENT SYSTEM
-- Database Schema
-- Developer: Utkarsha Sonawane
-- Database: MySQL
-- =============================================

CREATE DATABASE IF NOT EXISTS shopsphere
CHARACTER SET utf8mb4
COLLATE utf8mb4_0900_ai_ci;

USE shopsphere;

-- =============================================
-- 1. USERS TABLE
-- =============================================

CREATE TABLE IF NOT EXISTS users (
    id INT NOT NULL AUTO_INCREMENT,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(150) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    role ENUM('customer', 'admin') DEFAULT 'customer',
    created_at TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (id),
    UNIQUE KEY email (email)

) ENGINE=InnoDB
DEFAULT CHARSET=utf8mb4
COLLATE=utf8mb4_0900_ai_ci;


-- =============================================
-- 2. PRODUCTS TABLE
-- =============================================

CREATE TABLE IF NOT EXISTS products (
    id INT NOT NULL AUTO_INCREMENT,
    name VARCHAR(150) NOT NULL,
    description TEXT,
    price DECIMAL(10,2) NOT NULL,
    stock INT NOT NULL DEFAULT 0,
    category VARCHAR(100) DEFAULT NULL,
    image VARCHAR(255) DEFAULT NULL,
    created_at TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (id)

) ENGINE=InnoDB
DEFAULT CHARSET=utf8mb4
COLLATE=utf8mb4_0900_ai_ci;


-- =============================================
-- 3. CART TABLE
-- =============================================

CREATE TABLE IF NOT EXISTS cart (
    id INT NOT NULL AUTO_INCREMENT,
    user_id INT NOT NULL,
    product_id INT NOT NULL,
    quantity INT NOT NULL DEFAULT 1,
    added_at TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (id),

    UNIQUE KEY user_id (user_id, product_id),

    KEY product_id (product_id),

    CONSTRAINT cart_ibfk_1
        FOREIGN KEY (user_id)
        REFERENCES users (id)
        ON DELETE CASCADE,

    CONSTRAINT cart_ibfk_2
        FOREIGN KEY (product_id)
        REFERENCES products (id)
        ON DELETE CASCADE,

    CONSTRAINT cart_chk_1
        CHECK (quantity > 0)

) ENGINE=InnoDB
DEFAULT CHARSET=utf8mb4
COLLATE=utf8mb4_0900_ai_ci;


-- =============================================
-- 4. ORDERS TABLE
-- =============================================

CREATE TABLE IF NOT EXISTS orders (
    id INT NOT NULL AUTO_INCREMENT,
    user_id INT NOT NULL,
    total_amount DECIMAL(10,2) NOT NULL,
    shipping_address TEXT NOT NULL,

    status ENUM(
        'Pending',
        'Confirmed',
        'Shipped',
        'Delivered',
        'Cancelled'
    ) DEFAULT 'Pending',

    order_date TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,

    customer_name VARCHAR(100) DEFAULT NULL,
    phone VARCHAR(15) DEFAULT NULL,
    city VARCHAR(100) DEFAULT NULL,
    state VARCHAR(100) DEFAULT NULL,
    pincode VARCHAR(6) DEFAULT NULL,

    payment_method VARCHAR(30)
        NOT NULL DEFAULT 'Cash on Delivery',

    PRIMARY KEY (id),

    KEY user_id (user_id),

    CONSTRAINT orders_ibfk_1
        FOREIGN KEY (user_id)
        REFERENCES users (id)

) ENGINE=InnoDB
DEFAULT CHARSET=utf8mb4
COLLATE=utf8mb4_0900_ai_ci;


-- =============================================
-- 5. ORDER ITEMS TABLE
-- =============================================

CREATE TABLE IF NOT EXISTS order_items (
    id INT NOT NULL AUTO_INCREMENT,
    order_id INT NOT NULL,
    product_id INT NOT NULL,
    quantity INT NOT NULL,
    price DECIMAL(10,2) NOT NULL,

    PRIMARY KEY (id),

    KEY order_id (order_id),

    KEY product_id (product_id),

    CONSTRAINT order_items_ibfk_1
        FOREIGN KEY (order_id)
        REFERENCES orders (id)
        ON DELETE CASCADE,

    CONSTRAINT order_items_ibfk_2
        FOREIGN KEY (product_id)
        REFERENCES products (id),

    CONSTRAINT order_items_chk_1
        CHECK (quantity > 0)

) ENGINE=InnoDB
DEFAULT CHARSET=utf8mb4
COLLATE=utf8mb4_0900_ai_ci;


-- =============================================
-- END OF SHOPSPHERE DATABASE SCHEMA
-- =============================================