from fastapi import APIRouter, HTTPException
from typing import List

router = APIRouter()

@router.get("/investment-types", response_model=List[str])
async def get_investment_types():
    """
    Get list of available investment types
    """
    return [
        "Tesouro Direto",
        "CDB",
        "LCI",
        "LCA",
        "Fundo DI",
        "Poupança",
        "Debêntures",
        "CRI",
        "CRA",
        "Letra de Crédito",
        "Letra de Câmbio",
        "Letra Financeira",
        "Nota Promissória",
        "Nota de Crédito",
        "Nota de Crédito Imobiliário",
        "Nota de Crédito do Agronegócio",
        "Nota de Crédito Bancário",
        "Nota de Crédito Comercial",
        "Nota de Crédito de Infraestrutura",
        "Nota de Crédito de Desenvolvimento",
        "Nota de Crédito de Investimento",
        "Nota de Crédito de Investimento Imobiliário",
        "Nota de Crédito de Investimento do Agronegócio",
        "Nota de Crédito de Investimento Bancário",
        "Nota de Crédito de Investimento Comercial",
        "Nota de Crédito de Investimento de Infraestrutura",
        "Nota de Crédito de Investimento de Desenvolvimento",
    ] 