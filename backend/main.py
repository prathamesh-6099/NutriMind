"""
NutriMind Backend — FastAPI Entry Point

A smart food coaching API powered by Google Gemini and Firebase.
"""

import os
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# Load environment variables from .env file
load_dotenv()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan handler.
    Runs startup logic before yielding, and shutdown logic after.
    """
    # --- Startup ---
    print("🚀 NutriMind backend starting up...")
    yield
    # --- Shutdown ---
    print("🛑 NutriMind backend shutting down...")


# Initialize FastAPI application
app = FastAPI(
    title="NutriMind API",
    description="Smart food coaching API powered by Gemini AI",
    version="0.1.0",
    lifespan=lifespan,
)

# Configure CORS — allow frontend origins
# In production, replace "*" with your actual frontend URL
allowed_origins = os.getenv("ALLOWED_ORIGINS", "http://localhost:3000").split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/", tags=["Root"])
async def root():
    """
    Root endpoint — confirms the API is running.
    """
    return {
        "app": "NutriMind API",
        "version": "0.1.0",
        "status": "running",
        "message": "Welcome to NutriMind — your smart food coach!",
    }


@app.get("/health", tags=["Health"])
async def health_check():
    """
    Health check endpoint for Cloud Run and monitoring.
    Returns service status and environment info.
    """
    return {
        "status": "healthy",
        "service": "nutrimind-backend",
        "environment": os.getenv("ENVIRONMENT", "development"),
    }
