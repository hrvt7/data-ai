-- L03 referenciamegoldás: többször szereplő számlasor-azonosítók a nyers exportban
SELECT
    invoice_line_id,
    COUNT(*) AS row_count
FROM raw.fact_sell_in
GROUP BY invoice_line_id
HAVING COUNT(*) > 1
ORDER BY invoice_line_id
