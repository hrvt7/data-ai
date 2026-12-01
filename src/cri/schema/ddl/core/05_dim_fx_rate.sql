-- Fixed monthly exchange rates (ADR 0007/C). eur_per_unit = EUR value of 1 unit of currency.
-- EUR itself is stored with rate 1 so that every conversion uses the same path.
CREATE TABLE core.dim_fx_rate (
    currency        VARCHAR        NOT NULL CHECK (regexp_full_match(currency, '[A-Z]{3}')),
    month           DATE           NOT NULL CHECK (month = date_trunc('month', month)),
    eur_per_unit    DECIMAL(18, 6) NOT NULL CHECK (eur_per_unit > 0),
    fx_rate_source  VARCHAR        NOT NULL,
    PRIMARY KEY (currency, month),
    CHECK (currency <> 'EUR' OR eur_per_unit = 1)
);
