"""
Comprehensive Test Suite for Advanced Financial Calculator

This module tests the Brazilian fixed income calculation engine with:
- Unit tests for individual calculation components
- Integration tests for complete investment scenarios
- Edge case validation and error handling
- Performance benchmarks
- Brazilian tax law compliance tests
"""

import pytest
import sys
import os
from datetime import date, datetime, timedelta
from decimal import Decimal
from unittest.mock import Mock, patch
import pandas as pd

# Add the app directory to Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'app'))

from services.advanced_financial_calculator import (
    AdvancedFinancialCalculator,
    BrazilianFixedIncomeCalculator,
    Investment,
    ReferenceIndex,
    TaxRegime,
    RateCurvePoint,
    InflationPoint,
    BusinessCalendar,
    CalculationResult
)


class TestAdvancedFinancialCalculator:
    """Test suite for the advanced financial calculator"""
    
    @pytest.fixture
    def calculator(self):
        """Fixture providing a configured calculator instance"""
        calc = AdvancedFinancialCalculator()
        
        # Mock market data
        selic_data = [
            {'date': date(2024, 1, 1), 'annual_rate': 0.1175, 'is_projection': False},
            {'date': date(2024, 6, 1), 'annual_rate': 0.1075, 'is_projection': False},
        ]
        
        cdi_data = [
            {'date': date(2024, 1, 1), 'annual_rate': 0.1165, 'is_projection': False},
            {'date': date(2024, 6, 1), 'annual_rate': 0.1065, 'is_projection': False},
        ]
        
        ipca_data = [
            {'date': date(2024, 1, 1), 'monthly_rate': 0.0042, 'is_projection': False},
            {'date': date(2024, 2, 1), 'monthly_rate': 0.0038, 'is_projection': False},
            {'date': date(2024, 3, 1), 'monthly_rate': 0.0045, 'is_projection': False},
        ]
        
        calc.load_market_data(selic_data, cdi_data, ipca_data)
        return calc
    
    @pytest.fixture
    def sample_cdb_investment(self):
        """Fixture providing a sample CDB investment"""
        return Investment(
            id="test_cdb_001",
            user_id="user_001",
            asset_type_name="CDB",
            rate_type_name="Pós-Fixado (CDI)",
            reference_index=ReferenceIndex.CDI,
            tax_regime=TaxRegime.REGRESSIVE_IR,
            invested_amount=Decimal('10000'),
            investment_date=date(2024, 1, 1),
            maturity_date=date(2024, 12, 31),
            reference_rate=Decimal('1.05'),  # 105% CDI
            compound_base=252
        )
    
    @pytest.fixture
    def sample_lci_investment(self):
        """Fixture providing a sample LCI investment (tax-free)"""
        return Investment(
            id="test_lci_001",
            user_id="user_001",
            asset_type_name="LCI",
            rate_type_name="Pós-Fixado (CDI)",
            reference_index=ReferenceIndex.CDI,
            tax_regime=TaxRegime.TAX_FREE,
            invested_amount=Decimal('50000'),
            investment_date=date(2024, 1, 1),
            maturity_date=date(2025, 1, 1),
            reference_rate=Decimal('0.95'),  # 95% CDI
            compound_base=252
        )
    
    @pytest.fixture
    def sample_ipca_investment(self):
        """Fixture providing a sample IPCA+ investment"""
        return Investment(
            id="test_ipca_001",
            user_id="user_001",
            asset_type_name="Tesouro IPCA+",
            rate_type_name="IPCA+",
            reference_index=ReferenceIndex.IPCA,
            tax_regime=TaxRegime.REGRESSIVE_IR,
            invested_amount=Decimal('25000'),
            investment_date=date(2024, 1, 1),
            maturity_date=date(2026, 1, 1),
            additional_rate=Decimal('0.055'),  # IPCA + 5.5%
            compound_base=365,
            requires_inflation=True
        )


