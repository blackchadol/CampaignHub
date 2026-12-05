SELECT TO_CHAR(sale_date, 'YYYY-MM') AS sale_month,
       COUNT(*) AS order_count, SUM(quantity) AS total_quantity,
       SUM(sales_amount) AS total_sales
FROM v_sale
WHERE (%(start_date)s::date IS NULL OR sale_date >= %(start_date)s::date)
  AND (%(seller_id)s::integer IS NULL OR campaign_id IN (SELECT campaign_id FROM campaign WHERE seller_id=%(seller_id)s::integer))
  AND (%(end_date)s::date IS NULL OR sale_date <= %(end_date)s::date)
GROUP BY TO_CHAR(sale_date, 'YYYY-MM')
ORDER BY sale_month;

