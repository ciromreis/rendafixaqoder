from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List, Dict
from app.api import deps
from app.services.financial_calculator import FinancialCalculator
from app.models.investment import Investment, InvestmentType, RateType
from app.schemas.investment import InvestmentCreate, InvestmentResponse, InvestmentComparison

router = APIRouter()
calculator = FinancialCalculator()

@router.post("/calculate", response_model=InvestmentResponse)
def calculate_investment(
    investment: InvestmentCreate,
    db: Session = Depends(deps.get_db)
) -> Dict:
    """
    Calculate returns for a single investment
    """
    try:
        # Convert to Investment model
        db_investment = Investment(
            investment_type=investment.investment_type,
            rate_type=investment.rate_type,
            invested_amount=investment.invested_amount,
            investment_date=investment.investment_date,
            maturity_date=investment.maturity_date,
            nominal_rate=investment.nominal_rate,
            additional_rate=investment.additional_rate,
            tax_rate=investment.tax_rate,
            is_tax_exempt=investment.is_tax_exempt
        )
        
        # Calculate returns
        results = calculator.calculate_net_return(db_investment)
        
        return {
            "investment": investment,
            "results": results
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.post("/compare", response_model=List[InvestmentComparison])
def compare_investments(
    investments: List[InvestmentCreate],
    db: Session = Depends(deps.get_db)
) -> List[Dict]:
    """
    Compare multiple investments
    """
    try:
        results = []
        for inv in investments:
            db_investment = Investment(
                investment_type=inv.investment_type,
                rate_type=inv.rate_type,
                invested_amount=inv.invested_amount,
                investment_date=inv.investment_date,
                maturity_date=inv.maturity_date,
                nominal_rate=inv.nominal_rate,
                additional_rate=inv.additional_rate,
                tax_rate=inv.tax_rate,
                is_tax_exempt=inv.is_tax_exempt
            )
            
            calc_results = calculator.calculate_net_return(db_investment)
            results.append({
                "investment": inv,
                "results": calc_results
            })
        
        # Sort by annualized return
        results.sort(key=lambda x: x["results"]["annualized_return"], reverse=True)
        return results
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.get("/rate-types", response_model=List[str])
def get_rate_types() -> List[str]:
    """
    Get available rate types
    """
    return [rate.value for rate in RateType]

@router.get("/investment-types", response_model=List[str])
def get_investment_types() -> List[str]:
    """
    Get available investment types
    """
    return [inv_type.value for inv_type in InvestmentType] 