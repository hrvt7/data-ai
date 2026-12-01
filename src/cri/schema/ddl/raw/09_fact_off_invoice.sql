-- Raw import of fact_off_invoice (ADR 0007/B): exact copy of the source file as text.
-- No keys, no uniqueness, no checks: duplicates and malformed values are kept
-- and reported by the quality layer (T04). Only the lineage columns are required.
CREATE TABLE raw.fact_off_invoice (
    off_invoice_id    VARCHAR,
    customer_id       VARCHAR,
    term_type         VARCHAR,
    period_start      VARCHAR,
    period_end        VARCHAR,
    amount            VARCHAR,
    currency          VARCHAR,
    allocation_basis  VARCHAR,
    sku_id            VARCHAR,
    source_file       VARCHAR   NOT NULL,
    source_row        BIGINT    NOT NULL,
    file_sha256       VARCHAR   NOT NULL,
    ingested_at       TIMESTAMP NOT NULL
);
