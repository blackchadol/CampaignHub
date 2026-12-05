WITH participation_sales AS (
    SELECT campaign_id, influencer_id, COUNT(*) AS order_count,
           SUM(quantity) AS total_quantity, SUM(sales_amount) AS total_sales
    FROM v_sale
    WHERE (%(start_date)s::date IS NULL OR sale_date >= %(start_date)s::date)
      AND (%(seller_id)s::integer IS NULL OR campaign_id IN (SELECT campaign_id FROM campaign WHERE seller_id=%(seller_id)s::integer))
      AND (%(end_date)s::date IS NULL OR sale_date <= %(end_date)s::date)
    GROUP BY campaign_id, influencer_id
)
SELECT i.influencer_id, i.name, COUNT(ci.campaign_id) AS campaign_count,
       COALESCE(SUM(s.order_count), 0) AS order_count,
       COALESCE(SUM(s.total_quantity), 0) AS total_quantity,
       COALESCE(SUM(s.total_sales), 0) AS total_sales,
       COALESCE(SUM(ROUND(s.total_sales * ci.commission_rate / 100, 0)), 0)
           AS estimated_commission
FROM influencer AS i
LEFT JOIN campaign_influencer AS ci ON ci.influencer_id = i.influencer_id
LEFT JOIN participation_sales AS s
  ON s.campaign_id = ci.campaign_id AND s.influencer_id = ci.influencer_id
WHERE (%(seller_id)s::integer IS NULL OR i.seller_id=%(seller_id)s::integer)
GROUP BY i.influencer_id, i.name
ORDER BY total_sales DESC, i.influencer_id;
-- campaign_count counts all registered relationships, including cancelled ones.
-- Rates vary per campaign: show ci.commission_rate in the participation detail,
-- never multiply the influencer's entire revenue by one arbitrary rate.

