-- Raw import of dim_customer (ADR 0007/B): exact copy of the source file as text.
-- No keys, no uniqueness, no checks: duplicates and malformed values are kept
-- and reported by the quality layer (T04). Only the lineage columns are required.
CREATE TABLE raw.dim_customer (
    customer_id       VARCHAR,
    customer_name     VARCHAR,
    retailer_group    VARCHAR,
    channel           VARCHAR,
    country           VARCHAR,
    invoice_currency  VARCHAR,
    source_file       VARCHAR   NOT NULL,
    source_row        BIGINT    NOT NULL,
    file_sha256       VARCHAR   NOT NULL,
    ingested_at       TIMESTAMP NOT NULL
);
