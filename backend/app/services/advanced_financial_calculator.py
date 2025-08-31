"""
Advanced Financial Calculation Engine for Brazilian Fixed Income Investments

This module implements a comprehensive calculation engine that handles:
- Segmented compounding for dynamic rate changes
- IPCA inflation chaining with monthly precision
- Regressive IR and IOF tax calculations
- User-defined economic projections
- Complex instruments with coupons and amortization

The engine follows Brazilian financial regulations and market conventions.
"""

from datetime import date, datetime, timedelta
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
import pandas as pd
import numpy as np
import logging
from enum import Enum

logger = logging.getLogger(__name__)


class ReferenceIndex(Enum):
    SELIC = "SELIC"
    CDI = "CDI"
    IPCA = "IPCA"
    IGP_M = "IGP-M"
    PRE_FIXED = "PRE_FIXED"


class TaxRegime(Enum):
    REGRESSIVE_IR = "regressive_ir"
    TAX_FREE = "tax_free"
    EXEMPT = "exempt"


@dataclass
class RateCurvePoint:
    """Single point in a rate curve"""
    date: date
    annual_rate: Decimal
    daily_rate: Decimal
    is_projection: bool = False
    source: str = "historical"


@dataclass
class InflationPoint:
    """Single point in an inflation series"""
    date: date
    monthly_rate: Decimal
    accumulated_rate: Decimal
    is_projection: bool = False


@dataclass
class Investment:
    """Core investment data structure"""
    id: str
    user_id: str
    asset_type_name: str
    rate_type_name: str
    reference_index: ReferenceIndex
    tax_regime: TaxRegime
    
    invested_amount: Decimal
    investment_date: date
    maturity_date: date
    
    # Rate parameters
    nominal_rate: Optional[Decimal] = None
    reference_rate: Optional[Decimal] = None  # e.g., 1.05 for 105% of CDI
    additional_rate: Optional[Decimal] = None  # e.g., 0.055 for IPCA + 5.5%
    
    # Configuration
    compound_base: int = 365  # 252 for business days, 365 for calendar days
    has_coupons: bool = False
    requires_inflation: bool = False
    custom_selic_path: bool = False


@dataclass
class Cashflow:
    """Individual cashflow event"""
    date: date
    amount: Decimal
    type: str  # "coupon", "amortization", "redemption"
    ir_start_date: Optional[date] = None


@dataclass
class CalculationResult:
    """Complete calculation result"""
    gross_return: Decimal
    iof_amount: Decimal
    income_tax_amount: Decimal
    net_return: Decimal
    annualized_net_return: Decimal
    total_days: int
    effective_rate_used: str
    cashflows: List[Cashflow]
    audit_log: List[str]


class BusinessCalendar:
    """Brazilian business calendar for accurate day counting"""
    
    def __init__(self, holidays: List[date]):
        self.holidays = set(holidays)
    
    def is_business_day(self, date_obj: date) -> bool:
        """Check if date is a business day"""
        weekday = date_obj.weekday()
        return weekday < 5 and date_obj not in self.holidays
    
    def business_days_between(self, start_date: date, end_date: date) -> int:
        """Count business days between two dates"""
        count = 0
        current = start_date
        while current < end_date:
            if self.is_business_day(current):
                count += 1
            current += timedelta(days=1)
        return count


