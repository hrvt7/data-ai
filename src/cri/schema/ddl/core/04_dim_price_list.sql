-- List price per SKU and validity period, always in EUR.
-- Non-overlapping periods per SKU are a cross-row rule (Pandera, T04).
CREATE TABLE core.dim_price_list (
    sku_id          VARCHAR        NOT NULL REFERENCES core.dim_product (sku_id),
    valid_from      DATE           NOT NULL,
    valid_to        DATE,                                  -- NULL = open-ended
    list_price_eur  DECIMAL(18, 4) NOT NULL CHECK (list_price_eur > 0),
    PRIMARY KEY (sku_id, valid_from),
    CHECK (valid_to IS NULL OR valid_to >= valid_from)
);
