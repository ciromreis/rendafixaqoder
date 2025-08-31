from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
import logging
import sys
from contextlib import asynccontextmanager

# Import routers
from .routers import investment_types, portfolio
from .routers.portfolio_enhanced import router as portfolio_enhanced_router
from .services.etl_framework import update_market_data
from .core.config import settings

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('app.log') if not settings.DEBUG else logging.NullHandler()
    ]
)

logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan events"""
    # Startup
    logger.info("🚀 Starting Brazilian Fixed Income API v2.0")
    
    # Initialize market data on startup
    try:
        if hasattr(settings, 'SQLALCHEMY_DATABASE_URI'):
            await update_market_data(settings.SQLALCHEMY_DATABASE_URI)
            logger.info("✅ Market data initialized successfully")
    except Exception as e:
        logger.warning(f"⚠️ Failed to initialize market data: {e}")
    
    yield
    
    # Shutdown
    logger.info("🛑 Shutting down Brazilian Fixed Income API")

# Create FastAPI app with enhanced configuration
app = FastAPI(
    title="Brazilian Fixed Income Investment Management API",
    description="""Advanced API for Brazilian fixed income investment analysis and portfolio management.
    
    Features:
    - Comprehensive calculation engine with Brazilian tax rules
    - Real-time market data integration (BACEN, B3, IBGE)
    - Advanced portfolio analytics and risk analysis
    - Scenario analysis and projections
    - Regulatory compliance (IOF, IR regressivo, etc.)
    """,
    version="2.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan
)

# Configure CORS with enhanced security
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",  # Vite dev server
        "http://localhost:3000",  # Alternative dev server
        "https://fixed-income-comparison.netlify.app",  # Production
        "https://*.netlify.app",  # Netlify preview deployments
    ],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
    expose_headers=["X-Request-ID", "X-Response-Time"]
)

# Add GZip compression
app.add_middleware(GZipMiddleware, minimum_size=1000)

# Include routers with proper prefixes
app.include_router(
    investment_types.router, 
    prefix="/api/v1", 
    tags=["investment-types"]
)

app.include_router(
    portfolio.router, 
    prefix="/api/v1", 
    tags=["portfolio-legacy"]
)

# Enhanced portfolio router (v2)
app.include_router(
    portfolio_enhanced_router,
    prefix="/api/v2",
    tags=["portfolio-enhanced"]
)

@app.get("/", tags=["system"])
async def root():
    """API root endpoint with system information"""
    return {
        "message": "Brazilian Fixed Income Investment Management API",
        "version": "2.0.0",
        "status": "operational",
        "features": [
            "Advanced calculation engine",
            "Brazilian tax compliance",
            "Real-time market data",
            "Portfolio analytics",
            "Risk analysis",
            "Scenario modeling"
        ],
        "endpoints": {
            "docs": "/docs",
            "redoc": "/redoc",
            "api_v1": "/api/v1",
            "api_v2": "/api/v2"
        }
    }

@app.get("/health", tags=["system"])
async def health_check():
    """Health check endpoint for monitoring"""
    return {
        "status": "healthy",
        "timestamp": "2024-12-30T00:00:00Z",
        "version": "2.0.0"
    }

@app.get("/api/status", tags=["system"])
async def api_status():
    """Detailed API status information"""
    try:
        # Test database connection
        from .db.session import SessionLocal
        db = SessionLocal()
        db.execute("SELECT 1")
        db.close()
        db_status = "connected"
    except Exception as e:
        logger.error(f"Database connection failed: {e}")
        db_status = "disconnected"
    
    return {
        "api_version": "2.0.0",
        "database_status": db_status,
        "features_enabled": {
            "advanced_calculations": True,
            "market_data_integration": True,
            "scenario_analysis": True,
            "portfolio_optimization": True,
            "risk_analysis": True
        },
        "supported_assets": [
            "CDB", "LCI", "LCA", "Tesouro SELIC", 
            "Tesouro IPCA+", "Tesouro Prefixado",
            "Debênture", "Debênture Incentivada", 
            "CRI", "CRA", "Poupança"
        ]
    } 