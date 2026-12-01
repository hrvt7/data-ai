-- Off-invoice terms: annual bonus, listing fees, marketing support, payment discount.
-- Amounts are costs for the manufacturer, stored as positive values.
CREATE TABLE core.fact_off_invoice (
    off_invoice_id    VARCHAR        PRIMARY KEY,
    customer_id       VARCHAR        NOT NULL REFERENCES core.dim_customer (customer_id),
    term_type         VARCHAR        NOT NULL CHECK (term_type IN (
        'annual_bonus', 'listing_fee', 'marketing_support', 'payment_discount')),
    period_start      DATE           NOT NULL,
    period_end        DATE           NOT NULL,
    amount            DECIMAL(18, 2) NOT NULL CHECK (amount >= 0),
    currency          VARCHAR        NOT NULL CHECK (regexp_full_match(currency, '[A-Z]{3}')),
    -- Enrichment added when loading into core (ADR 0007/C):
    amount_eur        DECIMAL(18, 2) NOT NULL,
    fx_rate_used      DECIMAL(18, 6) NOT NULL CHECK (fx_rate_used > 0),
    fx_rate_source    VARCHAR        NOT NULL,
    allocation_basis  VARCHAR        NOT NULL
        CHECK (allocation_basis IN ('net_invoice', 'units', 'sku_specific')),
    sku_id            VARCHAR        REFERENCES core.dim_product (sku_id),
    CHECK (period_end >= period_start),
    CHECK (allocation_basis <> 'sku_specific' OR sku_id IS NOT NULL),
    CHECK (abs(amount_eur - amount * fx_rate_used) <= 0.005),
    CHECK (currency <> 'EUR' OR fx_rate_used = 1)
);
