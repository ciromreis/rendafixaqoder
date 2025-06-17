from sqlalchemy.orm import Session
from datetime import date, datetime, timedelta
from app.models.investment import Investment, Cashflow
from app.core.config import settings

def init_db(db: Session) -> None:
    # Create sample investments
    investments = [
        Investment(
            type="CDB",
            rate_type="PRE",
            invested_amount=10000.0,
            investment_date=date.today(),
            maturity_date=date.today() + timedelta(days=365),
            nominal_rate=0.12,  # 12% per year
            tax_rate=0.15,  # 15% income tax
            is_tax_exempt=False,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        ),
        Investment(
            type="LCI",
            rate_type="PRE",
            invested_amount=15000.0,
            investment_date=date.today(),
            maturity_date=date.today() + timedelta(days=180),
            nominal_rate=0.10,  # 10% per year
            tax_rate=0.0,  # Tax exempt
            is_tax_exempt=True,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        ),
        Investment(
            type="TESOURO_IPCA",
            rate_type="IPCA",
            invested_amount=20000.0,
            investment_date=date.today(),
            maturity_date=date.today() + timedelta(days=730),
            nominal_rate=0.05,  # IPCA + 5%
            additional_rate=0.0,
            tax_rate=0.15,  # 15% income tax
            is_tax_exempt=False,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )
    ]

    # Add investments to database
    for investment in investments:
        db.add(investment)
    db.commit()

    # Create sample cashflows for the first investment
    cashflows = [
        Cashflow(
            investment_id=investments[0].id,
            date=date.today(),
            amount=-10000.0,  # Initial investment (negative as it's an outflow)
            type="INVESTMENT",
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        ),
        Cashflow(
            investment_id=investments[0].id,
            date=date.today() + timedelta(days=365),
            amount=11200.0,  # Maturity value (positive as it's an inflow)
            type="MATURITY",
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )
    ]

    # Add cashflows to database
    for cashflow in cashflows:
        db.add(cashflow)
    db.commit() 