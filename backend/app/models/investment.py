from sqlalchemy import Column, Integer, String, Float, Date, ForeignKey, Enum, Boolean, JSON
from sqlalchemy.orm import relationship
from app.db.base_class import Base
import enum

class RateType(str, enum.Enum):
    PRE_FIXED = "pre_fixed"
    POST_FIXED = "post_fixed"
    IPCA_PLUS = "ipca_plus"
    IGP_M_PLUS = "igp_m_plus"
    CDI = "cdi"
    SELIC = "selic"

class InvestmentType(str, enum.Enum):
    CDB = "cdb"
    LCI = "lci"
    LCA = "lca"
    TESOURO_DIRETO = "tesouro_direto"
    DEBENTURE = "debenture"
    DEBENTURE_INCENTIVADA = "debenture_incentivada"
    CRI = "cri"
    CRA = "cra"
    FIDC = "fidc"
    FUNDO_RENDA_FIXA = "fundo_renda_fixa"
    POUPANCA = "poupanca"
    RDB = "rdb"

class Investment(Base):
    __tablename__ = "investments"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    investment_type = Column(Enum(InvestmentType))
    rate_type = Column(Enum(RateType))
    invested_amount = Column(Float)
    investment_date = Column(Date)
    maturity_date = Column(Date)
    nominal_rate = Column(Float, nullable=True)  # For pre-fixed investments
    additional_rate = Column(Float, nullable=True)  # For IPCA+ or CDI+ investments
    tax_rate = Column(Float)
    is_tax_exempt = Column(Boolean, default=False)
    metadata = Column(JSON, nullable=True)  # For additional investment-specific data

    # Relationships
    user = relationship("User", back_populates="investments")
    cashflows = relationship("Cashflow", back_populates="investment")

class Cashflow(Base):
    __tablename__ = "cashflows"

    id = Column(Integer, primary_key=True, index=True)
    investment_id = Column(Integer, ForeignKey("investments.id"))
    date = Column(Date)
    amount = Column(Float)
    type = Column(String)  # "coupon" or "redemption"
    description = Column(String, nullable=True)

    # Relationships
    investment = relationship("Investment", back_populates="cashflows") 