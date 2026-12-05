-- Apply once after the original schema. Existing admin records remain ownerless.
CREATE TABLE seller (
    seller_id INT NOT NULL AUTO_INCREMENT,
    email VARCHAR(190) NOT NULL,
    display_name VARCHAR(80) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (seller_id),
    CONSTRAINT uq_seller_email UNIQUE (email),
    CONSTRAINT chk_seller_name CHECK (CHAR_LENGTH(TRIM(display_name)) > 0),
    CONSTRAINT chk_seller_active CHECK (is_active IN (0,1))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

ALTER TABLE influencer ADD COLUMN seller_id INT NULL,
    ADD KEY idx_influencer_seller (seller_id),
    ADD CONSTRAINT fk_influencer_seller FOREIGN KEY (seller_id) REFERENCES seller(seller_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE product ADD COLUMN seller_id INT NULL,
    ADD COLUMN image_path VARCHAR(255) NULL,
    ADD COLUMN description TEXT NULL,
    ADD COLUMN detail_title VARCHAR(150) NULL,
    ADD COLUMN detail_content TEXT NULL,
    ADD COLUMN detail_image_path VARCHAR(255) NULL,
    ADD KEY idx_product_seller (seller_id),
    ADD CONSTRAINT fk_product_seller FOREIGN KEY (seller_id) REFERENCES seller(seller_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE campaign ADD COLUMN seller_id INT NULL,
    ADD KEY idx_campaign_seller (seller_id),
    ADD CONSTRAINT fk_campaign_seller FOREIGN KEY (seller_id) REFERENCES seller(seller_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE campaign_influencer ADD COLUMN sale_price INT NULL,
    ADD CONSTRAINT chk_participation_price CHECK (sale_price IS NULL OR sale_price >= 0);
