"""
Enhanced Pydantic Schemas for Brazilian Fixed Income Investment API

This module provides comprehensive data validation and serialization models for:
- Investment creation and management
- Calculation results and analysis
- Portfolio management and optimization
- Market data and projections
- Risk analysis and scenario modeling
"""

from pydantic import BaseModel, Field, validator, root_validator
from typing import List, Dict, Any, Optional, Union
from decimal import Decimal
from datetime import date, datetime
from enum import Enum
import uuid


# =============================================================================
# ENUMS AND CONSTANTS
# =============================================================================

class AssetTypeEnum(str, Enum):
    """Brazilian fixed income asset types"""
    CDB = "CDB"
    LCI = "LCI"
    LCA = "LCA"
    TESOURO_SELIC = "Tesouro SELIC"
    TESOURO_IPCA = "Tesouro IPCA+"
    TESOURO_PREFIXADO = "Tesouro Prefixado"
    DEBENTURE = "Debênture"
    DEBENTURE_INCENTIVADA = "Debênture Incentivada"
    CRI = "CRI"
    CRA = "CRA"
    FIDC = "FIDC"
    POUPANCA = "Poupança"
    RDB = "RDB"


class RateTypeEnum(str, Enum):
    """Rate indexing types"""
    PRE_FIXADO = "Pré-Fixado"
    POS_FIXADO_CDI = "Pós-Fixado (CDI)"
    POS_FIXADO_SELIC = "Pós-Fixado (SELIC)"
    IPCA_PLUS = "IPCA+"
    IGP_M_PLUS = "IGP-M+"


class ReferenceIndexEnum(str, Enum):
    """Reference indices for rate calculation"""
    SELIC = "SELIC"
    CDI = "CDI"
    IPCA = "IPCA"
    IGP_M = "IGP-M"
    PRE_FIXED = "PRE_FIXED"


class TaxRegimeEnum(str, Enum):
    """Tax treatment regimes"""
    REGRESSIVE_IR = "regressive_ir"
    TAX_FREE = "tax_free"
    EXEMPT = "exempt"


class ConfidenceLevelEnum(str, Enum):
    """Confidence levels for projections"""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


# =============================================================================
# BASE MODELS
# =============================================================================

class TimestampMixin(BaseModel):
    """Mixin for timestamp fields"""
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: Optional[datetime] = None


class UUIDMixin(BaseModel):
    """Mixin for UUID fields"""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))


# =============================================================================
# INVESTMENT MODELS
# =============================================================================

class InvestmentBase(BaseModel):
    """Base investment model with common fields"""
    asset_type_name: AssetTypeEnum = Field(..., description="Type of investment")
    rate_type_name: RateTypeEnum = Field(..., description="Rate calculation method")
    invested_amount: float = Field(..., gt=0, le=1e12, description="Amount invested in BRL")
    investment_date: date = Field(..., description="Date of investment")
    maturity_date: date = Field(..., description="Maturity date")
    
    # Rate parameters
    nominal_rate: Optional[float] = Field(None, ge=0, le=1, description="Fixed rate (as decimal, e.g., 0.125 for 12.5%)")
    reference_rate: Optional[float] = Field(None, ge=0, le=5, description="Reference percentage (e.g., 1.05 for 105% CDI)")
    additional_rate: Optional[float] = Field(None, ge=0, le=1, description="Additional rate for IPCA+ (as decimal)")
    
    # Metadata
    issuer_name: Optional[str] = Field(None, max_length=255, description="Issuer name")
    distributor_name: Optional[str] = Field(None, max_length=255, description="Distributor/platform")
    notes: Optional[str] = Field(None, max_length=1000, description="Additional notes")

    @validator('maturity_date')
    def maturity_after_investment(cls, v, values):
        if 'investment_date' in values and v <= values['investment_date']:
            raise ValueError('Maturity date must be after investment date')
        return v

    @root_validator
    def validate_rate_parameters(cls, values):
        """Validate rate parameters based on asset and rate type"""
        asset_type = values.get('asset_type_name')
        rate_type = values.get('rate_type_name')
        
        if rate_type == RateTypeEnum.PRE_FIXADO:
            if not values.get('nominal_rate'):
                raise ValueError('Nominal rate is required for pre-fixed investments')
        
        elif rate_type in [RateTypeEnum.POS_FIXADO_CDI, RateTypeEnum.POS_FIXADO_SELIC]:
            if not values.get('reference_rate'):
                raise ValueError('Reference rate is required for post-fixed investments')
        
        elif rate_type == RateTypeEnum.IPCA_PLUS:
            if not values.get('additional_rate'):
                raise ValueError('Additional rate is required for IPCA+ investments')
        
        return values


