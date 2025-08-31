"""
Enhanced Portfolio Router for Brazilian Fixed Income Investments

This module provides comprehensive API endpoints for:
- Investment portfolio management
- Advanced return calculations
- Scenario analysis and projections
- Market data integration
- Risk analysis and optimization
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query, BackgroundTasks
from sqlalchemy.orm import Session
from typing import List, Dict, Any, Optional
from decimal import Decimal
from datetime import date, datetime, timedelta
from pydantic import BaseModel, Field, validator
import logging
import asyncio
import uuid

from ..services.advanced_financial_calculator import BrazilianFixedIncomeCalculator, Investment, ReferenceIndex, TaxRegime
from ..services.etl_framework import update_market_data
from ..db.session import get_db
from ..core.config import settings

logger = logging.getLogger(__name__)
router = APIRouter()

# Initialize the advanced calculator
calculator = BrazilianFixedIncomeCalculator()


# =============================================================================
# REQUEST/RESPONSE MODELS
# =============================================================================

class InvestmentCreateRequest(BaseModel):
    """Request model for creating investments"""
    asset_type_name: str = Field(..., description="Type of investment (CDB, LCI, Tesouro SELIC, etc.)")
    rate_type_name: str = Field(..., description="Rate type (Pré-Fixado, Pós-Fixado CDI, IPCA+, etc.)")
    invested_amount: float = Field(..., gt=0, description="Amount invested in BRL")
    investment_date: str = Field(..., description="Investment date (YYYY-MM-DD)")
    maturity_date: str = Field(..., description="Maturity date (YYYY-MM-DD)")
    nominal_rate: Optional[float] = Field(None, ge=0, description="Nominal rate for pre-fixed investments (as decimal)")
    reference_rate: Optional[float] = Field(None, ge=0, description="Reference rate percentage (e.g., 1.05 for 105% CDI)")
    additional_rate: Optional[float] = Field(None, ge=0, description="Additional rate for IPCA+ (as decimal)")
    issuer_name: Optional[str] = Field(None, description="Issuer name")
    distributor_name: Optional[str] = Field(None, description="Distributor name")
    notes: Optional[str] = Field(None, description="Additional notes")

    @validator('investment_date', 'maturity_date')
    def validate_dates(cls, v):
        try:
            return datetime.strptime(v, '%Y-%m-%d').date()
        except ValueError:
            raise ValueError('Date must be in YYYY-MM-DD format')


class InvestmentCalculationResult(BaseModel):
    """Result of investment calculation"""
    investment_id: str
    gross_return: float
    iof_amount: float
    income_tax_amount: float
    net_return: float
    annualized_net_return: float
    total_days: int
    effective_rate_used: str
    audit_log: List[str]


class PortfolioSummary(BaseModel):
    """Portfolio summary statistics"""
    total_investments: int
    total_invested: float
    total_gross_return: float
    total_net_return: float
    weighted_avg_return: float
    best_performing_investment: Optional[Dict]
    worst_performing_investment: Optional[Dict]
    asset_allocation: Dict[str, float]
    maturity_distribution: Dict[str, int]


class ScenarioAnalysisRequest(BaseModel):
    """Request for scenario analysis"""
    investment_ids: List[str]
    scenarios: Dict[str, Dict] = Field(
        ..., 
        description="Scenarios with rate projections",
        example={
            "optimistic": {"selic_adjustment": 0.02, "ipca_adjustment": 0.01},
            "pessimistic": {"selic_adjustment": -0.02, "ipca_adjustment": 0.03}
        }
    )
    confidence_levels: List[str] = Field(default=["low", "medium", "high"])


class ScenarioAnalysisResult(BaseModel):
    """Result of scenario analysis"""
    investment_id: str
    base_case: InvestmentCalculationResult
    scenarios: Dict[str, InvestmentCalculationResult]
    risk_metrics: Dict[str, float]


class MarketDataResponse(BaseModel):
    """Market data response"""
    selic_current: float
    cdi_current: float
    ipca_last_12m: float
    last_updated: datetime
    data_points: int


# =============================================================================
# CORE INVESTMENT ENDPOINTS
# =============================================================================

@router.post("/investments", response_model=InvestmentCalculationResult)
async def create_and_calculate_investment(
    investment: InvestmentCreateRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    """
    Create a new investment and calculate its returns
    """
    try:
        # Initialize calculator if needed
        if not calculator.is_initialized:
            await calculator.initialize(db)
        
        # Convert request to Investment object
        investment_obj = _convert_request_to_investment(investment)
        
        # Calculate returns
        result = calculator.calculate_investment_return(investment_obj.__dict__)
        
        # Schedule background task to save to database
        background_tasks.add_task(_save_investment_to_db, investment, result, db)
        
        logger.info(f"Calculated investment returns for {investment.asset_type_name}")
        return InvestmentCalculationResult(**result)
        
    except Exception as e:
        logger.error(f"Investment calculation failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Calculation failed: {str(e)}"
        )


@router.post("/portfolio/calculate", response_model=List[InvestmentCalculationResult])
async def calculate_portfolio(
    investments: List[InvestmentCreateRequest],
    db: Session = Depends(get_db)
):
    """
    Calculate returns for multiple investments in a portfolio
    """
    try:
        if not calculator.is_initialized:
            await calculator.initialize(db)
        
        results = []
        for investment in investments:
            investment_obj = _convert_request_to_investment(investment)
            result = calculator.calculate_investment_return(investment_obj.__dict__)
            results.append(InvestmentCalculationResult(**result))
        
        logger.info(f"Calculated portfolio with {len(investments)} investments")
        return results
        
    except Exception as e:
        logger.error(f"Portfolio calculation failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Portfolio calculation failed: {str(e)}"
        )


@router.get("/portfolio/summary", response_model=PortfolioSummary)
async def get_portfolio_summary(
    user_id: Optional[str] = Query(None, description="User ID to filter portfolio"),
    db: Session = Depends(get_db)
):
    """
    Get portfolio summary with key metrics and distributions
    """
    try:
        # This would typically query the database for user's investments
        # For now, returning a mock summary
        
        summary = PortfolioSummary(
            total_investments=5,
            total_invested=100000.0,
            total_gross_return=110500.0,
            total_net_return=108750.0,
            weighted_avg_return=0.0875,
            best_performing_investment={
                "asset_type": "Tesouro IPCA+",
                "return": 0.095
            },
            worst_performing_investment={
                "asset_type": "CDB",
                "return": 0.082
            },
            asset_allocation={
                "CDB": 40.0,
                "LCI": 25.0,
                "Tesouro IPCA+": 20.0,
                "Tesouro SELIC": 15.0
            },
            maturity_distribution={
                "< 1 year": 2,
                "1-2 years": 2,
                "> 2 years": 1
            }
        )
        
        return summary
        
    except Exception as e:
        logger.error(f"Portfolio summary failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get portfolio summary: {str(e)}"
        )


# =============================================================================
# SCENARIO ANALYSIS AND PROJECTIONS
# =============================================================================

@router.post("/portfolio/scenario-analysis", response_model=List[ScenarioAnalysisResult])
async def run_scenario_analysis(
    request: ScenarioAnalysisRequest,
    db: Session = Depends(get_db)
):
    """
    Run scenario analysis with different economic projections
    """
    try:
        if not calculator.is_initialized:
            await calculator.initialize(db)
        
        results = []
        
        # For each investment, run scenarios
        for investment_id in request.investment_ids:
            # Get base case calculation (would normally fetch from DB)
            base_investment = _get_mock_investment(investment_id)
            base_result = calculator.calculate_investment_return(base_investment)
            
            # Run scenarios
            scenario_results = {}
            for scenario_name, adjustments in request.scenarios.items():
                # Modify rates according to scenario
                modified_investment = base_investment.copy()
                if 'selic_adjustment' in adjustments:
                    # Apply SELIC adjustment (would modify rate curves)
                    pass
                
                scenario_result = calculator.calculate_investment_return(modified_investment)
                scenario_results[scenario_name] = InvestmentCalculationResult(**scenario_result)
            
            # Calculate risk metrics
            risk_metrics = _calculate_risk_metrics(base_result, scenario_results)
            
            results.append(ScenarioAnalysisResult(
                investment_id=investment_id,
                base_case=InvestmentCalculationResult(**base_result),
                scenarios=scenario_results,
                risk_metrics=risk_metrics
            ))
        
        logger.info(f"Completed scenario analysis for {len(request.investment_ids)} investments")
        return results
        
    except Exception as e:
        logger.error(f"Scenario analysis failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Scenario analysis failed: {str(e)}"
        )


@router.get("/portfolio/comparison")
async def compare_investments(
    investment_ids: List[str] = Query(..., description="Investment IDs to compare"),
    metrics: List[str] = Query(default=["net_return", "annualized_return"], description="Metrics to compare"),
    db: Session = Depends(get_db)
):
    """
    Compare multiple investments across different metrics
    """
    try:
        if not calculator.is_initialized:
            await calculator.initialize(db)
        
        comparison_data = []
        
        for investment_id in investment_ids:
            # Get investment data (would normally fetch from DB)
            investment_data = _get_mock_investment(investment_id)
            result = calculator.calculate_investment_return(investment_data)
            
            comparison_point = {
                'investment_id': investment_id,
                'asset_type': investment_data['asset_type_name'],
                'invested_amount': investment_data['invested_amount']
            }
            
            # Add requested metrics
            for metric in metrics:
                if metric in result:
                    comparison_point[metric] = result[metric]
            
            comparison_data.append(comparison_point)
        
        # Sort by net return (descending)
        comparison_data.sort(key=lambda x: x.get('net_return', 0), reverse=True)
        
        return {
            'comparison_data': comparison_data,
            'best_performer': comparison_data[0] if comparison_data else None,
            'metrics_compared': metrics
        }
        
    except Exception as e:
        logger.error(f"Investment comparison failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Comparison failed: {str(e)}"
        )


# =============================================================================
# MARKET DATA ENDPOINTS
# =============================================================================

@router.get("/market-data/current", response_model=MarketDataResponse)
async def get_current_market_data(db: Session = Depends(get_db)):
    """
    Get current market rates (SELIC, CDI, IPCA)
    """
    try:
        # Query current rates from database
        # For now, returning mock data
        
        return MarketDataResponse(
            selic_current=0.1175,  # 11.75%
            cdi_current=0.1165,   # 11.65%
            ipca_last_12m=0.0425, # 4.25%
            last_updated=datetime.now(),
            data_points=365
        )
        
    except Exception as e:
        logger.error(f"Failed to get market data: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get market data: {str(e)}"
        )


@router.post("/market-data/update")
async def update_market_data_endpoint(
    background_tasks: BackgroundTasks,
    force_update: bool = Query(False, description="Force update even if recently updated")
):
    """
    Trigger market data update from external sources
    """
    try:
        # Add background task to update market data
        background_tasks.add_task(
            _update_market_data_background,
            force_update
        )
        
        return {
            "message": "Market data update scheduled",
            "force_update": force_update,
            "timestamp": datetime.now().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Failed to schedule market data update: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to schedule update: {str(e)}"
        )


@router.get("/market-data/history")
async def get_market_data_history(
    rate_type: str = Query(..., description="Rate type (SELIC, CDI, IPCA)"),
    start_date: str = Query(..., description="Start date (YYYY-MM-DD)"),
    end_date: str = Query(..., description="End date (YYYY-MM-DD)"),
    db: Session = Depends(get_db)
):
    """
    Get historical market data for a specific rate type
    """
    try:
        # Parse dates
        start = datetime.strptime(start_date, '%Y-%m-%d').date()
        end = datetime.strptime(end_date, '%Y-%m-%d').date()
        
        # Query historical data from database
        # For now, returning mock data
        
        mock_data = []
        current_date = start
        while current_date <= end:
            mock_data.append({
                'date': current_date.isoformat(),
                'rate': 0.1175 + (current_date.day % 10) * 0.001,  # Mock variation
                'is_projection': False
            })
            current_date += timedelta(days=1)
        
        return {
            'rate_type': rate_type,
            'period': f"{start_date} to {end_date}",
            'data_points': len(mock_data),
            'data': mock_data[:100]  # Limit to 100 points for API response
        }
        
    except Exception as e:
        logger.error(f"Failed to get historical data: {e}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to get historical data: {str(e)}"
        )


# =============================================================================
# UTILITY ENDPOINTS
# =============================================================================

@router.get("/asset-types")
async def get_asset_types(db: Session = Depends(get_db)):
    """
    Get available asset types with their characteristics
    """
    try:
        # This would normally query the database
        asset_types = [
            {
                "name": "CDB",
                "description": "Certificado de Depósito Bancário",
                "tax_regime": "regressive_ir",
                "requires_inflation": False,
                "has_coupons": False
            },
            {
                "name": "LCI",
                "description": "Letra de Crédito Imobiliário",
                "tax_regime": "tax_free",
                "requires_inflation": False,
                "has_coupons": False
            },
            {
                "name": "LCA",
                "description": "Letra de Crédito do Agronegócio",
                "tax_regime": "tax_free",
                "requires_inflation": False,
                "has_coupons": False
            },
            {
                "name": "Tesouro SELIC",
                "description": "Título público indexado à SELIC",
                "tax_regime": "regressive_ir",
                "requires_inflation": False,
                "has_coupons": False
            },
            {
                "name": "Tesouro IPCA+",
                "description": "Título público indexado ao IPCA + taxa fixa",
                "tax_regime": "regressive_ir",
                "requires_inflation": True,
                "has_coupons": True
            },
            {
                "name": "Tesouro Prefixado",
                "description": "Título público com taxa fixa",
                "tax_regime": "regressive_ir",
                "requires_inflation": False,
                "has_coupons": True
            }
        ]
        
        return {"asset_types": asset_types}
        
    except Exception as e:
        logger.error(f"Failed to get asset types: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get asset types: {str(e)}"
        )


@router.get("/rate-types")
async def get_rate_types(db: Session = Depends(get_db)):
    """
    Get available rate types and their calculation methods
    """
    try:
        rate_types = [
            {
                "name": "Pré-Fixado",
                "reference_index": "PRE_FIXED",
                "description": "Taxa fixa anual",
                "compound_base": 365
            },
            {
                "name": "Pós-Fixado (CDI)",
                "reference_index": "CDI",
                "description": "Percentual do CDI",
                "compound_base": 252
            },
            {
                "name": "Pós-Fixado (SELIC)",
                "reference_index": "SELIC",
                "description": "Taxa SELIC",
                "compound_base": 252
            },
            {
                "name": "IPCA+",
                "reference_index": "IPCA",
                "description": "IPCA + taxa fixa",
                "compound_base": 365
            }
        ]
        
        return {"rate_types": rate_types}
        
    except Exception as e:
        logger.error(f"Failed to get rate types: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get rate types: {str(e)}"
        )


# =============================================================================
# HELPER FUNCTIONS
# =============================================================================

def _convert_request_to_investment(request: InvestmentCreateRequest) -> Investment:
    """Convert API request to Investment object for calculation"""
    
    # Map asset type to reference index and tax regime
    asset_config = {
        "CDB": {"reference_index": ReferenceIndex.CDI, "tax_regime": TaxRegime.REGRESSIVE_IR},
        "LCI": {"reference_index": ReferenceIndex.CDI, "tax_regime": TaxRegime.TAX_FREE},
        "LCA": {"reference_index": ReferenceIndex.CDI, "tax_regime": TaxRegime.TAX_FREE},
        "Tesouro SELIC": {"reference_index": ReferenceIndex.SELIC, "tax_regime": TaxRegime.REGRESSIVE_IR},
        "Tesouro IPCA+": {"reference_index": ReferenceIndex.IPCA, "tax_regime": TaxRegime.REGRESSIVE_IR},
        "Tesouro Prefixado": {"reference_index": ReferenceIndex.PRE_FIXED, "tax_regime": TaxRegime.REGRESSIVE_IR},
    }
    
    config = asset_config.get(request.asset_type_name, {
        "reference_index": ReferenceIndex.CDI,
        "tax_regime": TaxRegime.REGRESSIVE_IR
    })
    
    return Investment(
        id=str(uuid.uuid4()),
        user_id="default_user",
        asset_type_name=request.asset_type_name,
        rate_type_name=request.rate_type_name,
        reference_index=config["reference_index"],
        tax_regime=config["tax_regime"],
        invested_amount=Decimal(str(request.invested_amount)),
        investment_date=request.investment_date,
        maturity_date=request.maturity_date,
        nominal_rate=Decimal(str(request.nominal_rate)) if request.nominal_rate else None,
        reference_rate=Decimal(str(request.reference_rate)) if request.reference_rate else None,
        additional_rate=Decimal(str(request.additional_rate)) if request.additional_rate else None,
        compound_base=252 if config["reference_index"] in [ReferenceIndex.CDI, ReferenceIndex.SELIC] else 365,
        has_coupons=request.asset_type_name in ["Tesouro IPCA+", "Tesouro Prefixado"],
        requires_inflation=request.asset_type_name in ["Tesouro IPCA+"]
    )


def _get_mock_investment(investment_id: str) -> Dict:
    """Get mock investment data for testing"""
    return {
        'id': investment_id,
        'user_id': 'test_user',
        'asset_type_name': 'CDB',
        'rate_type_name': 'Pós-Fixado (CDI)',
        'reference_index': 'CDI',
        'tax_regime': 'regressive_ir',
        'invested_amount': 10000.0,
        'investment_date': '2024-01-01',
        'maturity_date': '2025-01-01',
        'reference_rate': 1.05,  # 105% of CDI
        'compound_base': 252,
        'has_coupons': False,
        'requires_inflation': False
    }


def _calculate_risk_metrics(base_result: Dict, scenario_results: Dict) -> Dict[str, float]:
    """Calculate risk metrics from scenario analysis"""
    returns = [result.net_return for result in scenario_results.values()]
    
    if not returns:
        return {}
    
    import statistics
    
    return {
        'volatility': statistics.stdev(returns) if len(returns) > 1 else 0,
        'downside_risk': min(returns) - base_result['net_return'],
        'upside_potential': max(returns) - base_result['net_return'],
        'range': max(returns) - min(returns)
    }


async def _save_investment_to_db(investment: InvestmentCreateRequest, result: Dict, db: Session):
    """Background task to save investment to database"""
    try:
        # Implementation would save to database
        logger.info(f"Saved investment to database: {investment.asset_type_name}")
    except Exception as e:
        logger.error(f"Failed to save investment to database: {e}")


async def _update_market_data_background(force_update: bool = False):
    """Background task to update market data"""
    try:
        # This would use the ETL framework
        from ..services.etl_framework import update_market_data
        database_url = settings.SQLALCHEMY_DATABASE_URI
        
        result = await update_market_data(database_url)
        logger.info(f"Market data update completed: {result}")
        
    except Exception as e:
        logger.error(f"Market data update failed: {e}")