from datetime import date, datetime
import pandas as pd
import numpy as np
from app.models.investment import Investment, RateType
from app.core.config import settings
import requests
from typing import Dict, List, Optional
import logging

logger = logging.getLogger(__name__)

class FinancialCalculator:
    def __init__(self):
        self.selic_curve = self._fetch_selic_curve()
        self.cdi_curve = self._fetch_cdi_curve()
        self.ipca_curve = self._fetch_ipca_curve()

    def _fetch_selic_curve(self) -> pd.DataFrame:
        """Fetch SELIC rate data from BACEN API"""
        try:
            response = requests.get(settings.BACEN_API_URL, timeout=10)
            response.raise_for_status()
            data = response.json()
            df = pd.DataFrame(data)
            df['data'] = pd.to_datetime(df['data'])
            df['valor'] = df['valor'].astype(float)
            return df
        except Exception as e:
            logger.error(f"Error fetching SELIC curve: {e}")
            # Return empty DataFrame with correct structure
            return pd.DataFrame(columns=['data', 'valor'])

    def _fetch_cdi_curve(self) -> pd.DataFrame:
        """Fetch CDI rate data from B3"""
        try:
            # Implementation depends on B3 API availability
            # For now, using SELIC as proxy with a small spread
            selic_df = self.selic_curve.copy()
            selic_df['valor'] = selic_df['valor'] * 1.001  # 0.1% spread
            return selic_df
        except Exception as e:
            logger.error(f"Error fetching CDI curve: {e}")
            return pd.DataFrame(columns=['data', 'valor'])

    def _fetch_ipca_curve(self) -> pd.DataFrame:
        """Fetch IPCA data from IBGE"""
        try:
            response = requests.get(settings.IBGE_API_URL.format("last/12"), timeout=10)
            response.raise_for_status()
            data = response.json()
            
            # Process IBGE data into DataFrame
            df = pd.DataFrame(data)
            df['data'] = pd.to_datetime(df['data'])
            df['valor'] = df['valor'].astype(float)
            return df
        except Exception as e:
            logger.error(f"Error fetching IPCA curve: {e}")
            return pd.DataFrame(columns=['data', 'valor'])

    def calculate_gross_return(self, investment: Investment) -> float:
        """Calculate gross return based on investment type and rate"""
        if investment.maturity_date <= investment.investment_date:
            raise ValueError("Maturity date must be after investment date")

        days = (investment.maturity_date - investment.investment_date).days
        
        if investment.rate_type == RateType.PRE_FIXED:
            if investment.nominal_rate is None:
                raise ValueError("Nominal rate is required for pre-fixed investments")
            return self._calculate_pre_fixed_return(
                investment.invested_amount,
                investment.nominal_rate,
                days
            )
        elif investment.rate_type == RateType.POST_FIXED:
            return self._calculate_post_fixed_return(
                investment.invested_amount,
                days,
                investment.investment_date,
                investment.maturity_date
            )
        elif investment.rate_type == RateType.IPCA_PLUS:
            if investment.additional_rate is None:
                raise ValueError("Additional rate is required for IPCA+ investments")
            return self._calculate_ipca_plus_return(
                investment.invested_amount,
                investment.additional_rate,
                days,
                investment.investment_date,
                investment.maturity_date
            )
        else:
            raise ValueError(f"Unsupported rate type: {investment.rate_type}")

    def _calculate_pre_fixed_return(self, amount: float, rate: float, days: int) -> float:
        """Calculate return for pre-fixed investments"""
        return amount * (1 + rate) ** (days / 365)

    def _calculate_post_fixed_return(self, amount: float, days: int, 
                                   start_date: date, end_date: date) -> float:
        """Calculate return for post-fixed investments"""
        # Get relevant rate curve segment
        mask = (self.selic_curve['data'] >= start_date) & (self.selic_curve['data'] <= end_date)
        rates = self.selic_curve[mask]['valor'].values
        
        if len(rates) == 0:
            raise ValueError("No rate data available for the investment period")
        
        # Convert annual rates to daily rates
        daily_rates = (1 + rates / 100) ** (1/252) - 1
        
        # Calculate compound return
        compound_factor = np.prod(1 + daily_rates)
        return amount * compound_factor

    def _calculate_ipca_plus_return(self, amount: float, additional_rate: float,
                                  days: int, start_date: date, end_date: date) -> float:
        """Calculate return for IPCA+ investments"""
        # Get IPCA data for the period
        mask = (self.ipca_curve['data'] >= start_date) & (self.ipca_curve['data'] <= end_date)
        ipca_rates = self.ipca_curve[mask]['valor'].values
        
        if len(ipca_rates) == 0:
            raise ValueError("No IPCA data available for the investment period")
        
        # Calculate inflation adjustment
        inflation_factor = np.prod(1 + ipca_rates / 100)
        
        # Calculate fixed rate component
        fixed_component = (1 + additional_rate) ** (days / 365)
        
        return amount * inflation_factor * fixed_component

    def calculate_taxes(self, investment: Investment, gross_return: float) -> Dict[str, float]:
        """Calculate applicable taxes (IOF and IR)"""
        if investment.is_tax_exempt:
            return {"iof": 0.0, "ir": 0.0}
        
        days = (investment.maturity_date - investment.investment_date).days
        profit = gross_return - investment.invested_amount
        
        # Calculate IOF (regressive)
        iof = self._calculate_iof(profit, days)
        
        # Calculate IR (regressive)
        ir = self._calculate_ir(profit, days, investment.tax_rate)
        
        return {"iof": iof, "ir": ir}

    def _calculate_iof(self, profit: float, days: int) -> float:
        """Calculate IOF based on holding period"""
        if days >= 30:
            return 0.0
        
        # IOF regressive table
        iof_rates = {
            1: 0.96,
            2: 0.93,
            3: 0.90,
            4: 0.86,
            5: 0.83,
            6: 0.80,
            7: 0.76,
            8: 0.73,
            9: 0.70,
            10: 0.66,
            11: 0.63,
            12: 0.60,
            13: 0.56,
            14: 0.53,
            15: 0.50,
            16: 0.46,
            17: 0.43,
            18: 0.40,
            19: 0.36,
            20: 0.33,
            21: 0.30,
            22: 0.26,
            23: 0.23,
            24: 0.20,
            25: 0.16,
            26: 0.13,
            27: 0.10,
            28: 0.06,
            29: 0.03
        }
        
        return profit * (iof_rates.get(days, 0.0) / 100)

    def _calculate_ir(self, profit: float, days: int, tax_rate: float) -> float:
        """Calculate income tax based on holding period"""
        return profit * (tax_rate / 100)

    def calculate_net_return(self, investment: Investment) -> Dict[str, float]:
        """Calculate complete return metrics for an investment"""
        try:
            gross_return = self.calculate_gross_return(investment)
            taxes = self.calculate_taxes(investment, gross_return)
            
            net_return = gross_return - taxes["iof"] - taxes["ir"]
            days = (investment.maturity_date - investment.investment_date).days
            
            # Calculate annualized return
            annualized_return = (net_return / investment.invested_amount) ** (365 / days) - 1
            
            return {
                "gross_return": gross_return,
                "net_return": net_return,
                "annualized_return": annualized_return,
                "taxes": taxes
            }
        except Exception as e:
            logger.error(f"Error calculating returns: {e}")
            raise 