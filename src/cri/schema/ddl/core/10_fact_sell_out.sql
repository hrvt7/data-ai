-- Retailer sell-out (EPOS), weekly, with the retailer's own article code.
CREATE TABLE core.fact_sell_out (
    customer_id          VARCHAR        NOT NULL,
    retailer_sku_code    VARCHAR        NOT NULL,
    week_start           DATE           NOT NULL REFERENCES core.dim_calendar (date_key),
    units_sold           INTEGER        NOT NULL CHECK (units_sold >= 0),
    sales_value_eur      DECIMAL(18, 2) NOT NULL CHECK (sales_value_eur >= 0),
    avg_shelf_price_eur  DECIMAL(18, 4) CHECK (avg_shelf_price_eur IS NULL
                                               OR avg_shelf_price_eur > 0),
    promo_flag           BOOLEAN        NOT NULL,
    PRIMARY KEY (customer_id, retailer_sku_code, week_start),
    FOREIGN KEY (customer_id, retailer_sku_code)
        REFERENCES core.map_retailer_sku (customer_id, retailer_sku_code)
);