class TestCalculationComponents:
    """Test individual calculation components"""
    
    def test_prefixed_calculation(self, calculator, sample_cdb_investment):
        """Test pre-fixed rate calculation"""
        # Modify to pre-fixed
        investment = sample_cdb_investment
        investment.reference_index = ReferenceIndex.PRE_FIXED
        investment.rate_type_name = "Pré-Fixado"
        investment.nominal_rate = Decimal('0.125')  # 12.5% fixed
        investment.reference_rate = None
        
        result = calculator.calculate_investment(investment)
        
        # Expected: 10000 * (1.125)^(365/365) = 11250
        expected_gross = Decimal('10000') * (Decimal('1') + Decimal('0.125'))
        
        assert abs(result.gross_return - expected_gross) < Decimal('1')
        assert result.total_days == 365
        assert len(result.audit_log) > 0
        assert "Pre-fixed calculation" in result.audit_log[1]
    
    def test_postfixed_calculation_with_rate_change(self, calculator, sample_cdb_investment):
        """Test post-fixed calculation with rate changes during period"""
        result = calculator.calculate_investment(sample_cdb_investment)
        
        # Should handle rate change from 11.65% to 10.65% on June 1st
        assert result.gross_return > sample_cdb_investment.invested_amount
        assert result.total_days == 365
        assert any("Segment" in log for log in result.audit_log)
        
        # Should have multiple segments due to rate change
        segments_mentioned = [log for log in result.audit_log if "Segment" in log]
        assert len(segments_mentioned) >= 2
    
    def test_ipca_calculation(self, calculator, sample_ipca_investment):
        """Test IPCA+ calculation with inflation chaining"""
        result = calculator.calculate_investment(sample_ipca_investment)
        
        # Should apply both inflation and fixed rate
        assert result.gross_return > sample_ipca_investment.invested_amount
        assert result.total_days == 731  # 2 years
        assert "IPCA month" in result.audit_log[1]
        assert "Total inflation adjustment" in result.audit_log[-2]
    
    def test_business_calendar_calculation(self, calculator):
        """Test business day calculation vs calendar days"""
        calendar = BusinessCalendar([date(2024, 1, 1)])  # New Year's Day
        
        business_days = calendar.business_days_between(date(2024, 1, 1), date(2024, 1, 8))
        # Should exclude Jan 1 (holiday) and weekends
        assert business_days == 5  # Jan 2-5 and Jan 8 (weekdays only)
        
        assert not calendar.is_business_day(date(2024, 1, 1))  # Holiday
        assert not calendar.is_business_day(date(2024, 1, 6))  # Saturday
        assert calendar.is_business_day(date(2024, 1, 2))      # Tuesday


class TestTaxCalculations:
    """Test Brazilian tax calculations"""
    
    def test_iof_calculation(self, calculator):
        """Test IOF calculation for short-term investments"""
        # 15-day investment
        short_investment = Investment(
            id="test_short",
            user_id="user_001",
            asset_type_name="CDB",
            rate_type_name="Pré-Fixado",
            reference_index=ReferenceIndex.PRE_FIXED,
            tax_regime=TaxRegime.REGRESSIVE_IR,
            invested_amount=Decimal('10000'),
            investment_date=date(2024, 1, 1),
            maturity_date=date(2024, 1, 16),
            nominal_rate=Decimal('0.15'),  # 15% annual
            compound_base=365
        )
        
        result = calculator.calculate_investment(short_investment)
        
        # Should have IOF for 15-day investment
        assert result.iof_amount > 0
        # IOF rate for 15 days should be 54% (from table)
        profit = result.gross_return - short_investment.invested_amount
        expected_iof = profit * Decimal('0.54')
        assert abs(result.iof_amount - expected_iof) < Decimal('0.01')
    
    def test_no_iof_for_long_term(self, calculator, sample_cdb_investment):
        """Test no IOF for investments >= 30 days"""
        result = calculator.calculate_investment(sample_cdb_investment)
        
        # No IOF for investments >= 30 days
        assert result.iof_amount == 0
        assert "No IOF (holding period >= 30 days)" in result.audit_log
    
    def test_no_iof_for_tax_free(self, calculator, sample_lci_investment):
        """Test no IOF for tax-exempt investments"""
        result = calculator.calculate_investment(sample_lci_investment)
        
        # No IOF for tax-exempt investments
        assert result.iof_amount == 0
        assert result.income_tax_amount == 0
    
    def test_regressive_ir_calculation(self, calculator):
        """Test regressive income tax calculation"""
        investments_by_period = [
            (90, 0.225),   # 90 days = 22.5%
            (270, 0.200),  # 270 days = 20%
            (540, 0.175),  # 540 days = 17.5%
            (900, 0.150),  # 900 days = 15%
        ]
        
        for days, expected_ir_rate in investments_by_period:
            investment = Investment(
                id=f"test_ir_{days}",
                user_id="user_001",
                asset_type_name="CDB",
                rate_type_name="Pré-Fixado",
                reference_index=ReferenceIndex.PRE_FIXED,
                tax_regime=TaxRegime.REGRESSIVE_IR,
                invested_amount=Decimal('10000'),
                investment_date=date(2024, 1, 1),
                maturity_date=date(2024, 1, 1) + timedelta(days=days),
                nominal_rate=Decimal('0.12'),  # 12% annual
                compound_base=365
            )
            
            result = calculator.calculate_investment(investment)
            
            # Check IR rate is applied correctly
            profit = result.gross_return - investment.invested_amount
            expected_ir = profit * Decimal(str(expected_ir_rate))
            assert abs(result.income_tax_amount - expected_ir) < Decimal('0.01')


