"""
ETL Framework for Brazilian Financial Data Integration

This module provides comprehensive ETL (Extract, Transform, Load) capabilities for:
- BACEN SGS API (SELIC, IPCA, other economic indicators)
- B3 Market Data (CDI, Debêntures, other fixed income instruments)
- IBGE SIDRA API (IPCA, IGP-M inflation indices)

Features:
- Automatic data validation and cleansing
- Resilient error handling with fallback mechanisms
- Configurable update schedules
- Data versioning and audit trails
- Performance optimization through caching
"""

import asyncio
import logging
import requests
import pandas as pd
from datetime import date, datetime, timedelta
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass
from sqlalchemy.orm import Session
from sqlalchemy import create_engine, text
import json
import time
from urllib.parse import urljoin
import zipfile
import io
from pathlib import Path

logger = logging.getLogger(__name__)


@dataclass
class ETLConfig:
    """Configuration for ETL operations"""
    bacen_base_url: str = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.{series_id}/dados"
    ibge_base_url: str = "https://servicodados.ibge.gov.br/api/v3/agregados"
    b3_base_url: str = "http://www2.bmf.com.br/pages/portal/bmfbovespa/lumis/lumi-ajaxloader.jsp"
    
    # Retry configuration
    max_retries: int = 3
    retry_delay: int = 5
    request_timeout: int = 30
    
    # Data validation
    validate_data: bool = True
    max_gap_days: int = 5
    
    # Performance
    batch_size: int = 1000
    use_cache: bool = True
    cache_ttl: int = 3600  # 1 hour


class ETLException(Exception):
    """Custom exception for ETL operations"""
    pass


class DataValidator:
    """Validates and cleanses financial data"""
    
    @staticmethod
    def validate_selic_data(data: List[Dict]) -> List[Dict]:
        """Validate SELIC rate data"""
        validated = []
        
        for record in data:
            try:
                # Parse date
                record_date = datetime.strptime(record['data'], '%d/%m/%Y').date()
                
                # Parse rate (handle Brazilian number format)
                rate_str = record['valor'].replace(',', '.')
                rate_value = float(rate_str) / 100  # Convert percentage to decimal
                
                # Validate rate range (SELIC typically between 2% and 25%)
                if 0.02 <= rate_value <= 0.25:
                    validated.append({
                        'date': record_date,
                        'annual_rate': rate_value,
                        'source': 'BACEN_SGS',
                        'is_projection': False
                    })
                else:
                    logger.warning(f"SELIC rate out of range: {rate_value:.4f} on {record_date}")
                    
            except (ValueError, KeyError) as e:
                logger.error(f"Error validating SELIC record {record}: {e}")
                continue
        
        return validated
    
    @staticmethod
    def validate_ipca_data(data: List[Dict]) -> List[Dict]:
        """Validate IPCA inflation data"""
        validated = []
        
        for record in data:
            try:
                # Parse date (IBGE format: YYYYMM)
                date_str = record['D2C']
                year = int(date_str[:4])
                month = int(date_str[4:6])
                record_date = date(year, month, 1)
                
                # Parse rate
                rate_value = float(record['V']) / 100  # Convert percentage to decimal
                
                # Validate rate range (IPCA typically between -2% and 15% monthly)
                if -0.02 <= rate_value <= 0.15:
                    validated.append({
                        'date': record_date,
                        'monthly_rate': rate_value,
                        'index_name': 'IPCA',
                        'source': 'IBGE_SIDRA',
                        'is_projection': False
                    })
                else:
                    logger.warning(f"IPCA rate out of range: {rate_value:.4f} on {record_date}")
                    
            except (ValueError, KeyError) as e:
                logger.error(f"Error validating IPCA record {record}: {e}")
                continue
        
        return validated
    
    @staticmethod
    def fill_missing_data(data: List[Dict], max_gap_days: int = 5) -> List[Dict]:
        """Fill gaps in time series data using forward-fill"""
        if not data:
            return data
        
        # Sort by date
        sorted_data = sorted(data, key=lambda x: x['date'])
        filled_data = [sorted_data[0]]
        
        for i in range(1, len(sorted_data)):
            current = sorted_data[i]
            previous = filled_data[-1]
            
            gap_days = (current['date'] - previous['date']).days
            
            if gap_days > max_gap_days:
                logger.warning(f"Large gap detected: {gap_days} days between {previous['date']} and {current['date']}")
            
            # Add forward-filled records for gaps
            fill_date = previous['date']
            while fill_date < current['date'] - timedelta(days=1):
                fill_date += timedelta(days=1)
                
                if gap_days <= max_gap_days:  # Only fill small gaps
                    filled_record = previous.copy()
                    filled_record['date'] = fill_date
                    filled_record['source'] = f"{previous['source']}_FILLED"
                    filled_data.append(filled_record)
            
            filled_data.append(current)
        
        return filled_data


