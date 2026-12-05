-- CampaignHub / MySQL >= 8.0.16. Select a NEW database before executing.
-- Deliberately no DROP, IF NOT EXISTS, USE, or CREATE DATABASE statements.
SET NAMES utf8mb4 COLLATE utf8mb4_0900_ai_ci;
SET SESSION time_zone = '+09:00';
SET SESSION sql_mode = 'STRICT_TRANS_TABLES,ONLY_FULL_GROUP_BY,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION';

CREATE TABLE influencer (
    influencer_id INT NOT NULL AUTO_INCREMENT,
    name VARCHAR(50) NOT NULL,
    platform VARCHAR(30) NOT NULL,
    account_name VARCHAR(100),
    contact VARCHAR(100),
    category VARCHAR(50),
    address VARCHAR(200),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    PRIMARY KEY (influencer_id),
    CONSTRAINT chk_influencer_name CHECK (CHAR_LENGTH(TRIM(name)) > 0),
    CONSTRAINT chk_influencer_platform CHECK (CHAR_LENGTH(TRIM(platform)) > 0),
    CONSTRAINT chk_influencer_active CHECK (is_active IN (0, 1))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE product (
    product_id INT NOT NULL AUTO_INCREMENT,
    product_name VARCHAR(100) NOT NULL,
    category VARCHAR(50),
    cost INT NOT NULL DEFAULT 0,
    default_price INT NOT NULL DEFAULT 0,
    stock INT NOT NULL DEFAULT 0,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    PRIMARY KEY (product_id),
    CONSTRAINT chk_product_name CHECK (CHAR_LENGTH(TRIM(product_name)) > 0),
    CONSTRAINT chk_product_cost CHECK (cost >= 0),
    CONSTRAINT chk_product_price CHECK (default_price >= 0),
    CONSTRAINT chk_product_stock CHECK (stock >= 0),
    CONSTRAINT chk_product_active CHECK (is_active IN (0, 1))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE campaign (
    campaign_id INT NOT NULL AUTO_INCREMENT,
    campaign_name VARCHAR(30) NOT NULL,
    product_id INT NOT NULL,
    sale_price INT NOT NULL,
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    status ENUM('예정', '진행', '종료') NOT NULL DEFAULT '예정',
    commission_rate DECIMAL(5,2) NOT NULL,
    memo TEXT,
    PRIMARY KEY (campaign_id),
    KEY idx_campaign_product (product_id),
    CONSTRAINT fk_campaign_product FOREIGN KEY (product_id)
        REFERENCES product (product_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    CONSTRAINT chk_campaign_name CHECK (CHAR_LENGTH(TRIM(campaign_name)) > 0),
    CONSTRAINT chk_campaign_price CHECK (sale_price >= 0),
    CONSTRAINT chk_campaign_dates CHECK (end_date >= start_date),
    CONSTRAINT chk_campaign_rate CHECK (commission_rate BETWEEN 0 AND 100),
    CONSTRAINT chk_campaign_status CHECK (status IN ('예정', '진행', '종료'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE campaign_influencer (
    campaign_id INT NOT NULL,
    influencer_id INT NOT NULL,
    contract_status ENUM('협의중', '계약완료', '취소') NOT NULL DEFAULT '협의중',
    sample_sent BOOLEAN NOT NULL DEFAULT FALSE,
    referral_code VARCHAR(30) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    commission_rate DECIMAL(5,2) NOT NULL,
    PRIMARY KEY (campaign_id, influencer_id),
    CONSTRAINT uq_participation_referral UNIQUE (referral_code),
    KEY idx_participation_influencer (influencer_id, campaign_id),
    CONSTRAINT fk_participation_campaign FOREIGN KEY (campaign_id)
        REFERENCES campaign (campaign_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    CONSTRAINT fk_participation_influencer FOREIGN KEY (influencer_id)
        REFERENCES influencer (influencer_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    CONSTRAINT chk_participation_rate CHECK (commission_rate BETWEEN 0 AND 100),
    CONSTRAINT chk_participation_sample CHECK (sample_sent IN (0, 1)),
    CONSTRAINT chk_participation_referral CHECK
        (CHAR_LENGTH(referral_code) BETWEEN 1 AND 30
         AND referral_code NOT REGEXP '[^A-Za-z0-9_-]'),
    CONSTRAINT chk_participation_status CHECK
        (contract_status IN ('협의중', '계약완료', '취소'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE customer (
    customer_id INT NOT NULL AUTO_INCREMENT,
    customer_name VARCHAR(50) NOT NULL,
    phone VARCHAR(20) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    PRIMARY KEY (customer_id),
    CONSTRAINT uq_customer_identity UNIQUE (phone, customer_name),
    CONSTRAINT chk_customer_name CHECK (CHAR_LENGTH(TRIM(customer_name)) > 0),
    CONSTRAINT chk_customer_phone CHECK
        (CHAR_LENGTH(phone) BETWEEN 9 AND 15 AND phone NOT REGEXP '[^0-9]')
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE orders (
    order_id INT NOT NULL AUTO_INCREMENT,
    customer_id INT NOT NULL,
    campaign_id INT NOT NULL,
    influencer_id INT NOT NULL,
    unit_price INT NOT NULL,
    quantity INT NOT NULL,
    ordered_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status ENUM('결제완료', '취소') NOT NULL DEFAULT '결제완료',
    PRIMARY KEY (order_id),
    KEY idx_orders_customer (customer_id, ordered_at),
    KEY idx_orders_participation (campaign_id, influencer_id, ordered_at),
    CONSTRAINT fk_orders_customer FOREIGN KEY (customer_id)
        REFERENCES customer (customer_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    CONSTRAINT fk_orders_participation FOREIGN KEY (campaign_id, influencer_id)
        REFERENCES campaign_influencer (campaign_id, influencer_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
    CONSTRAINT chk_orders_price CHECK (unit_price >= 0),
    CONSTRAINT chk_orders_quantity CHECK (quantity >= 1),
    CONSTRAINT chk_orders_status CHECK (status IN ('결제완료', '취소'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE content (
    content_id INT NOT NULL AUTO_INCREMENT,
    campaign_id INT NOT NULL,
    influencer_id INT NOT NULL,
    content_type ENUM('릴스', '피드', '스토리', '블로그') NOT NULL,
    upload_date DATE,
    url VARCHAR(500),
    PRIMARY KEY (content_id),
    KEY idx_content_participation (campaign_id, influencer_id, upload_date),
    CONSTRAINT fk_content_participation FOREIGN KEY (campaign_id, influencer_id)
        REFERENCES campaign_influencer (campaign_id, influencer_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
    CONSTRAINT chk_content_type CHECK (content_type IN ('릴스', '피드', '스토리', '블로그'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

