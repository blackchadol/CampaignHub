SET search_path = campaign, pg_catalog;
SET TIME ZONE 'Asia/Seoul';

-- Exactly one row per non-cancelled order. Do not join content here.
-- Cast before multiplication so INT operands cannot constrain the result.
CREATE VIEW v_sale AS
SELECT o.order_id,
       o.campaign_id,
       o.influencer_id,
       c.product_id,
       DATE(o.ordered_at) AS sale_date,
       o.quantity,
       o.unit_price,
       CAST(o.quantity AS DECIMAL(20,0)) * o.unit_price AS sales_amount
FROM orders AS o
JOIN campaign AS c ON c.campaign_id = o.campaign_id
WHERE o.status = '결제완료';

