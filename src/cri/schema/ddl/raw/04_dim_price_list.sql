-- Raw import of dim_price_list (ADR 0007/B): exact copy of the source file as text.
-- No keys, no uniqueness, no checks: duplicates and malformed values are kept
-- and reported by the quality layer (T04). Only the lineage columns are required.
CREATE TABLE raw.dim_price_list (
    sku_id          VARCHAR,
    valid_from      VARCHAR,
    valid_to        VARCHAR,
    list_price_eur  VARCHAR,
    source_file     VARCHAR   NOT NULL,
    source_row      BIGINT    NOT NULL,
    file_sha256     VARCHAR   NOT NULL,
    ingested_at     TIMESTAMP NOT NULL
);
