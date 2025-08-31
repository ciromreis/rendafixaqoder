-- Enhanced Database Schema for Brazilian Fixed Income Investment Management System
-- This schema supports comprehensive investment analysis, market data integration,
-- and regulatory compliance for Brazilian fixed income instruments

-- Enable UUID extension
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Drop tables if they exist (for clean recreation)
DROP TABLE IF EXISTS audit_events CASCADE;
DROP TABLE IF EXISTS calculation_snapshots CASCADE;
DROP TABLE IF EXISTS cashflows CASCADE;
DROP TABLE IF EXISTS user_rate_projections CASCADE;
DROP TABLE IF EXISTS iof_decay_schedule CASCADE;
DROP TABLE IF EXISTS ir_brackets CASCADE;
DROP TABLE IF EXISTS interest_rate_curves CASCADE;
DROP TABLE IF EXISTS inflation_indices CASCADE;
DROP TABLE IF EXISTS calendar_br CASCADE;
DROP TABLE IF EXISTS investments CASCADE;
DROP TABLE IF EXISTS rate_types CASCADE;
DROP TABLE IF EXISTS asset_types CASCADE;
DROP TABLE IF EXISTS distributors CASCADE;
DROP TABLE IF EXISTS issuers CASCADE;
DROP TABLE IF EXISTS users CASCADE;

-- Drop custom types if they exist
DROP TYPE IF EXISTS audit_action CASCADE;
DROP TYPE IF EXISTS cashflow_type CASCADE;
DROP TYPE IF EXISTS reference_index CASCADE;
DROP TYPE IF EXISTS tax_regime CASCADE;

-- =============================================================================
-- 1. CORE USER AND ENTITY TABLES
-- =============================================================================

-- Users table with investment preferences
CREATE TABLE users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email VARCHAR(255) UNIQUE NOT NULL,
    full_name VARCHAR(255),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    risk_profile JSONB DEFAULT '{"risk_tolerance": "medium", "investment_horizon": "medium"}'::jsonb,
    timezone TEXT DEFAULT 'America/Sao_Paulo'
);

COMMENT ON TABLE users IS 'User profiles including authentication and investment preferences';
COMMENT ON COLUMN users.risk_profile IS 'JSON object storing risk tolerance, investment horizon, and other preferences';

