from app.api.yerevanestate_index import router as yerevanestate_router
from app.api.unfair_price import router as unfair_price_router
from app.api.price_index import router as price_index_router
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.prediction import router as prediction_router
from app.api.location import router as location_router
from app.api.amenities import router as amenities_router
app = FastAPI(

    title="RentWise Yerevan API",
    description="Fair Rental Price Estimator for Yerevan",
    version="1.0.0"
)
app.include_router(prediction_router)
app.include_router(location_router)
app.include_router(amenities_router)
app.include_router(price_index_router)
app.include_router(yerevanestate_router)
app.include_router(unfair_price_router)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173"
    ],
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"]
)

@app.get("/")
def home():
    return {
        "project": "RentWise Yerevan",
        "status": "running",
        "message": "Welcome to RentWise API"
    }

@app.get("/health")
def health():
    return {"status": "healthy"}

@app.get("/api/project")
def project():
    return {
        "name": "RentWise Yerevan",
        "city": "Yerevan",
        "currency": "AMD",
        "description": "AI-powered rental housing fair-price estimator"
    }
