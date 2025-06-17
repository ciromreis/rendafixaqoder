from typing import List
from pydantic_settings import BaseSettings
from pydantic import AnyHttpUrl

class Settings(BaseSettings):
    API_V1_STR: str = "/api/v1"
    PROJECT_NAME: str = "Fixed Income Investment Comparison"
    
    # CORS Configuration
    CORS_ORIGINS: List[AnyHttpUrl] = [
        "http://localhost:3000",  # React frontend
        "http://localhost:8000",  # FastAPI backend
    ]
    
    # Database
    POSTGRES_SERVER: str = "localhost"
    POSTGRES_USER: str = "postgres"
    POSTGRES_PASSWORD: str = "postgres"
    POSTGRES_DB: str = "fixed_income"
    SQLALCHEMY_DATABASE_URI: str = f"postgresql://{POSTGRES_USER}:{POSTGRES_PASSWORD}@{POSTGRES_SERVER}/{POSTGRES_DB}"
    
    # Security
    SECRET_KEY: str = "your-secret-key-here"  # Change in production
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 8  # 8 days
    
    # External APIs
    BACEN_API_URL: str = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.11/dados"
    B3_API_URL: str = "https://www2.b3.com.br/paginas/indicadores/taxa-cdi.htm"
    IBGE_API_URL: str = "https://servicodados.ibge.gov.br/api/v3/agregados/1737/periodos/{}/variaveis/2266?localidades=N6[all]"

    class Config:
        case_sensitive = True
        env_file = ".env"

settings = Settings() 