-- Issuers (banks, government, corporations)
CREATE TABLE issuers (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    cnpj CHAR(14) UNIQUE NOT NULL,
    name VARCHAR(255) NOT NULL,
    rating_agency VARCHAR(50),
    rating_value VARCHAR(10),
    regulatory_status VARCHAR(50) DEFAULT 'active',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

COMMENT ON TABLE issuers IS 'Banks, government, and corporations issuing fixed income products';
COMMENT ON COLUMN issuers.cnpj IS 'Brazilian company registration number (CPF for individuals, CNPJ for companies)';

-- Distributors (brokerages, banks, fintechs)
CREATE TABLE distributors (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(255) NOT NULL,
    platform_fee_bps INTEGER DEFAULT 0,
    custody_fee_bps INTEGER DEFAULT 20,
    min_investment DECIMAL(15,2),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

COMMENT ON TABLE distributors IS 'Brokerages, banks, or fintechs distributing investments (XP, BTG, Nubank, etc.)';
COMMENT ON COLUMN distributors.platform_fee_bps IS 'Platform fee in basis points (1 bp = 0.01%)';
COMMENT ON COLUMN distributors.custody_fee_bps IS 'Custody fee in basis points (default 0.2% annually = 20 bps)';

-- =============================================================================
-- 2. INVESTMENT CLASSIFICATION AND RULES
-- =============================================================================

-- Tax regime enumeration
CREATE TYPE tax_regime AS ENUM ('regressive_ir', 'tax_free', 'exempt', 'fixed_rate');

-- Asset types with fiscal and liquidity characteristics
CREATE TABLE asset_types (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(100) NOT NULL UNIQUE, -- CDB, LCI, LCA, Tesouro Prefixado, etc.
    description TEXT,
    tax_regime tax_regime NOT NULL,
    is_tax_exempt BOOLEAN GENERATED ALWAYS AS (
        tax_regime IN ('tax_free', 'exempt')
    ) STORED,
    liquidity_days INTEGER DEFAULT 1,
    requires_inflation BOOLEAN DEFAULT FALSE,
    has_coupons BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

COMMENT ON TABLE asset_types IS 'Investment categories with fiscal rules and characteristics';
COMMENT ON COLUMN asset_types.tax_regime IS 'Tax treatment: regressive_ir, tax_free, exempt, fixed_rate';
COMMENT ON COLUMN asset_types.requires_inflation IS 'Whether this asset type requires inflation data (IPCA+, IGP-M+)';
COMMENT ON COLUMN asset_types.has_coupons IS 'Whether this asset type can have intermediate coupon payments';

-- Rate type enumeration
CREATE TYPE reference_index AS ENUM ('SELIC', 'CDI', 'IPCA', 'IGP-M', 'PRE_FIXED', 'NA');

-- Rate types with calculation rules
CREATE TABLE rate_types (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(100) NOT NULL,
    reference_index reference_index NOT NULL,
    compound_base INTEGER NOT NULL CHECK (compound_base IN (252, 365)),
    calc_json JSONB DEFAULT '{}'::jsonb,
    description TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

COMMENT ON TABLE rate_types IS 'Rate indexing logic and calculation rules for different investment types';
COMMENT ON COLUMN rate_types.compound_base IS 'Days in year for compounding: 252 (business days) or 365 (calendar days)';
COMMENT ON COLUMN rate_types.calc_json IS 'JSON object with calculation formula and parameters';

-- =============================================================================
-- 3. CORE INVESTMENT RECORDS
-- =============================================================================

-- Main investments table
CREATE TABLE investments (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    issuer_id UUID REFERENCES issuers(id),
    distributor_id UUID REFERENCES distributors(id),
    asset_type_id UUID NOT NULL REFERENCES asset_types(id),
    rate_type_id UUID NOT NULL REFERENCES rate_types(id),

    -- Investment terms
    invested_amount DECIMAL(15,2) NOT NULL CHECK (invested_amount > 0),
    investment_date DATE NOT NULL,
    maturity_date DATE NOT NULL,
    days_to_maturity INTEGER GENERATED ALWAYS AS ((maturity_date - investment_date)) STORED,

    -- Rate terms
    nominal_rate DECIMAL(10,6), -- For pre-fixed (e.g., 12.5% annually)
    reference_rate DECIMAL(10,6), -- For post-fixed (e.g., 105% of CDI)
    additional_rate DECIMAL(10,6), -- For IPCA+ (e.g., IPCA + 5.5%)

    -- Customization and metadata
    custom_selic_path BOOLEAN DEFAULT FALSE, -- If user provided SELIC projections
    notes TEXT,

    -- Timestamps
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),

    -- Constraints
    CONSTRAINT valid_investment_period CHECK (maturity_date > investment_date)
);

COMMENT ON TABLE investments IS 'Core investment records with full terms for calculation engine';
COMMENT ON COLUMN investments.nominal_rate IS 'Fixed rate for pre-fixed investments (as decimal, e.g., 0.125 for 12.5%)';
COMMENT ON COLUMN investments.reference_rate IS 'Percentage of reference rate (e.g., 1.05 for 105% of CDI)';
COMMENT ON COLUMN investments.additional_rate IS 'Additional rate for inflation-linked investments (e.g., 0.055 for +5.5%)';

-- =============================================================================
-- 4. CASHFLOW AND PAYMENT SCHEDULE
-- =============================================================================

-- Cashflow types
CREATE TYPE cashflow_type AS ENUM ('coupon', 'amortization', 'redemption', 'iof', 'income_tax');

-- Cashflows table for complex instruments
CREATE TABLE cashflows (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    investment_id UUID NOT NULL REFERENCES investments(id) ON DELETE CASCADE,
    date DATE NOT NULL,
    type cashflow_type NOT NULL,
    amount DECIMAL(15,2) NOT NULL,
    description TEXT,

    -- For tax clock resets (Article 68, RIR/2018)
    ir_start_date DATE, -- When this cashflow starts its own IR clock
    ir_days INTEGER GENERATED ALWAYS AS (
        CASE WHEN ir_start_date IS NOT NULL THEN (date - ir_start_date) ELSE NULL END
    ) STORED,

    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),

    UNIQUE(investment_id, date, type)
);

COMMENT ON TABLE cashflows IS 'Coupon and redemption schedule for complex instruments (Tesouro IPCA+, Debêntures)';
COMMENT ON COLUMN cashflows.ir_start_date IS 'Date when IR clock starts for this specific cashflow (for coupon tax calculations)';

-- =============================================================================
-- 5. ECONOMIC DATA AND MARKET RATES
-- =============================================================================

-- Inflation indices (IPCA, IGP-M)
CREATE TABLE inflation_indices (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    index_name VARCHAR(50) NOT NULL CHECK (index_name IN ('IPCA', 'IGP-M')),
    date DATE NOT NULL,
    monthly_rate DECIMAL(10,6), -- e.g., 0.87% = 0.0087
    accumulated_rate DECIMAL(10,6), -- Year-to-date accumulation
    is_projection BOOLEAN DEFAULT FALSE,
    source VARCHAR(50), -- 'IBGE', 'Focus Survey', 'User'
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),

    UNIQUE(index_name, date)
);

COMMENT ON TABLE inflation_indices IS 'IPCA and IGP-M monthly data with projections from BCB Focus Survey';

-- Interest rate curves (SELIC, CDI, Over)
CREATE TABLE interest_rate_curves (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    rate_type reference_index NOT NULL,
    date DATE NOT NULL,
    annual_rate DECIMAL(10,6) NOT NULL, -- e.g., 11.75% = 0.1175
    daily_rate DECIMAL(15,10) GENERATED ALWAYS AS (
        annual_rate / CASE 
            WHEN rate_type IN ('SELIC', 'CDI') THEN 252.0 
            ELSE 365.0 
        END
    ) STORED,
    is_projection BOOLEAN DEFAULT FALSE,
    source VARCHAR(50), -- 'BACEN', 'B3', 'Focus Survey', 'User'
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),

    UNIQUE(rate_type, date)
);