class TestEdgeCases:
    """Test edge cases and error conditions"""
    
    def test_zero_investment_amount(self, calculator):
        """Test handling of zero investment amount"""
        with pytest.raises(ValueError, match="invested_amount"):
            Investment(
                id="test_zero",
                user_id="user_001",
                asset_type_name="CDB",
                rate_type_name="Pré-Fixado",
                reference_index=ReferenceIndex.PRE_FIXED,
                tax_regime=TaxRegime.REGRESSIVE_IR,
                invested_amount=Decimal('0'),
                investment_date=date(2024, 1, 1),
                maturity_date=date(2024, 12, 31),
                nominal_rate=Decimal('0.12'),
                compound_base=365
            )
    
    def test_invalid_dates(self, calculator):
        """Test handling of invalid date combinations"""
        with pytest.raises(Exception):
            Investment(
                id="test_invalid_dates",
                user_id="user_001",
                asset_type_name="CDB",
                rate_type_name="Pré-Fixado",
                reference_index=ReferenceIndex.PRE_FIXED,
                tax_regime=TaxRegime.REGRESSIVE_IR,
                invested_amount=Decimal('10000'),
                investment_date=date(2024, 12, 31),
                maturity_date=date(2024, 1, 1),  # Before investment date
                nominal_rate=Decimal('0.12'),
                compound_base=365
            )
    
    def test_missing_rate_parameters(self, calculator):
        """Test handling of missing required rate parameters"""
        # Pre-fixed without nominal rate
        investment = Investment(
            id="test_missing_rate",
            user_id="user_001",
            asset_type_name="CDB",
            rate_type_name="Pré-Fixado",
            reference_index=ReferenceIndex.PRE_FIXED,
            tax_regime=TaxRegime.REGRESSIVE_IR,
            invested_amount=Decimal('10000'),
            investment_date=date(2024, 1, 1),
            maturity_date=date(2024, 12, 31),
            nominal_rate=None,  # Missing required parameter
            compound_base=365
        )
        
        with pytest.raises(ValueError, match="Nominal rate required"):
            calculator.calculate_investment(investment)
    
    def test_missing_market_data(self, calculator):
        """Test handling of missing market data"""
        # Clear market data
        calculator.selic_curve = []
        calculator.cdi_curve = []
        
        investment = Investment(
            id="test_missing_data",
            user_id="user_001",
            asset_type_name="CDB",
            rate_type_name="Pós-Fixado (CDI)",
            reference_index=ReferenceIndex.CDI,
            tax_regime=TaxRegime.REGRESSIVE_IR,
            invested_amount=Decimal('10000'),
            investment_date=date(2024, 1, 1),
            maturity_date=date(2024, 12, 31),
            reference_rate=Decimal('1.05'),
            compound_base=252
        )
        
        # Should use fallback rate
        result = calculator.calculate_investment(investment)
        assert result.gross_return > 0  # Should not fail completely
    
    def test_extreme_rates(self, calculator):
        """Test handling of extreme rate values"""
        # Very high rate
        high_rate_investment = Investment(
            id="test_high_rate",
            user_id="user_001",
            asset_type_name="CDB",
            rate_type_name="Pré-Fixado",
            reference_index=ReferenceIndex.PRE_FIXED,
            tax_regime=TaxRegime.REGRESSIVE_IR,
            invested_amount=Decimal('10000'),
            investment_date=date(2024, 1, 1),
            maturity_date=date(2025, 1, 1),
            nominal_rate=Decimal('0.50'),  # 50% annual
            compound_base=365
        )
        
        result = calculator.calculate_investment(high_rate_investment)
        assert result.gross_return > Decimal('14000')  # Should handle extreme rates
    
    def test_same_day_maturity(self, calculator):
        """Test investment with same-day maturity"""
        same_day_investment = Investment(
            id="test_same_day",
            user_id="user_001",
            asset_type_name="CDB",
            rate_type_name="Pré-Fixado",
            reference_index=ReferenceIndex.PRE_FIXED,
            tax_regime=TaxRegime.REGRESSIVE_IR,
            invested_amount=Decimal('10000'),
            investment_date=date(2024, 1, 1),
            maturity_date=date(2024, 1, 1),  # Same day
            nominal_rate=Decimal('0.12'),
            compound_base=365
        )
        
        result = calculator.calculate_investment(same_day_investment)
        assert result.total_days == 0
        assert result.gross_return == same_day_investment.invested_amount


