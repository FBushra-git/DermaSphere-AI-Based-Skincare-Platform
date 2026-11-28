from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app import models  # noqa: F401 — load model metadata before table creation
from app.api import (
    admin,
    assistant,
    auth,
    catalog,
    education,
    payments,
    products,
    profile,
    reports,
    routines,
    seller,
    shop,
)
from app.core.config import settings
from app.core.database import Base, SessionLocal, engine
from app.seed_catalog import seed_default_catalog


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    with SessionLocal.begin() as db:
        seed_default_catalog(db)
    yield


app = FastAPI(
    title="DermaSphere API",
    version="0.1.0",
    description="Skincare marketplace and personalized skincare services",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)
app.include_router(auth.router)
app.include_router(products.router)
app.include_router(catalog.router)
app.include_router(profile.router)
app.include_router(shop.router)
app.include_router(payments.router)
app.include_router(seller.router)
app.include_router(routines.router)
app.include_router(admin.router)
app.include_router(assistant.router)
app.include_router(education.router)
app.include_router(reports.router)


@app.get("/api/health", tags=["health"])
def health():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503, detail="Database connection is unavailable"
        ) from exc
    return {"status": "ok", "service": "dermasphere-api"}
