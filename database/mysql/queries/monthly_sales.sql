SELECT DATE_FORMAT(sale_date, '%Y-%m') AS sale_month,
       COUNT(*) AS order_count, SUM(quantity) AS total_quantity,
       SUM(sales_amount) AS total_sales
FROM v_sale
WHERE (@start_date IS NULL OR sale_date >= @start_date)
  AND (@seller_id IS NULL OR campaign_id IN (SELECT campaign_id FROM campaign WHERE seller_id=@seller_id))
  AND (@end_date IS NULL OR sale_date <= @end_date)
GROUP BY DATE_FORMAT(sale_date, '%Y-%m')
ORDER BY sale_month;