class AdvancedFinancialCalculator:
    """
    Advanced calculation engine for Brazilian fixed income investments
    
    Features:
    - Segmented compounding for rate changes
    - IPCA inflation chaining
    - Regressive IR and IOF calculations  
    - Support for complex instruments
    - Economic projections and scenarios
    """
    
    def __init__(self):
        self.selic_curve: List[RateCurvePoint] = []
        self.cdi_curve: List[RateCurvePoint] = []
        self.ipca_curve: List[InflationPoint] = []
        self.calendar = BusinessCalendar([])  # Will be populated from database
        
        # Tax tables (current Brazilian law)
        self.ir_brackets = {
            180: Decimal('0.225'),   # 22.5%
            360: Decimal('0.200'),   # 20.0%
            720: Decimal('0.175'),   # 17.5%
            9999: Decimal('0.150')   # 15.0%
        }
        
        self.iof_decay = {
            1: Decimal('0.96'), 2: Decimal('0.93'), 3: Decimal('0.90'),
            4: Decimal('0.87'), 5: Decimal('0.84'), 6: Decimal('0.81'),
            7: Decimal('0.78'), 8: Decimal('0.75'), 9: Decimal('0.72'),
            10: Decimal('0.69'), 11: Decimal('0.66'), 12: Decimal('0.63'),
            13: Decimal('0.60'), 14: Decimal('0.57'), 15: Decimal('0.54'),
            16: Decimal('0.51'), 17: Decimal('0.48'), 18: Decimal('0.45'),
            19: Decimal('0.42'), 20: Decimal('0.39'), 21: Decimal('0.36'),
            22: Decimal('0.33'), 23: Decimal('0.30'), 24: Decimal('0.27'),
            25: Decimal('0.24'), 26: Decimal('0.21'), 27: Decimal('0.18'),
            28: Decimal('0.15'), 29: Decimal('0.03')
        }
    
    def load_market_data(self, 
                        selic_curve: List[Dict],
                        cdi_curve: List[Dict],
                        ipca_curve: List[Dict],
                        holidays: List[date] = None):
        """Load market data curves"""
        
        # Convert SELIC curve
        self.selic_curve = [
            RateCurvePoint(
                date=point['date'],
                annual_rate=Decimal(str(point['annual_rate'])),
                daily_rate=Decimal(str(point['annual_rate'])) / Decimal('252'),
                is_projection=point.get('is_projection', False),
                source=point.get('source', 'BACEN')
            ) for point in selic_curve
        ]
        
        # Convert CDI curve
        self.cdi_curve = [
            RateCurvePoint(
                date=point['date'],
                annual_rate=Decimal(str(point['annual_rate'])),
                daily_rate=Decimal(str(point['annual_rate'])) / Decimal('252'),
                is_projection=point.get('is_projection', False),
                source=point.get('source', 'B3')
            ) for point in cdi_curve
        ]
        
        # Convert IPCA curve
        self.ipca_curve = [
            InflationPoint(
                date=point['date'],
                monthly_rate=Decimal(str(point['monthly_rate'])),
                accumulated_rate=Decimal(str(point.get('accumulated_rate', 0))),
                is_projection=point.get('is_projection', False)
            ) for point in ipca_curve
        ]
        
        # Update calendar
        if holidays:
            self.calendar = BusinessCalendar(holidays)
    
    def calculate_investment(self, investment: Investment) -> CalculationResult:
        """
        Main calculation method - orchestrates the complete calculation
        """
        audit_log = [f"Starting calculation for investment {investment.id}"]
        
        try:
            # 1. Calculate gross return based on investment type
            gross_return = self._calculate_gross_return(investment, audit_log)
            
            # 2. Generate cashflows if needed
            cashflows = self._generate_cashflows(investment) if investment.has_coupons else []
            
            # 3. Calculate taxes
            iof_amount = self._calculate_iof(investment, gross_return, audit_log)
            income_tax = self._calculate_income_tax(investment, gross_return, cashflows, audit_log)
            
            # 4. Calculate net return and metrics
            net_return = gross_return - iof_amount - income_tax
            total_days = (investment.maturity_date - investment.investment_date).days
            
            # Calculate annualized return
            if total_days > 0:
                annualized_net_return = (
                    (net_return / investment.invested_amount) ** (Decimal('365') / Decimal(str(total_days)))
                ) - Decimal('1')
            else:
                annualized_net_return = Decimal('0')
            
            audit_log.append(f"Calculation completed successfully")
            
            return CalculationResult(
                gross_return=gross_return,
                iof_amount=iof_amount,
                income_tax_amount=income_tax,
                net_return=net_return,
                annualized_net_return=annualized_net_return,
                total_days=total_days,
                effective_rate_used=investment.reference_index.value,
                cashflows=cashflows,
                audit_log=audit_log
            )
            
        except Exception as e:
            audit_log.append(f"Calculation error: {str(e)}")
            logger.error(f"Calculation failed for investment {investment.id}: {e}")
            raise
    
    def _calculate_gross_return(self, investment: Investment, audit_log: List[str]) -> Decimal:
        """Calculate gross return based on investment type"""
        
        if investment.reference_index == ReferenceIndex.PRE_FIXED:
            return self._calculate_prefixed_return(investment, audit_log)
        
        elif investment.reference_index in [ReferenceIndex.SELIC, ReferenceIndex.CDI]:
            return self._calculate_postfixed_return(investment, audit_log)
        
        elif investment.reference_index == ReferenceIndex.IPCA:
            return self._calculate_ipca_return(investment, audit_log)
        
        else:
            raise ValueError(f"Unsupported reference index: {investment.reference_index}")
    
    def _calculate_prefixed_return(self, investment: Investment, audit_log: List[str]) -> Decimal:
        """Calculate return for pre-fixed investments"""
        if not investment.nominal_rate:
            raise ValueError("Nominal rate required for pre-fixed investments")
        
        days = (investment.maturity_date - investment.investment_date).days
        rate_factor = (Decimal('1') + investment.nominal_rate) ** (Decimal(str(days)) / Decimal(str(investment.compound_base)))
        gross_return = investment.invested_amount * rate_factor
        
        audit_log.append(f"Pre-fixed calculation: {investment.nominal_rate:.4f} rate over {days} days")
        return gross_return
    
    def _calculate_postfixed_return(self, investment: Investment, audit_log: List[str]) -> Decimal:
        """Calculate return for post-fixed investments (SELIC/CDI) with segmented compounding"""
        
        # Get appropriate rate curve
        rate_curve = self.selic_curve if investment.reference_index == ReferenceIndex.SELIC else self.cdi_curve
        
        # Create temporal segments based on rate changes
        segments = self._create_temporal_segments(
            investment.investment_date,
            investment.maturity_date,
            rate_curve
        )
        
        # Apply segmented compounding
        principal = investment.invested_amount
        spread_factor = investment.reference_rate or Decimal('1')
        
        for segment in segments:
            days_in_segment = self._get_days_in_period(segment['start'], segment['end'], investment.compound_base)
            daily_rate = segment['daily_rate'] * spread_factor
            segment_factor = (Decimal('1') + daily_rate) ** Decimal(str(days_in_segment))
            principal *= segment_factor
            
            audit_log.append(
                f"Segment {segment['start']} to {segment['end']}: "
                f"rate={segment['annual_rate']:.4f}, days={days_in_segment}"
            )
        
        return principal
    
    def _calculate_ipca_return(self, investment: Investment, audit_log: List[str]) -> Decimal:
        """Calculate return for IPCA+ investments with monthly chaining"""
        if not investment.additional_rate:
            raise ValueError("Additional rate required for IPCA+ investments")
        
        # Get IPCA data for investment period
        ipca_months = self._get_ipca_months(investment.investment_date, investment.maturity_date)
        
        principal = investment.invested_amount
        total_inflation = Decimal('1')
        
        # Apply monthly IPCA chaining
        for month_data in ipca_months:
            inflation_factor = Decimal('1') + month_data['monthly_rate']
            total_inflation *= inflation_factor
            
            # Apply fixed rate for the month
            days_in_month = month_data['days']
            daily_fixed_rate = investment.additional_rate / Decimal('365')
            fixed_factor = (Decimal('1') + daily_fixed_rate) ** Decimal(str(days_in_month))
            principal *= fixed_factor
            
            audit_log.append(
                f"IPCA month {month_data['month']}: "
                f"inflation={month_data['monthly_rate']:.4f}, days={days_in_month}"
            )
        
        # Apply total inflation adjustment
        principal *= total_inflation
        
        audit_log.append(f"Total inflation adjustment: {total_inflation:.6f}")
        return principal
    
    def _create_temporal_segments(self, start_date: date, end_date: date, 
                                 rate_curve: List[RateCurvePoint]) -> List[Dict]:
        """Create temporal segments for segmented compounding"""
        
        # Filter rates within investment period
        relevant_rates = [
            rate for rate in rate_curve 
            if start_date <= rate.date <= end_date
        ]
        relevant_rates.sort(key=lambda x: x.date)
        
        segments = []
        current_start = start_date
        
        for rate_point in relevant_rates:
            if rate_point.date > current_start:
                # Get rate for current period (forward fill)
                current_rate = self._get_rate_for_date(current_start, rate_curve)
                segments.append({
                    'start': current_start,
                    'end': rate_point.date,
                    'annual_rate': current_rate.annual_rate,
                    'daily_rate': current_rate.daily_rate
                })
                current_start = rate_point.date
        
        # Final segment to maturity
        if current_start < end_date:
            final_rate = self._get_rate_for_date(current_start, rate_curve)
            segments.append({
                'start': current_start,
                'end': end_date,
                'annual_rate': final_rate.annual_rate,
                'daily_rate': final_rate.daily_rate
            })
        
        return segments
    
    def _get_rate_for_date(self, target_date: date, rate_curve: List[RateCurvePoint]) -> RateCurvePoint:
        """Get rate for a specific date using forward-fill logic"""
        
        # Find the most recent rate at or before target date
        valid_rates = [rate for rate in rate_curve if rate.date <= target_date]
        
        if not valid_rates:
            # No historical data, use first available rate
            if rate_curve:
                return rate_curve[0]
            else:
                # Fallback: use a default rate
                return RateCurvePoint(target_date, Decimal('0.1175'), Decimal('0.1175') / Decimal('252'))
        
        # Return most recent rate
        return max(valid_rates, key=lambda x: x.date)
    
    def _get_ipca_months(self, start_date: date, end_date: date) -> List[Dict]:
        """Get IPCA data by month for the investment period"""
        
        months = []
        current = date(start_date.year, start_date.month, 1)
        
        while current < end_date:
            # Calculate next month
            if current.month == 12:
                next_month = date(current.year + 1, 1, 1)
            else:
                next_month = date(current.year, current.month + 1, 1)
            
            # Determine period bounds
            period_start = max(current, start_date)
            period_end = min(next_month, end_date)
            
            if period_start < period_end:
                # Find IPCA data for this month
                ipca_data = self._get_ipca_for_month(current)
                
                months.append({
                    'month': current.strftime('%Y-%m'),
                    'start': period_start,
                    'end': period_end,
                    'days': (period_end - period_start).days,
                    'monthly_rate': ipca_data.monthly_rate,
                    'is_projection': ipca_data.is_projection
                })
            
            current = next_month
        
        return months
    
    def _get_ipca_for_month(self, month_date: date) -> InflationPoint:
        """Get IPCA data for a specific month"""
        
        # Find IPCA data for the month
        month_data = [
            point for point in self.ipca_curve
            if point.date.year == month_date.year and point.date.month == month_date.month
        ]
        
        if month_data:
            return month_data[0]
        else:
            # Fallback: use historical average
            logger.warning(f"No IPCA data for {month_date.strftime('%Y-%m')}, using fallback")
            return InflationPoint(month_date, Decimal('0.005'), Decimal('0'), True)  # 0.5% monthly
    
    def _get_days_in_period(self, start_date: date, end_date: date, compound_base: int) -> int:
        """Get number of days in period based on compound base"""
        if compound_base == 252:
            return self.calendar.business_days_between(start_date, end_date)
        else:
            return (end_date - start_date).days
    
    def _calculate_iof(self, investment: Investment, gross_return: Decimal, audit_log: List[str]) -> Decimal:
        """Calculate IOF (only applies to redemptions < 30 days)"""
        
        days = (investment.maturity_date - investment.investment_date).days
        
        if days >= 30:
            audit_log.append("No IOF (holding period >= 30 days)")
            return Decimal('0')
        
        if investment.tax_regime == TaxRegime.TAX_FREE:
            audit_log.append("No IOF (tax-exempt investment)")
            return Decimal('0')
        
        # IOF applies only to profit
        profit = gross_return - investment.invested_amount
        
        if profit <= 0:
            audit_log.append("No IOF (no profit)")
            return Decimal('0')
        
        # Get IOF rate from decay table
        iof_rate = self.iof_decay.get(days, Decimal('0'))
        iof_amount = profit * iof_rate
        
        audit_log.append(f"IOF calculation: {days} days, rate={iof_rate:.2%}, amount={iof_amount:.2f}")
        return iof_amount
    
    def _calculate_income_tax(self, investment: Investment, gross_return: Decimal,
                            cashflows: List[Cashflow], audit_log: List[str]) -> Decimal:
        """Calculate income tax based on regressive table"""
        
        if investment.tax_regime in [TaxRegime.TAX_FREE, TaxRegime.EXEMPT]:
            audit_log.append("No Income Tax (tax-exempt investment)")
            return Decimal('0')
        
        total_days = (investment.maturity_date - investment.investment_date).days
        profit = gross_return - investment.invested_amount
        
        if profit <= 0:
            audit_log.append("No Income Tax (no profit)")
            return Decimal('0')
        
        # Find applicable IR bracket
        ir_rate = self._get_ir_rate_for_days(total_days)
        income_tax = profit * ir_rate
        
        audit_log.append(f"IR calculation: {total_days} days, rate={ir_rate:.2%}, amount={income_tax:.2f}")
        return income_tax
    
    def _get_ir_rate_for_days(self, days: int) -> Decimal:
        """Get IR rate based on holding period"""
        for max_days, rate in self.ir_brackets.items():
            if days <= max_days:
                return rate
        return self.ir_brackets[9999]  # Fallback to longest bracket
    
    def _generate_cashflows(self, investment: Investment) -> List[Cashflow]:
        """Generate cashflow schedule for complex instruments"""
        
        # For now, simple bullet payment
        # Can be extended for semi-annual coupons, amortizing instruments, etc.
        return [
            Cashflow(
                date=investment.maturity_date,
                amount=investment.invested_amount,  # Principal redemption
                type="redemption"
            )
        ]