class BACENExtractor:
    """Extracts data from BACEN SGS API"""
    
    def __init__(self, config: ETLConfig):
        self.config = config
        self.session = requests.Session()
        
        # BACEN SGS series IDs
        self.series_map = {
            'selic': 11,          # SELIC Rate
            'ipca_monthly': 433,  # IPCA Monthly
            'ipca_12m': 13522,    # IPCA 12 months
            'igpm': 189,          # IGP-M
            'cdi': 12,            # CDI Rate
        }
    
    async def extract_selic_data(self, start_date: date, end_date: date) -> List[Dict]:
        """Extract SELIC rate data"""
        try:
            series_id = self.series_map['selic']
            url = self.config.bacen_base_url.format(series_id=series_id)
            
            params = {
                'formato': 'json',
                'dataInicial': start_date.strftime('%d/%m/%Y'),
                'dataFinal': end_date.strftime('%d/%m/%Y')
            }
            
            response = await self._make_request(url, params)
            raw_data = response.json()
            
            # Validate and transform data
            validated_data = DataValidator.validate_selic_data(raw_data)
            
            logger.info(f"Extracted {len(validated_data)} SELIC records from {start_date} to {end_date}")
            return validated_data
            
        except Exception as e:
            logger.error(f"Failed to extract SELIC data: {e}")
            raise ETLException(f"SELIC data extraction failed: {e}")
    
    async def extract_ipca_data(self, start_date: date, end_date: date) -> List[Dict]:
        """Extract IPCA data from BACEN"""
        try:
            series_id = self.series_map['ipca_monthly']
            url = self.config.bacen_base_url.format(series_id=series_id)
            
            params = {
                'formato': 'json',
                'dataInicial': start_date.strftime('%d/%m/%Y'),
                'dataFinal': end_date.strftime('%d/%m/%Y')
            }
            
            response = await self._make_request(url, params)
            raw_data = response.json()
            
            # Transform BACEN IPCA format to standard format
            transformed_data = []
            for record in raw_data:
                try:
                    record_date = datetime.strptime(record['data'], '%d/%m/%Y').date()
                    rate_value = float(record['valor'].replace(',', '.')) / 100
                    
                    transformed_data.append({
                        'D2C': f"{record_date.year:04d}{record_date.month:02d}",
                        'V': rate_value * 100  # Convert back to percentage for validator
                    })
                except (ValueError, KeyError):
                    continue
            
            validated_data = DataValidator.validate_ipca_data(transformed_data)
            
            logger.info(f"Extracted {len(validated_data)} IPCA records from BACEN")
            return validated_data
            
        except Exception as e:
            logger.error(f"Failed to extract IPCA data from BACEN: {e}")
            raise ETLException(f"BACEN IPCA data extraction failed: {e}")
    
    async def _make_request(self, url: str, params: Dict = None) -> requests.Response:
        """Make HTTP request with retry logic"""
        last_exception = None
        
        for attempt in range(self.config.max_retries):
            try:
                response = self.session.get(
                    url, 
                    params=params, 
                    timeout=self.config.request_timeout
                )
                response.raise_for_status()
                return response
                
            except requests.RequestException as e:
                last_exception = e
                if attempt < self.config.max_retries - 1:
                    await asyncio.sleep(self.config.retry_delay * (attempt + 1))
                    logger.warning(f"Request failed (attempt {attempt + 1}): {e}")
                
        raise last_exception


