WITH campaign_totals AS (
    SELECT campaign_id, SUM(quantity) AS total_quantity,
           SUM(sales_amount) AS total_sales
    FROM v_sale
    WHERE (%(start_date)s::date IS NULL OR sale_date >= %(start_date)s::date)
      AND (%(seller_id)s::integer IS NULL OR campaign_id IN (SELECT campaign_id FROM campaign WHERE seller_id=%(seller_id)s::integer))
      AND (%(end_date)s::date IS NULL OR sale_date <= %(end_date)s::date)
    GROUP BY campaign_id
)
SELECT p.product_id, p.product_name, COUNT(c.campaign_id) AS campaign_count,
       COALESCE(SUM(s.total_quantity), 0) AS total_quantity,
       COALESCE(SUM(s.total_sales), 0) AS total_sales
FROM product AS p
LEFT JOIN campaign AS c ON c.product_id = p.product_id
LEFT JOIN campaign_totals AS s ON s.campaign_id = c.campaign_id
WHERE (%(seller_id)s::integer IS NULL OR p.seller_id=%(seller_id)s::integer)
GROUP BY p.product_id, p.product_name
ORDER BY total_sales DESC, p.product_id;

