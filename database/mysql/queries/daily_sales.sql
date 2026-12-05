SELECT sale_date, COUNT(*) AS order_count, SUM(quantity) AS total_quantity,
       SUM(sales_amount) AS total_sales
FROM v_sale
WHERE (@start_date IS NULL OR sale_date >= @start_date)
  AND (@seller_id IS NULL OR campaign_id IN (SELECT campaign_id FROM campaign WHERE seller_id=@seller_id))
  AND (@end_date IS NULL OR sale_date <= @end_date)
GROUP BY sale_date
ORDER BY sale_date;
