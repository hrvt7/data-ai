-- Load log (ADR 0021): every raw row kept out of the core layer, and why.
-- One row per (source row, reason). The raw layer is never changed; this table says
-- which raw rows the core layer leaves out, so every exclusion is traceable to its
-- source file and row. Empty when the upload has no quarantined rows.
CREATE TABLE core.load_log (
    table_name   VARCHAR NOT NULL,
    source_file  VARCHAR NOT NULL,
    source_row   BIGINT  NOT NULL,
    action       VARCHAR NOT NULL CHECK (action IN ('quarantined')),
    rule_id      VARCHAR NOT NULL,   -- quality rule id, or REF_QUARANTINED for a cascade
    reason_hu    VARCHAR NOT NULL,
    PRIMARY KEY (table_name, source_file, source_row, rule_id)
);
