-- L01 referenciamegoldás: nettó árbevétel eredeti pénznemenként
SELECT
    currency,
    SUM(net_invoice_amount) AS net_invoice_amount
FROM fact_sell_in
GROUP BY currency
ORDER BY currency
