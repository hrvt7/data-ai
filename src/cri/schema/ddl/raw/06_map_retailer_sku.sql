-- Raw import of map_retailer_sku (ADR 0007/B): exact copy of the source file as text.
-- No keys, no uniqueness, no checks: duplicates and malformed values are kept
-- and reported by the quality layer (T04). Only the lineage columns are required.
CREATE TABLE raw.map_retailer_sku (
    customer_id        VARCHAR,
    retailer_sku_code  VARCHAR,
    sku_id             VARCHAR,
    source_file        VARCHAR   NOT NULL,
    source_row         BIGINT    NOT NULL,
    file_sha256        VARCHAR   NOT NULL,
    ingested_at        TIMESTAMP NOT NULL
);
