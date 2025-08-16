"""
Local Health Advisor - FastAPI Backend
Main application entry point
"""

from fastapi import FastAPI, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager
import uvicorn
import logging
from pathlib import Path

from core.config import get_settings
from core.database import init_database, close_database
from core.logging_config import setup_logging
from api.routes import api_router
from services.background_tasks import start_background_scheduler

# Setup logging
setup_logging()
logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan events"""
    # Startup
    logger.info("Starting Local Health Advisor...")
    await init_database()
    start_background_scheduler()
    
    yield
    
    # Shutdown  
    logger.info("Shutting down Local Health Advisor...")
    await close_database()

# Create FastAPI app
app = FastAPI(
    title="Local Health Advisor",
    description="Private, local-first wellness dashboard with AI insights",
    version="1.0.0",
    lifespan=lifespan
)

# Get settings
settings = get_settings()

# Configure CORS for local development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API routes
app.include_router(api_router, prefix="/api/v1")

# Serve frontend static files
frontend_dist = Path(__file__).parent.parent / "frontend" / "dist"
if frontend_dist.exists():
    app.mount("/", StaticFiles(directory=frontend_dist, html=True), name="frontend")

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "version": "1.0.0",
        "database": "connected"
    }

@app.get("/api/v1/info")
async def app_info():
    """Application information"""
    return {
        "name": "Local Health Advisor",
        "version": "1.0.0", 
        "description": "Private wellness dashboard with AI insights",
        "privacy": "local-first",
        "llm_backend": "ollama"
    }

if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="127.0.0.1",
        port=8000,
        reload=True,
        log_level="info"
    )