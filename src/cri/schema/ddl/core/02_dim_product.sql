-- Product (SKU) dimension.
CREATE TABLE core.dim_product (
    sku_id       VARCHAR  PRIMARY KEY,
    ean          VARCHAR,
    sku_name     VARCHAR  NOT NULL,
    brand        VARCHAR  NOT NULL,
    category     VARCHAR  NOT NULL,
    segment      VARCHAR  NOT NULL,
    pack_size_g  INTEGER  NOT NULL CHECK (pack_size_g > 0),
    pack_type    VARCHAR  NOT NULL,
    price_tier   VARCHAR  NOT NULL CHECK (price_tier IN ('value', 'core', 'premium')),
    launch_date  DATE     NOT NULL,
    delist_date  DATE,
    CHECK (delist_date IS NULL OR delist_date >= launch_date)
);
