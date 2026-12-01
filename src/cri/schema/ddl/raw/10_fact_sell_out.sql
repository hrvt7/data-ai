-- Raw import of fact_sell_out (ADR 0007/B): exact copy of the source file as text.
-- No keys, no uniqueness, no checks: duplicates and malformed values are kept
-- and reported by the quality layer (T04). Only the lineage columns are required.
CREATE TABLE raw.fact_sell_out (
    customer_id          VARCHAR,
    retailer_sku_code    VARCHAR,
    week_start           VARCHAR,
    units_sold           VARCHAR,
    sales_value_eur      VARCHAR,
    avg_shelf_price_eur  VARCHAR,
    promo_flag           VARCHAR,
    source_file          VARCHAR   NOT NULL,
    source_row           BIGINT    NOT NULL,
    file_sha256          VARCHAR   NOT NULL,
    ingested_at          TIMESTAMP NOT NULL
);