class IBGEExtractor:
    """Extracts data from IBGE SIDRA API"""
    
    def __init__(self, config: ETLConfig):
        self.config = config
        self.session = requests.Session()
    
    async def extract_ipca_data(self, start_date: date, end_date: date) -> List[Dict]:
        """Extract IPCA data from IBGE SIDRA API"""
        try:
            # IBGE SIDRA API for IPCA (Tabela 1737)
            url = f"{self.config.ibge_base_url}/1737/periodos/-12/variaveis/2266"
            
            params = {
                'localidades': 'N1[all]',
                'formato': 'json'
            }
            
            response = await self._make_request(url, params)
            raw_data = response.json()
            
            # Extract data from IBGE response structure
            if len(raw_data) > 1:
                records = raw_data[1:]  # Skip header row
                validated_data = DataValidator.validate_ipca_data(records)
                
                logger.info(f"Extracted {len(validated_data)} IPCA records from IBGE")
                return validated_data
            else:
                logger.warning("No IPCA data received from IBGE")
                return []
                
        except Exception as e:
            logger.error(f"Failed to extract IPCA data from IBGE: {e}")
            raise ETLException(f"IBGE IPCA data extraction failed: {e}")
    
    async def _make_request(self, url: str, params: Dict = None) -> requests.Response:
        """Make HTTP request with retry logic"""
        last_exception = None
        
        for attempt in range(self.config.max_retries):
            try:
                response = self.session.get(
                    url, 
                    params=params, 
                    timeout=self.config.request_timeout
                )
                response.raise_for_status()
                return response
                
            except requests.RequestException as e:
                last_exception = e
                if attempt < self.config.max_retries - 1:
                    await asyncio.sleep(self.config.retry_delay * (attempt + 1))
                    logger.warning(f"IBGE request failed (attempt {attempt + 1}): {e}")
                
        raise last_exception


class B3Extractor:
    """Extracts data from B3 Market Data"""
    
    def __init__(self, config: ETLConfig):
        self.config = config
        self.session = requests.Session()
    
    async def extract_cdi_data(self, start_date: date, end_date: date) -> List[Dict]:
        """Extract CDI data from B3"""
        try:
            # For now, use BACEN CDI series as B3 direct access requires authentication
            bacen_extractor = BACENExtractor(self.config)
            cdi_data = await bacen_extractor._extract_cdi_from_bacen(start_date, end_date)
            
            logger.info(f"Extracted {len(cdi_data)} CDI records from B3/BACEN")
            return cdi_data
            
        except Exception as e:
            logger.error(f"Failed to extract CDI data: {e}")
            raise ETLException(f"CDI data extraction failed: {e}")