class InvestmentCreateRequest(InvestmentBase):
    """Request model for creating investments"""
    custom_selic_path: bool = Field(False, description="Use custom SELIC projections")
    
    class Config:
        schema_extra = {
            "example": {
                "asset_type_name": "CDB",
                "rate_type_name": "Pós-Fixado (CDI)",
                "invested_amount": 10000.0,
                "investment_date": "2024-01-01",
                "maturity_date": "2025-01-01",
                "reference_rate": 1.05,
                "issuer_name": "Banco XYZ",
                "distributor_name": "XP Investimentos"
            }
        }


class InvestmentResponse(InvestmentBase, UUIDMixin, TimestampMixin):
    """Response model for investment data"""
    user_id: str
    days_to_maturity: int
    
    # Derived fields
    reference_index: ReferenceIndexEnum
    tax_regime: TaxRegimeEnum
    is_tax_exempt: bool
    compound_base: int = Field(description="Calendar (365) or business (252) days")


class InvestmentUpdateRequest(BaseModel):
    """Request model for updating investments"""
    invested_amount: Optional[float] = Field(None, gt=0, le=1e12)
    maturity_date: Optional[date] = None
    nominal_rate: Optional[float] = Field(None, ge=0, le=1)
    reference_rate: Optional[float] = Field(None, ge=0, le=5)
    additional_rate: Optional[float] = Field(None, ge=0, le=1)
    notes: Optional[str] = Field(None, max_length=1000)


# =============================================================================
# CALCULATION RESULT MODELS
# =============================================================================

class CashflowDetail(BaseModel):
    """Individual cashflow detail"""
    date: date
    amount: float
    type: str = Field(description="coupon, amortization, redemption")
    description: Optional[str] = None
    ir_applicable: bool = False


class TaxBreakdown(BaseModel):
    """Detailed tax calculation breakdown"""
    iof_amount: float = Field(description="IOF amount")
    iof_rate: float = Field(description="IOF rate applied")
    iof_days: int = Field(description="Days subject to IOF")
    
    income_tax_amount: float = Field(description="Income Tax amount")
    income_tax_rate: float = Field(description="IR rate applied")
    income_tax_days: int = Field(description="Days for IR calculation")
    
    total_tax: float = Field(description="Total taxes")


class CalculationMetrics(BaseModel):
    """Advanced calculation metrics"""
    gross_return: float = Field(description="Gross return before taxes")
    net_return: float = Field(description="Net return after taxes")
    annualized_gross_return: float = Field(description="Annualized gross return")
    annualized_net_return: float = Field(description="Annualized net return")
    
    # Performance metrics
    roi_gross: float = Field(description="Gross ROI percentage")
    roi_net: float = Field(description="Net ROI percentage")
    equivalent_cdi: float = Field(description="Equivalent CDI percentage")
    real_return: float = Field(description="Real return (inflation-adjusted)")


class InvestmentCalculationResult(BaseModel):
    """Comprehensive calculation result"""
    investment_id: str
    calculation_date: datetime = Field(default_factory=datetime.now)
    
    # Core results
    metrics: CalculationMetrics
    tax_breakdown: TaxBreakdown
    
    # Calculation details
    total_days: int
    business_days: int
    effective_rate_used: str
    rate_segments: List[Dict[str, Any]] = Field(description="Rate periods used in calculation")
    
    # Additional data
    cashflows: List[CashflowDetail]
    audit_log: List[str] = Field(description="Calculation audit trail")
    
    # Metadata
    used_projections: bool = Field(False, description="Whether projections were used")
    data_quality_score: float = Field(1.0, ge=0, le=1, description="Data quality score")


# =============================================================================
# PORTFOLIO MODELS
# =============================================================================

class AssetAllocation(BaseModel):
    """Asset allocation breakdown"""
    asset_type: AssetTypeEnum
    amount: float
    percentage: float
    count: int


class MaturityDistribution(BaseModel):
    """Maturity distribution"""
    bucket: str = Field(description="Maturity bucket (e.g., '< 1 year')")
    count: int
    amount: float
    percentage: float


class PortfolioMetrics(BaseModel):
    """Portfolio-level metrics"""
    total_investments: int
    total_invested: float
    total_gross_return: float
    total_net_return: float
    
    # Weighted averages
    weighted_avg_gross_return: float
    weighted_avg_net_return: float
    weighted_avg_maturity_days: float
    
    # Risk metrics
    portfolio_volatility: float
    sharpe_ratio: Optional[float] = None
    max_drawdown: Optional[float] = None