class TestIntegrationScenarios:
    """Integration tests for complete investment scenarios"""
    
    def test_complete_cdb_scenario(self, calculator):
        """Test complete CDB calculation scenario"""
        investment = Investment(
            id="integration_cdb",
            user_id="user_001",
            asset_type_name="CDB",
            rate_type_name="Pós-Fixado (CDI)",
            reference_index=ReferenceIndex.CDI,
            tax_regime=TaxRegime.REGRESSIVE_IR,
            invested_amount=Decimal('100000'),
            investment_date=date(2024, 1, 1),
            maturity_date=date(2024, 7, 1),  # 6 months
            reference_rate=Decimal('1.10'),  # 110% CDI
            compound_base=252
        )
        
        result = calculator.calculate_investment(investment)
        
        # Assertions
        assert result.gross_return > investment.invested_amount
        assert result.net_return < result.gross_return  # Taxes applied
        assert result.income_tax_amount > 0  # Should have IR
        assert result.iof_amount == 0  # No IOF for > 30 days
        assert result.annualized_net_return > 0
        assert len(result.audit_log) > 5  # Comprehensive logging
    
    def test_portfolio_comparison_scenario(self, calculator):
        """Test comparing multiple investments"""
        investments = [
            # CDB 105% CDI
            Investment(
                id="portfolio_cdb",
                user_id="user_001",
                asset_type_name="CDB",
                rate_type_name="Pós-Fixado (CDI)",
                reference_index=ReferenceIndex.CDI,
                tax_regime=TaxRegime.REGRESSIVE_IR,
                invested_amount=Decimal('50000'),
                investment_date=date(2024, 1, 1),
                maturity_date=date(2025, 1, 1),
                reference_rate=Decimal('1.05'),
                compound_base=252
            ),
            # LCI 95% CDI (tax-free)
            Investment(
                id="portfolio_lci",
                user_id="user_001",
                asset_type_name="LCI",
                rate_type_name="Pós-Fixado (CDI)",
                reference_index=ReferenceIndex.CDI,
                tax_regime=TaxRegime.TAX_FREE,
                invested_amount=Decimal('50000'),
                investment_date=date(2024, 1, 1),
                maturity_date=date(2025, 1, 1),
                reference_rate=Decimal('0.95'),
                compound_base=252
            ),
            # Tesouro IPCA+
            Investment(
                id="portfolio_ipca",
                user_id="user_001",
                asset_type_name="Tesouro IPCA+",
                rate_type_name="IPCA+",
                reference_index=ReferenceIndex.IPCA,
                tax_regime=TaxRegime.REGRESSIVE_IR,
                invested_amount=Decimal('50000'),
                investment_date=date(2024, 1, 1),
                maturity_date=date(2026, 1, 1),
                additional_rate=Decimal('0.06'),  # IPCA + 6%
                compound_base=365,
                requires_inflation=True
            )
        ]
        
        results = []
        for investment in investments:
            result = calculator.calculate_investment(investment)
            results.append({
                'investment': investment,
                'result': result,
                'net_return_rate': ((result.net_return / investment.invested_amount) - 1) * 100
            })
        
        # Compare results
        assert len(results) == 3
        
        # LCI should have higher net return than CDB due to tax exemption
        # (even with lower gross rate)
        cdb_result = next(r for r in results if r['investment'].asset_type_name == 'CDB')
        lci_result = next(r for r in results if r['investment'].asset_type_name == 'LCI')
        
        # Despite lower rate, LCI might outperform CDB due to tax exemption
        assert lci_result['result'].income_tax_amount == 0
        assert cdb_result['result'].income_tax_amount > 0


