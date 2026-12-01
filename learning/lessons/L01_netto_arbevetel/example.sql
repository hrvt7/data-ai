-- L01 példa: nettó árbevétel vevőnként (EUR-ban)
SELECT
    customer_id,
    SUM(net_invoice_amount_eur) AS net_invoice_amount_eur
FROM fact_sell_in
GROUP BY customer_id
ORDER BY customer_id