class PortfolioSummary(BaseModel):
    """Comprehensive portfolio summary"""
    user_id: str
    summary_date: datetime = Field(default_factory=datetime.now)
    
    metrics: PortfolioMetrics
    asset_allocation: List[AssetAllocation]
    maturity_distribution: List[MaturityDistribution]
    
    # Top performers
    best_performing_investment: Optional[Dict[str, Any]]
    worst_performing_investment: Optional[Dict[str, Any]]
    
    # Diversification metrics
    concentration_ratio: float = Field(description="HHI concentration index")
    diversification_score: float = Field(ge=0, le=1, description="Diversification score")


class PortfolioOptimizationRequest(BaseModel):
    """Request for portfolio optimization"""
    user_id: str
    optimization_objective: str = Field("maximize_return", description="maximize_return, minimize_risk, maximize_sharpe")
    constraints: Dict[str, Any] = Field(default_factory=dict)
    risk_tolerance: ConfidenceLevelEnum = ConfidenceLevelEnum.MEDIUM
    investment_horizon_days: int = Field(365, gt=0)


# =============================================================================
# SCENARIO ANALYSIS MODELS
# =============================================================================

class EconomicScenario(BaseModel):
    """Economic scenario definition"""
    name: str
    description: Optional[str] = None
    
    # Rate adjustments (in percentage points)
    selic_adjustment: float = Field(0, ge=-0.1, le=0.1, description="SELIC adjustment in p.p.")
    cdi_adjustment: float = Field(0, ge=-0.1, le=0.1, description="CDI adjustment in p.p.")
    ipca_adjustment: float = Field(0, ge=-0.05, le=0.1, description="IPCA adjustment in p.p.")
    
    # Probability
    probability: float = Field(1.0, ge=0, le=1, description="Scenario probability")
    
    class Config:
        schema_extra = {
            "example": {
                "name": "optimistic",
                "description": "Economic growth scenario",
                "selic_adjustment": 0.02,
                "ipca_adjustment": 0.01,
                "probability": 0.3
            }
        }


class ScenarioAnalysisRequest(BaseModel):
    """Request for scenario analysis"""
    investment_ids: List[str] = Field(..., min_items=1, max_items=50)
    scenarios: List[EconomicScenario] = Field(..., min_items=1, max_items=10)
    confidence_levels: List[ConfidenceLevelEnum] = Field(default=[ConfidenceLevelEnum.MEDIUM])
    monte_carlo_iterations: int = Field(1000, ge=100, le=10000)


class ScenarioResult(BaseModel):
    """Result for a single scenario"""
    scenario_name: str
    calculation_result: InvestmentCalculationResult
    probability_weighted_return: float


class RiskMetrics(BaseModel):
    """Risk analysis metrics"""
    value_at_risk_95: float = Field(description="5% VaR")
    value_at_risk_99: float = Field(description="1% VaR")
    conditional_var_95: float = Field(description="5% CVaR")
    
    volatility: float = Field(description="Return volatility")
    downside_deviation: float = Field(description="Downside risk")
    maximum_loss: float = Field(description="Maximum potential loss")
    
    # Probability metrics
    probability_of_loss: float = Field(ge=0, le=1)
    probability_of_target_return: float = Field(ge=0, le=1)


class ScenarioAnalysisResult(BaseModel):
    """Comprehensive scenario analysis result"""
    investment_id: str
    analysis_date: datetime = Field(default_factory=datetime.now)
    
    base_case: InvestmentCalculationResult
    scenarios: List[ScenarioResult]
    risk_metrics: RiskMetrics
    
    # Summary statistics
    expected_return: float = Field(description="Probability-weighted expected return")
    return_range: Tuple[float, float] = Field(description="Min and max returns")
    confidence_intervals: Dict[str, Tuple[float, float]] = Field(description="Confidence intervals")


# =============================================================================
# MARKET DATA MODELS
# =============================================================================

class RateCurvePoint(BaseModel):
    """Single point in a rate curve"""
    date: date
    annual_rate: float = Field(ge=0, le=1, description="Annual rate as decimal")
    daily_rate: float = Field(ge=0, description="Daily rate as decimal")
    is_projection: bool = False
    source: str = Field(description="Data source")
    confidence_level: Optional[ConfidenceLevelEnum] = None


class InflationPoint(BaseModel):
    """Single inflation data point"""
    date: date
    monthly_rate: float = Field(ge=-0.1, le=0.5, description="Monthly inflation rate")
    accumulated_rate: float = Field(description="Year-to-date accumulation")
    is_projection: bool = False
    source: str = Field(description="Data source")


