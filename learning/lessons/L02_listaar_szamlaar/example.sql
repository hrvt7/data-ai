-- L02 példa: a C01 vevő számlasorai, a nettó egységárral
SELECT
    invoice_line_id,
    quantity_units,
    net_invoice_amount_eur,
    net_invoice_amount_eur / quantity_units AS net_unit_price_eur
FROM fact_sell_in
WHERE customer_id = 'C01'
ORDER BY invoice_line_id
