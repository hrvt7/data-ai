-- L03 példa: hány sor jött az exportban vevőnként?
SELECT
    customer_id,
    COUNT(*) AS row_count
FROM raw.fact_sell_in
GROUP BY customer_id
ORDER BY customer_id
