-- Raw import of fact_promo (ADR 0007/B): exact copy of the source file as text.
-- No keys, no uniqueness, no checks: duplicates and malformed values are kept
-- and reported by the quality layer (T04). Only the lineage columns are required.
CREATE TABLE raw.fact_promo (
    promo_id              VARCHAR,
    customer_id           VARCHAR,
    sku_id                VARCHAR,
    start_date            VARCHAR,
    end_date              VARCHAR,
    mechanic              VARCHAR,
    depth_pct             VARCHAR,
    funding_per_unit_eur  VARCHAR,
    source_file           VARCHAR   NOT NULL,
    source_row            BIGINT    NOT NULL,
    file_sha256           VARCHAR   NOT NULL,
    ingested_at           TIMESTAMP NOT NULL
);
