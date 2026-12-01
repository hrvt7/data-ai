-- Retailers report sell-out with their own article codes; this maps them to our SKU.
CREATE TABLE core.map_retailer_sku (
    customer_id        VARCHAR NOT NULL REFERENCES core.dim_customer (customer_id),
    retailer_sku_code  VARCHAR NOT NULL,
    sku_id             VARCHAR NOT NULL REFERENCES core.dim_product (sku_id),
    PRIMARY KEY (customer_id, retailer_sku_code)
);
