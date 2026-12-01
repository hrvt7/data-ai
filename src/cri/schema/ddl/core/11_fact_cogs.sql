-- Cost of goods sold per unit and validity period, in EUR.
-- Non-overlapping periods per SKU are a cross-row rule (Pandera, T04).
CREATE TABLE core.fact_cogs (
    sku_id             VARCHAR        NOT NULL REFERENCES core.dim_product (sku_id),
    valid_from         DATE           NOT NULL,
    valid_to           DATE,
    cogs_per_unit_eur  DECIMAL(18, 4) NOT NULL CHECK (cogs_per_unit_eur > 0),
    PRIMARY KEY (sku_id, valid_from),
    CHECK (valid_to IS NULL OR valid_to >= valid_from)
);
