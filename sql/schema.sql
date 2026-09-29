-- Institutional Equity AI: core schema (idempotent; safe to re-run)

-- 1. Companies Master Table
CREATE TABLE IF NOT EXISTS companies (
    company_id SERIAL PRIMARY KEY,
    ticker VARCHAR(20) UNIQUE NOT NULL,
    company_name VARCHAR(150) NOT NULL,
    sector VARCHAR(100) NOT NULL,
    industry VARCHAR(100),
    financial_currency VARCHAR(8) DEFAULT 'INR',  -- currency the company reports its accounts in
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 2. Financial Periods
CREATE TABLE IF NOT EXISTS financial_periods (
    period_id SERIAL PRIMARY KEY,
    company_id INT REFERENCES companies(company_id) ON DELETE CASCADE,
    fiscal_year INT NOT NULL,
    fiscal_quarter VARCHAR(5) DEFAULT 'FY',
    period_end_date DATE NOT NULL,
    shares_outstanding BIGINT,
    UNIQUE(company_id, fiscal_year, fiscal_quarter)
);

-- 3. Income Statement
CREATE TABLE IF NOT EXISTS income_statement (
    statement_id SERIAL PRIMARY KEY,
    period_id INT UNIQUE REFERENCES financial_periods(period_id) ON DELETE CASCADE,
    revenue NUMERIC(18,2),
    cost_of_good_sold NUMERIC(18,2),
    gross_profit NUMERIC(18,2),
    operating_expenses NUMERIC(18,2),
    ebitda NUMERIC(18,2),
    ebit NUMERIC(18,2),
    interest_expense NUMERIC(18,2),
    tax_expense NUMERIC(18,2),
    net_income NUMERIC(18,2)
);

-- 4. Balance Sheet
CREATE TABLE IF NOT EXISTS balance_sheet (
    statement_id SERIAL PRIMARY KEY,
    period_id INT UNIQUE REFERENCES financial_periods(period_id) ON DELETE CASCADE,
    total_assets NUMERIC(18,2),
    current_assets NUMERIC(18,2),
    cash_and_equivalents NUMERIC(18,2),
    total_liabilities NUMERIC(18,2),
    current_liabilities NUMERIC(18,2),
    total_debt NUMERIC(18,2),
    total_equity NUMERIC(18,2)
);

-- 5. Cash Flow
CREATE TABLE IF NOT EXISTS cash_flow (
    statement_id SERIAL PRIMARY KEY,
    period_id INT UNIQUE REFERENCES financial_periods(period_id) ON DELETE CASCADE,
    operating_cash_flow NUMERIC(18, 2),
    capital_expenditures NUMERIC(18, 2),
    free_cash_flow NUMERIC(18, 2),
    financing_cash_flow NUMERIC(18, 2),
    investing_cash_flow NUMERIC(18, 2)
);

-- 6. Computed Financial Metrics
CREATE TABLE IF NOT EXISTS financial_metrics (
    metric_id SERIAL PRIMARY KEY,
    period_id INT UNIQUE REFERENCES financial_periods(period_id) ON DELETE CASCADE,
    
    -- Profitability Ratios
    gross_margin NUMERIC(10, 6),
    operating_margin NUMERIC(10, 6),
    ebitda_margin NUMERIC(10, 6),
    net_margin NUMERIC(10, 6),
    roe NUMERIC(10, 6),
    roa NUMERIC(10, 6),
    roce NUMERIC(10, 6),
    
    -- Solvency & Leverage Ratios
    debt_to_equity NUMERIC(10, 6),
    debt_to_assets NUMERIC(10, 6),
    interest_coverage NUMERIC(10, 6),
    
    -- YoY Growth Metrics
    revenue_growth_yoy NUMERIC(10, 6),
    net_income_growth_yoy NUMERIC(10, 6),
    ebitda_growth_yoy NUMERIC(10, 6),
    
    -- Valuation Metrics (filled by src/features/valuation_metrics.py)
    market_cap NUMERIC(18, 2),
    pe_ratio NUMERIC(10, 4),
    pb_ratio NUMERIC(10, 4),
    ev_ebitda NUMERIC(10, 4),

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 7. Daily Prices
CREATE TABLE IF NOT EXISTS daily_prices (
    ticker VARCHAR(20) NOT NULL,
    trade_date DATE NOT NULL,
    open_price NUMERIC(12, 4),
    high_price NUMERIC(12, 4),
    low_price NUMERIC(12, 4),
    close_price NUMERIC(12, 4),
    volume BIGINT,
    PRIMARY KEY (ticker, trade_date)
);

-- 8. Company technical indicators
CREATE TABLE IF NOT EXISTS company_technical_indicators (
    indicator_id SERIAL PRIMARY KEY,
    ticker VARCHAR(20) NOT NULL,
    trade_date DATE NOT NULL,
    daily_return NUMERIC(10, 6),
    sma_20 NUMERIC(12, 4),
    sma_50 NUMERIC(12, 4),
    sma_200 NUMERIC(12, 4),
    ema_20 NUMERIC(12, 4),
    ema_50 NUMERIC(12, 4),
    ema_200 NUMERIC(12, 4),
    rsi_14 NUMERIC(10, 4),
    macd NUMERIC(10, 4),
    macd_signal NUMERIC(10, 4),
    volatility_30 NUMERIC(10, 6),
    UNIQUE (ticker, trade_date),
    FOREIGN KEY (ticker, trade_date) REFERENCES daily_prices(ticker, trade_date) ON DELETE CASCADE
);


-- 9. Pillar scores (0-100, percentile vs sector peers; see src/features/scoring.py)
CREATE TABLE IF NOT EXISTS company_scores (
    company_id INT NOT NULL REFERENCES companies(company_id) ON DELETE CASCADE,
    score_date DATE NOT NULL,
    fiscal_year INT,
    profitability_score NUMERIC(5, 2),
    growth_score NUMERIC(5, 2),
    financial_health_score NUMERIC(5, 2),
    valuation_score NUMERIC(5, 2),
    momentum_score NUMERIC(5, 2),
    overall_score NUMERIC(5, 2),
    pillars_available SMALLINT,
    piotroski_f NUMERIC(4, 2),  -- 0-9 financial-strength checklist (NULL for financial companies)
    risk_flags TEXT,            --';'-separated: negative_equity, earnings_spike, loss_making, ...
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (company_id, score_date)
);

-- 10. Snapshot: latest per-company figures for screeners / comparison (see src/features/snapshot.py)
CREATE TABLE IF NOT EXISTS company_snapshot (
    company_id INT PRIMARY KEY REFERENCES companies(company_id) ON DELETE CASCADE,
    snapshot_date DATE NOT NULL,
    fiscal_year INT,
    last_close NUMERIC(14, 4),
    prev_close NUMERIC(14, 4),
    day_change_pct NUMERIC(10, 4),
    high_52w NUMERIC(14, 4),
    low_52w NUMERIC(14, 4),
    pct_from_high_52w NUMERIC(10, 4),
    market_cap NUMERIC(20, 2),
    cap_category VARCHAR(10),
    pe_ratio NUMERIC(12, 4),
    sector_median_pe NUMERIC(12, 4),
    pb_ratio NUMERIC(12, 4),
    ev_ebitda NUMERIC(12, 4),
    fcf_yield NUMERIC(12, 6),
    eps NUMERIC(14, 4),
    book_value_ps NUMERIC(14, 4),
    roe NUMERIC(12, 6),
    roce NUMERIC(12, 6),
    roa NUMERIC(12, 6),
    debt_to_equity NUMERIC(12, 6),
    net_debt_ebitda NUMERIC(12, 4),
    interest_coverage NUMERIC(12, 4),
    current_ratio NUMERIC(12, 4),
    gross_margin NUMERIC(12, 6),
    operating_margin NUMERIC(12, 6),
    net_margin NUMERIC(12, 6),
    revenue_growth_yoy NUMERIC(12, 6),
    revenue_cagr_3y NUMERIC(12, 6),
    net_income_growth_yoy NUMERIC(12, 6),
    piotroski_f NUMERIC(4, 2),
    rsi_14 NUMERIC(10, 4),
    volatility_30 NUMERIC(10, 6),
    price_vs_sma200 NUMERIC(10, 6),
    risk_flags TEXT
);

-- Migrations for databases created before these columns were part of CREATE TABLE
ALTER TABLE financial_periods ADD COLUMN IF NOT EXISTS shares_outstanding BIGINT;
ALTER TABLE financial_metrics ADD COLUMN IF NOT EXISTS market_cap NUMERIC(18, 2);
ALTER TABLE financial_metrics ADD COLUMN IF NOT EXISTS pe_ratio NUMERIC(10, 4);
ALTER TABLE financial_metrics ADD COLUMN IF NOT EXISTS pb_ratio NUMERIC(10, 4);
ALTER TABLE financial_metrics ADD COLUMN IF NOT EXISTS ev_ebitda NUMERIC(10, 4);

ALTER TABLE company_scores ADD COLUMN IF NOT EXISTS risk_flags TEXT;
ALTER TABLE company_scores ADD COLUMN IF NOT EXISTS piotroski_f NUMERIC(4, 2);

ALTER TABLE companies ADD COLUMN IF NOT EXISTS financial_currency VARCHAR(8) DEFAULT 'INR';

-- Indexes for common access paths
CREATE INDEX IF NOT EXISTS idx_financial_periods_company ON financial_periods (company_id, period_end_date);
CREATE INDEX IF NOT EXISTS idx_daily_prices_date ON daily_prices (trade_date);
CREATE INDEX IF NOT EXISTS idx_technicals_date ON company_technical_indicators (trade_date);
