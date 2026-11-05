from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(
    title="RentWise Yerevan API",
    description="Fair Rental Price Estimator for Yerevan",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=False,
    allow_methods=["GET"],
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