COMMENT ON TABLE interest_rate_curves IS 'Daily time series for SELIC, CDI, and other reference rates';
COMMENT ON COLUMN interest_rate_curves.daily_rate IS 'Automatically calculated daily rate using appropriate base (252 or 365)';

-- User-defined rate projections for scenario analysis
CREATE TABLE user_rate_projections (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    investment_id UUID REFERENCES investments(id) ON DELETE CASCADE,
    rate_type reference_index NOT NULL,
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    projected_rates JSONB NOT NULL, -- {"2024-06-01": 0.1175, "2024-07-01": 0.1150, ...}
    confidence_level VARCHAR(20) DEFAULT 'medium', -- low, medium, high
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

COMMENT ON TABLE user_rate_projections IS 'User-defined economic projections for scenario analysis';
COMMENT ON COLUMN user_rate_projections.projected_rates IS 'Daily or monthly projected rates as JSON map';

-- =============================================================================
-- 6. TAXATION RULES AND CALCULATIONS
-- =============================================================================

-- Regressive income tax brackets
CREATE TABLE ir_brackets (
    days_to_maturity_upper_bound INTEGER PRIMARY KEY, -- ≤ this many days
    ir_rate DECIMAL(5,4) NOT NULL -- e.g., 22.5% = 0.225
);

COMMENT ON TABLE ir_brackets IS 'Regressive IR brackets based on holding period (Art. 768, RIR/2018)';

-- IOF daily decay schedule
CREATE TABLE iof_decay_schedule (
    day_number INTEGER PRIMARY KEY CHECK (day_number BETWEEN 1 AND 29),
    iof_rate DECIMAL(5,4) NOT NULL -- e.g., 96% on day 1 → 0.96
);

COMMENT ON TABLE iof_decay_schedule IS 'IOF daily decay schedule for redemptions < 30 days (Law 8.894/1994)';

-- Brazilian business calendar
CREATE TABLE calendar_br (
    date DATE PRIMARY KEY,
    is_business_day BOOLEAN NOT NULL,
    is_holiday BOOLEAN,
    holiday_name VARCHAR(100),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

COMMENT ON TABLE calendar_br IS 'Brazilian business calendar for accurate day count calculations';

-- =============================================================================
-- 7. PERFORMANCE AND AUDIT TABLES
-- =============================================================================

-- Calculation snapshots for performance
CREATE TABLE calculation_snapshots (
    investment_id UUID NOT NULL REFERENCES investments(id) ON DELETE CASCADE,
    snapshot_date DATE NOT NULL,
    gross_return DECIMAL(15,2),
    iof_amount DECIMAL(15,2),
    income_tax_amount DECIMAL(15,2),
    net_return DECIMAL(15,2),
    annualized_net_return DECIMAL(10,6),
    total_days INTEGER,
    effective_rate_type reference_index,
    used_projection BOOLEAN,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),

    PRIMARY KEY (investment_id, snapshot_date)
);

COMMENT ON TABLE calculation_snapshots IS 'Precomputed calculation results for dashboard performance';

-- Audit action enumeration
CREATE TYPE audit_action AS ENUM (
    'investment:create', 'investment:update', 'investment:delete',
    'calculation:run', 'calculation:error',
    'projection:create', 'user:login', 'user:logout'
);

-- Comprehensive audit trail
CREATE TABLE audit_events (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES users(id),
    action audit_action NOT NULL,
    entity_type VARCHAR(50), -- investments, projections, etc.
    entity_id UUID,
    payload JSONB,
    ip_address INET,
    user_agent TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

COMMENT ON TABLE audit_events IS 'Complete audit trail for regulatory compliance and troubleshooting';

-- =============================================================================
-- 8. INDEXES FOR PERFORMANCE
-- =============================================================================

-- User and investment indexes
CREATE INDEX idx_investments_user_id ON investments(user_id);
CREATE INDEX idx_investments_dates ON investments(investment_date, maturity_date);
CREATE INDEX idx_investments_asset_rate ON investments(asset_type_id, rate_type_id);

-- Time-series indexes
CREATE INDEX idx_cashflows_investment_date ON cashflows(investment_id, date);
CREATE INDEX idx_inflation_date ON inflation_indices(date);
CREATE INDEX idx_inflation_projection ON inflation_indices(index_name, is_projection);
CREATE INDEX idx_rates_date_type ON interest_rate_curves(date, rate_type);
CREATE INDEX idx_rates_projection ON interest_rate_curves(rate_type, is_projection);

-- Performance indexes
CREATE INDEX idx_snapshots_date ON calculation_snapshots(snapshot_date DESC);
CREATE INDEX idx_audit_user_action ON audit_events(user_id, action, created_at DESC);

-- =============================================================================
-- 9. INITIAL DATA POPULATION
-- =============================================================================

-- Insert standard Brazilian asset types
INSERT INTO asset_types (name, tax_regime, description, requires_inflation, has_coupons) VALUES
('CDB', 'regressive_ir', 'Certificado de Depósito Bancário', FALSE, FALSE),
('LCI', 'tax_free', 'Letra de Crédito Imobiliário', FALSE, FALSE),
('LCA', 'tax_free', 'Letra de Crédito do Agronegócio', FALSE, FALSE),
('Tesouro SELIC', 'regressive_ir', 'Título público indexado à SELIC', FALSE, FALSE),
('Tesouro IPCA+', 'regressive_ir', 'Título público indexado ao IPCA + taxa fixa', TRUE, TRUE),
('Tesouro Prefixado', 'regressive_ir', 'Título público com taxa fixa', FALSE, TRUE),
('Debênture', 'regressive_ir', 'Título corporativo de dívida', FALSE, TRUE),
('Debênture Incentivada', 'tax_free', 'Debênture com incentivo fiscal (Lei 12.431/2011)', FALSE, TRUE),
('CRI', 'tax_free', 'Certificado de Recebíveis Imobiliários', FALSE, TRUE),
('CRA', 'tax_free', 'Certificado de Recebíveis do Agronegócio', FALSE, TRUE),
('FIDC', 'regressive_ir', 'Fundo de Investimento em Direitos Creditórios', FALSE, FALSE),
('Poupança', 'tax_free', 'Caderneta de Poupança', FALSE, FALSE),
('RDB', 'regressive_ir', 'Recibo de Depósito Bancário', FALSE, FALSE);

-- Insert standard rate types
INSERT INTO rate_types (name, reference_index, compound_base, calc_json, description) VALUES
('Pré-Fixado', 'PRE_FIXED', 365, '{"formula": "P*(1+r)^t", "type": "fixed"}', 'Taxa fixa anual'),
('Pós-Fixado (CDI)', 'CDI', 252, '{"formula": "P*(1+cdi_rate*spread)^t", "type": "indexed"}', 'Percentual do CDI'),
('Pós-Fixado (SELIC)', 'SELIC', 252, '{"formula": "P*(1+selic_rate)^t", "type": "indexed"}', 'Taxa SELIC'),
('IPCA+', 'IPCA', 365, '{"formula": "P*(1+ipca)*(1+fixed_rate)^t", "type": "inflation_indexed"}', 'IPCA + taxa fixa'),
('IGP-M+', 'IGP-M', 365, '{"formula": "P*(1+igpm)*(1+fixed_rate)^t", "type": "inflation_indexed"}', 'IGP-M + taxa fixa');

-- Insert regressive IR brackets (current Brazilian law)
INSERT INTO ir_brackets (days_to_maturity_upper_bound, ir_rate) VALUES
(180, 0.225),  -- 22.5% for ≤ 180 days
(360, 0.200),  -- 20.0% for 181-360 days  
(720, 0.175),  -- 17.5% for 361-720 days
(9999, 0.150); -- 15.0% for > 720 days

-- Insert IOF decay schedule (current Brazilian law)
INSERT INTO iof_decay_schedule (day_number, iof_rate) VALUES
(1, 0.96), (2, 0.93), (3, 0.90), (4, 0.87), (5, 0.84),
(6, 0.81), (7, 0.78), (8, 0.75), (9, 0.72), (10, 0.69),
(11, 0.66), (12, 0.63), (13, 0.60), (14, 0.57), (15, 0.54),
(16, 0.51), (17, 0.48), (18, 0.45), (19, 0.42), (20, 0.39),
(21, 0.36), (22, 0.33), (23, 0.30), (24, 0.27), (25, 0.24),
(26, 0.21), (27, 0.18), (28, 0.15), (29, 0.03);

-- =============================================================================
-- 10. TRIGGERS AND AUTOMATIC UPDATES
-- =============================================================================

-- Function to update timestamps
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ language 'plpgsql';

-- Apply update triggers
CREATE TRIGGER update_users_updated_at BEFORE UPDATE ON users 
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_investments_updated_at BEFORE UPDATE ON investments 
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_user_rate_projections_updated_at BEFORE UPDATE ON user_rate_projections 
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

-- =============================================================================
-- 11. VIEWS FOR COMMON QUERIES
-- =============================================================================

-- View for complete investment information
CREATE VIEW vw_investment_details AS
SELECT 
    i.*,
    at.name as asset_type_name,
    at.tax_regime,
    at.is_tax_exempt,
    rt.name as rate_type_name,
    rt.reference_index,
    rt.compound_base,
    u.email as user_email,
    iss.name as issuer_name,
    iss.rating_value as issuer_rating,
    d.name as distributor_name
FROM investments i
LEFT JOIN asset_types at ON i.asset_type_id = at.id
LEFT JOIN rate_types rt ON i.rate_type_id = rt.id
LEFT JOIN users u ON i.user_id = u.id
LEFT JOIN issuers iss ON i.issuer_id = iss.id
LEFT JOIN distributors d ON i.distributor_id = d.id;

-- View for portfolio summary by user
CREATE VIEW vw_portfolio_summary AS
SELECT 
    user_id,
    COUNT(*) as total_investments,
    SUM(invested_amount) as total_invested,
    AVG(CASE WHEN nominal_rate IS NOT NULL THEN nominal_rate END) as avg_nominal_rate,
    MIN(investment_date) as earliest_investment,
    MAX(maturity_date) as latest_maturity
FROM investments
GROUP BY user_id;

-- =============================================================================
-- SCHEMA VALIDATION AND COMMENTS
-- =============================================================================

COMMENT ON SCHEMA public IS 'Enhanced Brazilian Fixed Income Investment Management Schema v2.0';

-- End of Schema