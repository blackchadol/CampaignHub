-- PK, UNIQUE and FK-supporting indexes are already in schema.sql.
-- Run once after schema.sql. Do not create redundant single-column FK indexes.
CREATE INDEX idx_campaign_status_dates ON campaign (status, start_date, end_date);
CREATE INDEX idx_participation_samples
    ON campaign_influencer (contract_status, sample_sent, campaign_id);
CREATE INDEX idx_orders_status_date ON orders (status, ordered_at);
CREATE INDEX idx_orders_influencer_date ON orders (influencer_id, ordered_at);
CREATE INDEX idx_content_influencer_date ON content (influencer_id, upload_date);
CREATE INDEX idx_content_type_date ON content (content_type, upload_date);

