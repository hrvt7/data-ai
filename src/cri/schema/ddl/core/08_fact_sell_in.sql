-- Invoice lines (sell-in), validated layer. ADR 0007 rules enforced here per row:
--   A) gross_amount = invoice_unit_price x quantity_units (never from list price);
--      list price and its variance are stored next to the invoice price, in EUR.
--   C) original amounts and currency are kept; *_eur values use a fixed monthly rate.
--   D) document_type: invoice (quantity > 0, no reference) or credit_note
--      (quantity < 0, references an existing invoice line).
-- Cross-row rules (credit note not larger than the original line, which rate is the
-- right one for the month) are Pandera contracts (T04).
CREATE TABLE core.fact_sell_in (
    invoice_line_id            BIGINT         PRIMARY KEY,
    invoice_id                 VARCHAR        NOT NULL,
    document_type              VARCHAR        NOT NULL
        CHECK (document_type IN ('invoice', 'credit_note')),
    reference_invoice_line_id  BIGINT         REFERENCES core.fact_sell_in (invoice_line_id),
    invoice_date               DATE           NOT NULL REFERENCES core.dim_calendar (date_key),
    customer_id                VARCHAR        NOT NULL REFERENCES core.dim_customer (customer_id),
    sku_id                     VARCHAR        NOT NULL REFERENCES core.dim_product (sku_id),
    quantity_units             INTEGER        NOT NULL,
    invoice_unit_price         DECIMAL(18, 4) NOT NULL CHECK (invoice_unit_price > 0),
    gross_amount               DECIMAL(18, 2) NOT NULL,
    on_invoice_discount        DECIMAL(18, 2) NOT NULL,
    net_invoice_amount         DECIMAL(18, 2) NOT NULL,
    currency                   VARCHAR        NOT NULL
        CHECK (regexp_full_match(currency, '[A-Z]{3}')),
    promo_id                   VARCHAR        REFERENCES core.fact_promo (promo_id),
    -- Enrichment added when loading into core (ADR 0007/A and C):
    list_price_eur             DECIMAL(18, 4) NOT NULL CHECK (list_price_eur > 0),
    invoice_unit_price_eur     DECIMAL(18, 4) NOT NULL CHECK (invoice_unit_price_eur > 0),
    list_price_variance_eur    DECIMAL(18, 4) NOT NULL,
    gross_amount_eur           DECIMAL(18, 2) NOT NULL,
    on_invoice_discount_eur    DECIMAL(18, 2) NOT NULL,
    net_invoice_amount_eur     DECIMAL(18, 2) NOT NULL,
    fx_rate_used               DECIMAL(18, 6) NOT NULL CHECK (fx_rate_used > 0),
    fx_rate_source             VARCHAR        NOT NULL,

    -- D) document type, sign of quantity and reference belong together
    CHECK (
        (document_type = 'invoice' AND quantity_units > 0
            AND reference_invoice_line_id IS NULL)
        OR (document_type = 'credit_note' AND quantity_units < 0
            AND reference_invoice_line_id IS NOT NULL)
    ),
    -- A) gross from the invoice price (0.005 tolerance for line rounding)
    CHECK (abs(gross_amount - invoice_unit_price * quantity_units) <= 0.005),
    CHECK (net_invoice_amount = gross_amount - on_invoice_discount),
    -- discount has the same sign as gross and is never larger than it
    CHECK (
        (document_type = 'invoice' AND on_invoice_discount BETWEEN 0 AND gross_amount)
        OR (document_type = 'credit_note' AND on_invoice_discount BETWEEN gross_amount AND 0)
    ),
    -- A) list price variance, both prices in EUR
    CHECK (list_price_variance_eur = list_price_eur - invoice_unit_price_eur),
    -- C) EUR values follow from the original amount and the rate used
    CHECK (abs(invoice_unit_price_eur - invoice_unit_price * fx_rate_used) <= 0.00005),
    CHECK (abs(gross_amount_eur - gross_amount * fx_rate_used) <= 0.005),
    CHECK (abs(on_invoice_discount_eur - on_invoice_discount * fx_rate_used) <= 0.005),
    CHECK (abs(net_invoice_amount_eur - net_invoice_amount * fx_rate_used) <= 0.005),
    CHECK (currency <> 'EUR' OR fx_rate_used = 1)
);