class DatabaseLoader:
    """Loads data into PostgreSQL database"""
    
    def __init__(self, database_url: str):
        self.engine = create_engine(database_url)
    
    async def load_selic_data(self, data: List[Dict]) -> int:
        """Load SELIC data into database"""
        if not data:
            return 0
        
        try:
            with self.engine.begin() as conn:
                # Insert with upsert logic
                insert_query = """
                INSERT INTO interest_rate_curves (rate_type, date, annual_rate, is_projection, source)
                VALUES ('SELIC', :date, :annual_rate, :is_projection, :source)
                ON CONFLICT (rate_type, date) 
                DO UPDATE SET 
                    annual_rate = EXCLUDED.annual_rate,
                    source = EXCLUDED.source,
                    created_at = NOW()
                """
                
                conn.execute(text(insert_query), data)
                
            logger.info(f"Loaded {len(data)} SELIC records into database")
            return len(data)
            
        except Exception as e:
            logger.error(f"Failed to load SELIC data: {e}")
            raise ETLException(f"SELIC data loading failed: {e}")
    
    async def load_ipca_data(self, data: List[Dict]) -> int:
        """Load IPCA data into database"""
        if not data:
            return 0
        
        try:
            with self.engine.begin() as conn:
                insert_query = """
                INSERT INTO inflation_indices (index_name, date, monthly_rate, is_projection, source)
                VALUES (:index_name, :date, :monthly_rate, :is_projection, :source)
                ON CONFLICT (index_name, date) 
                DO UPDATE SET 
                    monthly_rate = EXCLUDED.monthly_rate,
                    source = EXCLUDED.source,
                    created_at = NOW()
                """
                
                conn.execute(text(insert_query), data)
                
            logger.info(f"Loaded {len(data)} IPCA records into database")
            return len(data)
            
        except Exception as e:
            logger.error(f"Failed to load IPCA data: {e}")
            raise ETLException(f"IPCA data loading failed: {e}")
    
    async def load_cdi_data(self, data: List[Dict]) -> int:
        """Load CDI data into database"""
        if not data:
            return 0
        
        try:
            with self.engine.begin() as conn:
                insert_query = """
                INSERT INTO interest_rate_curves (rate_type, date, annual_rate, is_projection, source)
                VALUES ('CDI', :date, :annual_rate, :is_projection, :source)
                ON CONFLICT (rate_type, date) 
                DO UPDATE SET 
                    annual_rate = EXCLUDED.annual_rate,
                    source = EXCLUDED.source,
                    created_at = NOW()
                """
                
                conn.execute(text(insert_query), data)
                
            logger.info(f"Loaded {len(data)} CDI records into database")
            return len(data)
            
        except Exception as e:
            logger.error(f"Failed to load CDI data: {e}")
            raise ETLException(f"CDI data loading failed: {e}")