class MarketDataSummary(BaseModel):
    """Current market data summary"""
    summary_date: datetime = Field(default_factory=datetime.now)
    
    # Current rates
    selic_current: float = Field(description="Current SELIC rate")
    cdi_current: float = Field(description="Current CDI rate")
    ipca_last_12m: float = Field(description="IPCA last 12 months")
    
    # Trends
    selic_trend_30d: float = Field(description="30-day trend")
    ipca_trend_12m: float = Field(description="12-month trend")
    
    # Data quality
    last_updated: datetime
    data_points_available: int
    data_quality_score: float = Field(ge=0, le=1)


class MarketDataHistoryRequest(BaseModel):
    """Request for historical market data"""
    rate_type: ReferenceIndexEnum
    start_date: date
    end_date: date
    include_projections: bool = False
    granularity: str = Field("daily", description="daily, weekly, monthly")
    
    @validator('end_date')
    def end_after_start(cls, v, values):
        if 'start_date' in values and v <= values['start_date']:
            raise ValueError('End date must be after start date')
        return v


class MarketDataHistoryResponse(BaseModel):
    """Historical market data response"""
    rate_type: ReferenceIndexEnum
    period: str = Field(description="Date range")
    granularity: str
    data_points: int
    
    # Data
    rates: List[RateCurvePoint] = Field(description="Rate curve data")
    inflation: List[InflationPoint] = Field(default=[], description="Inflation data if applicable")
    
    # Statistics
    average_rate: float
    rate_volatility: float
    min_rate: float
    max_rate: float


# =============================================================================
# USER PROJECTION MODELS
# =============================================================================

class UserRateProjection(BaseModel):
    """User-defined rate projection"""
    rate_type: ReferenceIndexEnum
    projection_name: str = Field(max_length=100)
    description: Optional[str] = Field(None, max_length=500)
    
    start_date: date
    end_date: date
    
    # Projection data
    projected_rates: Dict[str, float] = Field(description="Date -> rate mapping")
    confidence_level: ConfidenceLevelEnum = ConfidenceLevelEnum.MEDIUM
    
    # Metadata
    methodology: Optional[str] = Field(None, description="Projection methodology")
    assumptions: Optional[str] = Field(None, description="Key assumptions")

    @validator('projected_rates')
    def validate_projection_rates(cls, v):
        """Validate projection rates are reasonable"""
        for date_str, rate in v.items():
            if not (0 <= rate <= 1):
                raise ValueError(f"Rate {rate} for {date_str} is out of valid range [0, 1]")
        return v


class UserProjectionCreateRequest(UserRateProjection, UUIDMixin):
    """Request to create user projection"""
    user_id: str


class UserProjectionResponse(UserRateProjection, UUIDMixin, TimestampMixin):
    """Response for user projection"""
    user_id: str
    is_active: bool = True


# =============================================================================
# ERROR AND STATUS MODELS
# =============================================================================

class ValidationError(BaseModel):
    """Validation error detail"""
    field: str
    message: str
    invalid_value: Any


class APIError(BaseModel):
    """API error response"""
    error_code: str
    message: str
    details: Optional[List[ValidationError]] = None
    timestamp: datetime = Field(default_factory=datetime.now)


class CalculationStatus(BaseModel):
    """Calculation operation status"""
    status: str = Field(description="success, error, pending")
    message: str
    calculation_id: Optional[str] = None
    progress: Optional[float] = Field(None, ge=0, le=1)
    estimated_completion: Optional[datetime] = None


class BatchCalculationRequest(BaseModel):
    """Request for batch calculations"""
    investments: List[InvestmentCreateRequest] = Field(..., min_items=1, max_items=100)
    calculation_options: Dict[str, Any] = Field(default_factory=dict)
    priority: str = Field("normal", description="low, normal, high")


class BatchCalculationResponse(BaseModel):
    """Response for batch calculations"""
    batch_id: str
    total_investments: int
    submitted_at: datetime = Field(default_factory=datetime.now)
    estimated_completion: datetime
    status: CalculationStatus


# =============================================================================
# CONFIGURATION MODELS
# =============================================================================

class CalculationConfig(BaseModel):
    """Configuration for calculations"""
    use_business_days: bool = True
    include_weekends_in_calculation: bool = False
    default_confidence_level: ConfidenceLevelEnum = ConfidenceLevelEnum.MEDIUM
    max_projection_days: int = 1825  # 5 years
    enable_risk_analysis: bool = True
    cache_results: bool = True


class APIConfiguration(BaseModel):
    """API configuration"""
    version: str = "2.0"
    calculation_config: CalculationConfig = Field(default_factory=CalculationConfig)
    rate_limits: Dict[str, int] = Field(default_factory=dict)
    feature_flags: Dict[str, bool] = Field(default_factory=dict)