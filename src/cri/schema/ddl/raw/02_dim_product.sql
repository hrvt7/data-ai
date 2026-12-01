-- Raw import of dim_product (ADR 0007/B): exact copy of the source file as text.
-- No keys, no uniqueness, no checks: duplicates and malformed values are kept
-- and reported by the quality layer (T04). Only the lineage columns are required.
CREATE TABLE raw.dim_product (
    sku_id       VARCHAR,
    ean          VARCHAR,
    sku_name     VARCHAR,
    brand        VARCHAR,
    category     VARCHAR,
    segment      VARCHAR,
    pack_size_g  VARCHAR,
    pack_type    VARCHAR,
    price_tier   VARCHAR,
    launch_date  VARCHAR,
    delist_date  VARCHAR,
    source_file  VARCHAR   NOT NULL,
    source_row   BIGINT    NOT NULL,
    file_sha256  VARCHAR   NOT NULL,
    ingested_at  TIMESTAMP NOT NULL
);
