-- Promotion calendar: one row per promotion x customer x SKU.
CREATE TABLE core.fact_promo (
    promo_id              VARCHAR        PRIMARY KEY,
    customer_id           VARCHAR        NOT NULL REFERENCES core.dim_customer (customer_id),
    sku_id                VARCHAR        NOT NULL REFERENCES core.dim_product (sku_id),
    start_date            DATE           NOT NULL,
    end_date              DATE           NOT NULL,
    mechanic              VARCHAR        NOT NULL
        CHECK (mechanic IN ('pct_off', 'multibuy', 'display')),
    depth_pct             DECIMAL(5, 4)  NOT NULL CHECK (depth_pct BETWEEN 0 AND 0.6),
    funding_per_unit_eur  DECIMAL(18, 4) NOT NULL CHECK (funding_per_unit_eur >= 0),
    CHECK (end_date >= start_date)
);