class TestPerformance:
    """Performance tests for calculation engine"""
    
    def test_large_portfolio_calculation_performance(self, calculator):
        """Test performance with large number of investments"""
        import time
        
        # Create 100 different investments
        investments = []
        for i in range(100):
            investment = Investment(
                id=f"perf_test_{i}",
                user_id="user_001",
                asset_type_name="CDB",
                rate_type_name="Pós-Fixado (CDI)",
                reference_index=ReferenceIndex.CDI,
                tax_regime=TaxRegime.REGRESSIVE_IR,
                invested_amount=Decimal('10000') + Decimal(i * 1000),
                investment_date=date(2024, 1, 1),
                maturity_date=date(2024, 1, 1) + timedelta(days=365 + i),
                reference_rate=Decimal('1.00') + Decimal(i) / Decimal('1000'),
                compound_base=252
            )
            investments.append(investment)
        
        # Time the calculations
        start_time = time.time()
        results = []
        for investment in investments:
            result = calculator.calculate_investment(investment)
            results.append(result)
        end_time = time.time()
        
        calculation_time = end_time - start_time
        
        # Should complete 100 calculations in reasonable time (< 5 seconds)
        assert calculation_time < 5.0
        assert len(results) == 100
        assert all(r.gross_return > 0 for r in results)


class TestBrazilianFixedIncomeCalculator:
    """Test the main API calculator class"""
    
    @pytest.fixture
    def api_calculator(self):
        """Fixture providing the main API calculator"""
        return BrazilianFixedIncomeCalculator()
    
    def test_api_calculator_initialization(self, api_calculator):
        """Test API calculator initialization"""
        assert api_calculator.engine is not None
        assert not api_calculator.is_initialized
    
    @pytest.mark.asyncio
    async def test_api_calculator_with_mock_db(self, api_calculator):
        """Test API calculator with mocked database"""
        # Mock database connection
        mock_db = Mock()
        
        await api_calculator.initialize(mock_db)
        assert api_calculator.is_initialized
    
    def test_investment_data_parsing(self, api_calculator):
        """Test parsing of investment data from API requests"""
        investment_data = {
            'id': 'test_api_001',
            'user_id': 'user_001',
            'asset_type_name': 'CDB',
            'rate_type_name': 'Pós-Fixado (CDI)',
            'reference_index': 'CDI',
            'tax_regime': 'regressive_ir',
            'invested_amount': 10000.0,
            'investment_date': '2024-01-01',
            'maturity_date': '2024-12-31',
            'reference_rate': 1.05,
            'compound_base': 252,
            'has_coupons': False,
            'requires_inflation': False
        }
        
        parsed_investment = api_calculator._parse_investment_data(investment_data)
        
        assert parsed_investment.id == 'test_api_001'
        assert parsed_investment.invested_amount == Decimal('10000.0')
        assert parsed_investment.reference_rate == Decimal('1.05')
        assert parsed_investment.investment_date == date(2024, 1, 1)
        assert parsed_investment.maturity_date == date(2024, 12, 31)


if __name__ == "__main__":
    # Run the tests
    pytest.main([__file__, "-v", "--tb=short"])