-- Raw import of dim_fx_rate (ADR 0007/B): exact copy of the source file as text.
-- No keys, no uniqueness, no checks: duplicates and malformed values are kept
-- and reported by the quality layer (T04). Only the lineage columns are required.
CREATE TABLE raw.dim_fx_rate (
    currency        VARCHAR,
    month           VARCHAR,
    eur_per_unit    VARCHAR,
    fx_rate_source  VARCHAR,
    source_file     VARCHAR   NOT NULL,
    source_row      BIGINT    NOT NULL,
    file_sha256     VARCHAR   NOT NULL,
    ingested_at     TIMESTAMP NOT NULL
);