class ETLOrchestrator:
    """Orchestrates ETL operations for Brazilian financial data"""
    
    def __init__(self, database_url: str, config: ETLConfig = None):
        self.config = config or ETLConfig()
        self.bacen_extractor = BACENExtractor(self.config)
        self.ibge_extractor = IBGEExtractor(self.config)
        self.b3_extractor = B3Extractor(self.config)
        self.loader = DatabaseLoader(database_url)
    
    async def run_daily_update(self) -> Dict[str, Any]:
        """Run daily update for all data sources"""
        results = {
            'timestamp': datetime.now().isoformat(),
            'status': 'success',
            'records_processed': {},
            'errors': []
        }
        
        # Calculate date range (last 30 days to ensure we have recent data)
        end_date = date.today()
        start_date = end_date - timedelta(days=30)
        
        try:
            # Update SELIC data
            selic_records = await self._update_selic_data(start_date, end_date)
            results['records_processed']['selic'] = selic_records
            
            # Update IPCA data  
            ipca_records = await self._update_ipca_data(start_date, end_date)
            results['records_processed']['ipca'] = ipca_records
            
            # Update CDI data
            cdi_records = await self._update_cdi_data(start_date, end_date)
            results['records_processed']['cdi'] = cdi_records
            
            logger.info(f"Daily update completed successfully: {results['records_processed']}")
            
        except Exception as e:
            results['status'] = 'error'
            results['errors'].append(str(e))
            logger.error(f"Daily update failed: {e}")
        
        return results
    
    async def _update_selic_data(self, start_date: date, end_date: date) -> int:
        """Update SELIC data"""
        try:
            data = await self.bacen_extractor.extract_selic_data(start_date, end_date)
            
            if self.config.validate_data:
                data = DataValidator.fill_missing_data(data, self.config.max_gap_days)
            
            return await self.loader.load_selic_data(data)
            
        except Exception as e:
            logger.error(f"SELIC update failed: {e}")
            raise
    
    async def _update_ipca_data(self, start_date: date, end_date: date) -> int:
        """Update IPCA data with fallback to BACEN if IBGE fails"""
        try:
            # Try IBGE first
            data = await self.ibge_extractor.extract_ipca_data(start_date, end_date)
            
            # Fallback to BACEN if IBGE data is insufficient
            if len(data) < 3:  # Less than 3 months of data
                logger.warning("Insufficient IPCA data from IBGE, falling back to BACEN")
                data = await self.bacen_extractor.extract_ipca_data(start_date, end_date)
            
            return await self.loader.load_ipca_data(data)
            
        except Exception as e:
            logger.error(f"IPCA update failed: {e}")
            raise
    
    async def _update_cdi_data(self, start_date: date, end_date: date) -> int:
        """Update CDI data"""
        try:
            data = await self.b3_extractor.extract_cdi_data(start_date, end_date)
            return await self.loader.load_cdi_data(data)
            
        except Exception as e:
            logger.error(f"CDI update failed: {e}")
            raise
    
    async def run_historical_backfill(self, years: int = 5) -> Dict[str, Any]:
        """Run historical data backfill"""
        end_date = date.today()
        start_date = end_date - timedelta(days=years * 365)
        
        logger.info(f"Starting historical backfill from {start_date} to {end_date}")
        
        results = {
            'timestamp': datetime.now().isoformat(),
            'status': 'success',
            'period': f"{start_date} to {end_date}",
            'records_processed': {},
            'errors': []
        }
        
        try:
            # Backfill in chunks to avoid API limits
            chunk_size = 365  # 1 year chunks
            current_start = start_date
            
            while current_start < end_date:
                current_end = min(current_start + timedelta(days=chunk_size), end_date)
                
                logger.info(f"Processing chunk: {current_start} to {current_end}")
                
                # Process chunk
                selic_records = await self._update_selic_data(current_start, current_end)
                ipca_records = await self._update_ipca_data(current_start, current_end)
                cdi_records = await self._update_cdi_data(current_start, current_end)
                
                # Accumulate results
                results['records_processed']['selic'] = results['records_processed'].get('selic', 0) + selic_records
                results['records_processed']['ipca'] = results['records_processed'].get('ipca', 0) + ipca_records
                results['records_processed']['cdi'] = results['records_processed'].get('cdi', 0) + cdi_records
                
                current_start = current_end
                
                # Rate limiting
                await asyncio.sleep(1)
            
            logger.info(f"Historical backfill completed: {results['records_processed']}")
            
        except Exception as e:
            results['status'] = 'error'
            results['errors'].append(str(e))
            logger.error(f"Historical backfill failed: {e}")
        
        return results


# =============================================================================
# UTILITY FUNCTIONS AND SCHEDULERS
# =============================================================================

async def update_market_data(database_url: str) -> Dict[str, Any]:
    """Main function for updating market data"""
    config = ETLConfig()
    orchestrator = ETLOrchestrator(database_url, config)
    
    return await orchestrator.run_daily_update()


async def backfill_historical_data(database_url: str, years: int = 5) -> Dict[str, Any]:
    """Backfill historical market data"""
    config = ETLConfig()
    orchestrator = ETLOrchestrator(database_url, config)
    
    return await orchestrator.run_historical_backfill(years)


if __name__ == "__main__":
    import os
    import asyncio
    
    # Configure logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # Get database URL from environment
    database_url = os.getenv('DATABASE_URL', 'postgresql://user:password@localhost/fixedincome')
    
    # Run daily update
    async def main():
        try:
            result = await update_market_data(database_url)
            print(f"ETL completed: {result}")
        except Exception as e:
            print(f"ETL failed: {e}")
    
    asyncio.run(main())