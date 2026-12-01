-- Customer dimension: retailers, wholesalers, export customers.
CREATE TABLE core.dim_customer (
    customer_id       VARCHAR PRIMARY KEY,
    customer_name     VARCHAR NOT NULL,
    retailer_group    VARCHAR NOT NULL,
    channel           VARCHAR NOT NULL
        CHECK (channel IN ('grocery', 'discount', 'drugstore', 'wholesale', 'export')),
    country           VARCHAR NOT NULL CHECK (regexp_full_match(country, '[A-Z]{2}')),
    invoice_currency  VARCHAR NOT NULL CHECK (regexp_full_match(invoice_currency, '[A-Z]{3}'))
);
