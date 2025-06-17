from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .routers import investment_types, portfolio

app = FastAPI(title="Fixed Income API")

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, replace with specific origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(investment_types.router, prefix="/api", tags=["investment-types"])
app.include_router(portfolio.router, prefix="/api", tags=["portfolio"])

@app.get("/")
async def root():
    return {"message": "Welcome to the Fixed Income API"} 