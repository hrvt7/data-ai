-- Raw import of fact_sell_in (ADR 0007/B): exact copy of the source file as text.
-- No keys, no uniqueness, no checks: duplicates and malformed values are kept
-- and reported by the quality layer (T04). Only the lineage columns are required.
CREATE TABLE raw.fact_sell_in (
    invoice_line_id            VARCHAR,
    invoice_id                 VARCHAR,
    document_type              VARCHAR,
    reference_invoice_line_id  VARCHAR,
    invoice_date               VARCHAR,
    customer_id                VARCHAR,
    sku_id                     VARCHAR,
    quantity_units             VARCHAR,
    invoice_unit_price         VARCHAR,
    gross_amount               VARCHAR,
    on_invoice_discount        VARCHAR,
    net_invoice_amount         VARCHAR,
    currency                   VARCHAR,
    promo_id                   VARCHAR,
    source_file                VARCHAR   NOT NULL,
    source_row                 BIGINT    NOT NULL,
    file_sha256                VARCHAR   NOT NULL,
    ingested_at                TIMESTAMP NOT NULL
);
