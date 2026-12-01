-- L02 referenciamegoldás: számlasorok a listaár alatt, eltéréssel
SELECT
    invoice_line_id,
    customer_id,
    list_price_eur - invoice_unit_price_eur AS price_gap_eur,
    (list_price_eur - invoice_unit_price_eur) * quantity_units AS price_gap_total_eur
FROM fact_sell_in
WHERE document_type = 'invoice'
    AND invoice_unit_price_eur < list_price_eur
ORDER BY invoice_line_id
