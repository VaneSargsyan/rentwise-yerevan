"""Retired entry point. Use app.submission:create_submission_app for the website."""
from fastapi import FastAPI

from .api.location import router as location_router

app = FastAPI(title="RentWise retired legacy entry point")
app.include_router(location_router)


@app.get("/")
def home():
    return {"project": "RentWise Yerevan", "status": "legacy_retired"}


@app.get("/health")
def health():
    return {"status": "healthy"}


@app.get("/api/project")
def project():
    return {"name": "RentWise Yerevan", "city": "Yerevan", "currency": "AMD"}
