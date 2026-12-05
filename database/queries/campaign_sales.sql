-- Optional inclusive DATE bounds: %(start_date)s::date / %(end_date)s::date (NULL = unbounded).
-- Aggregate per participation BEFORE joining other one-to-many relations.
WITH participation_sales AS (
    SELECT campaign_id, influencer_id, COUNT(*) AS order_count,
           SUM(quantity) AS total_quantity, SUM(sales_amount) AS total_sales
    FROM v_sale
    WHERE (%(start_date)s::date IS NULL OR sale_date >= %(start_date)s::date)
      AND (%(seller_id)s::integer IS NULL OR campaign_id IN (SELECT campaign_id FROM campaign WHERE seller_id=%(seller_id)s::integer))
      AND (%(end_date)s::date IS NULL OR sale_date <= %(end_date)s::date)
    GROUP BY campaign_id, influencer_id
), participation_totals AS (
    SELECT s.*, ROUND(s.total_sales * ci.commission_rate / 100, 0) AS commission
    FROM participation_sales AS s
    JOIN campaign_influencer AS ci
      ON ci.campaign_id = s.campaign_id AND ci.influencer_id = s.influencer_id
)
SELECT c.campaign_id, c.campaign_name, p.product_name,
       COALESCE(SUM(t.order_count), 0) AS order_count,
       COALESCE(SUM(t.total_quantity), 0) AS total_quantity,
       COALESCE(SUM(t.total_sales), 0) AS total_sales,
       COALESCE(SUM(t.commission), 0) AS estimated_commission,
       COALESCE(SUM(t.total_sales - t.commission), 0) AS balance_after_commission
FROM campaign AS c
JOIN product AS p ON p.product_id = c.product_id
LEFT JOIN participation_totals AS t ON t.campaign_id = c.campaign_id
WHERE (%(seller_id)s::integer IS NULL OR c.seller_id=%(seller_id)s::integer)
GROUP BY c.campaign_id, c.campaign_name, p.product_name, c.start_date
ORDER BY total_sales DESC, c.start_date DESC, c.campaign_id;

