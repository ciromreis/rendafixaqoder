from pydantic import BaseModel, Field
from datetime import date
from typing import Optional, Dict, List
from app.models.investment import InvestmentType, RateType

class InvestmentBase(BaseModel):
    investment_type: InvestmentType
    rate_type: RateType
    invested_amount: float = Field(..., gt=0)
    investment_date: date
    maturity_date: date
    nominal_rate: Optional[float] = Field(None, ge=0)
    additional_rate: Optional[float] = Field(None, ge=0)
    tax_rate: float = Field(..., ge=0, le=100)
    is_tax_exempt: bool = False

class InvestmentCreate(InvestmentBase):
    pass

class InvestmentResults(BaseModel):
    gross_return: float
    net_return: float
    annualized_return: float
    taxes: Dict[str, float]

class InvestmentResponse(BaseModel):
    investment: InvestmentCreate
    results: InvestmentResults

class InvestmentComparison(InvestmentResponse):
    pass

class InvestmentList(BaseModel):
    investments: List[InvestmentCreate] 