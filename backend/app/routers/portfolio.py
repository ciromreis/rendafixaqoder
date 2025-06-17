from fastapi import APIRouter, HTTPException
from typing import List, Dict, Any
from datetime import datetime, timedelta
from pydantic import BaseModel
from ..services.financial_calculator import calculate_investment_return

router = APIRouter()

class Investment(BaseModel):
    investmentType: str
    rateType: str
    investedAmount: float
    investmentDate: str
    maturityDate: str
    nominalRate: float
    additionalRate: float
    taxRate: float
    isTaxExempt: bool

@router.post("/calculate-portfolio")
async def calculate_portfolio(investments: List[Investment]) -> List[Dict[str, Any]]:
    """
    Calculate returns for a portfolio of investments
    """
    try:
        # Convert dates to datetime objects
        for investment in investments:
            investment.investmentDate = datetime.strptime(investment.investmentDate, "%Y-%m-%d")
            investment.maturityDate = datetime.strptime(investment.maturityDate, "%Y-%m-%d")

        # Get the date range for the chart
        start_date = min(inv.investmentDate for inv in investments)
        end_date = max(inv.maturityDate for inv in investments)
        
        # Generate monthly dates for the chart
        dates = []
        current_date = start_date
        while current_date <= end_date:
            dates.append(current_date)
            current_date += timedelta(days=30)  # Approximate month

        # Calculate returns for each investment at each date
        results = []
        for date in dates:
            point = {"date": date.strftime("%Y-%m-%d")}
            
            for i, investment in enumerate(investments):
                if date >= investment.investmentDate:
                    # Calculate return up to this date
                    days = (date - investment.investmentDate).days
                    if days > 0:
                        return_value = calculate_investment_return(
                            investment.investedAmount,
                            investment.nominalRate,
                            investment.additionalRate,
                            days,
                            investment.taxRate,
                            investment.isTaxExempt
                        )
                        point[f"investment{i + 1}"] = return_value
                    else:
                        point[f"investment{i + 1}"] = investment.investedAmount
                else:
                    point[f"investment{i + 1}"] = 0

            results.append(point)

        return results

    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e)) 