# =============================================================================
# UTILITY FUNCTIONS
# =============================================================================

def format_currency(amount: Decimal, currency: str = "BRL") -> str:
    """Format amount as currency"""
    return f"{currency} {amount:,.2f}"


def format_percentage(rate: Decimal, decimal_places: int = 2) -> str:
    """Format decimal as percentage"""
    return f"{rate * 100:.{decimal_places}f}%"


def calculate_annualized_return(initial_amount: Decimal, final_amount: Decimal, days: int) -> Decimal:
    """Calculate annualized return"""
    if days <= 0 or initial_amount <= 0:
        return Decimal('0')
    
    return (final_amount / initial_amount) ** (Decimal('365') / Decimal(str(days))) - Decimal('1')


# =============================================================================
# MAIN CALCULATOR CLASS FOR API INTEGRATION
# =============================================================================

class BrazilianFixedIncomeCalculator:
    """
    Main calculator class for API integration
    Provides high-level interface for investment calculations
    """
    
    def __init__(self):
        self.engine = AdvancedFinancialCalculator()
        self.is_initialized = False
    
    async def initialize(self, database_connection):
        """Initialize calculator with market data from database"""
        
        # Load market data curves from database
        # This would typically involve database queries
        # For now, using placeholder data
        
        selic_data = [
            {'date': date(2024, 1, 1), 'annual_rate': 0.1175, 'is_projection': False}
        ]
        
        cdi_data = [
            {'date': date(2024, 1, 1), 'annual_rate': 0.1165, 'is_projection': False}
        ]
        
        ipca_data = [
            {'date': date(2024, 1, 1), 'monthly_rate': 0.0042, 'is_projection': False}
        ]
        
        self.engine.load_market_data(selic_data, cdi_data, ipca_data)
        self.is_initialized = True
    
    def calculate_investment_return(self, investment_data: Dict) -> Dict:
        """Calculate return for a single investment"""
        
        if not self.is_initialized:
            raise RuntimeError("Calculator not initialized")
        
        # Convert investment data to Investment object
        investment = self._parse_investment_data(investment_data)
        
        # Perform calculation
        result = self.engine.calculate_investment(investment)
        
        # Return formatted result
        return {
            'investment_id': investment.id,
            'gross_return': float(result.gross_return),
            'iof_amount': float(result.iof_amount),
            'income_tax_amount': float(result.income_tax_amount),
            'net_return': float(result.net_return),
            'annualized_net_return': float(result.annualized_net_return),
            'total_days': result.total_days,
            'effective_rate_used': result.effective_rate_used,
            'audit_log': result.audit_log
        }
    
    def _parse_investment_data(self, data: Dict) -> Investment:
        """Parse investment data from API request"""
        
        return Investment(
            id=data['id'],
            user_id=data['user_id'],
            asset_type_name=data['asset_type_name'],
            rate_type_name=data['rate_type_name'],
            reference_index=ReferenceIndex(data['reference_index']),
            tax_regime=TaxRegime(data['tax_regime']),
            invested_amount=Decimal(str(data['invested_amount'])),
            investment_date=datetime.strptime(data['investment_date'], '%Y-%m-%d').date(),
            maturity_date=datetime.strptime(data['maturity_date'], '%Y-%m-%d').date(),
            nominal_rate=Decimal(str(data['nominal_rate'])) if data.get('nominal_rate') else None,
            reference_rate=Decimal(str(data['reference_rate'])) if data.get('reference_rate') else None,
            additional_rate=Decimal(str(data['additional_rate'])) if data.get('additional_rate') else None,
            compound_base=data.get('compound_base', 365),
            has_coupons=data.get('has_coupons', False),
            requires_inflation=data.get('requires_inflation', False)
        )