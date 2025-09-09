"""
Main FastAPI application
"""

import os
import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .config.security import load_ip_whitelist
from .models.database import init_database
from .api.middleware import ip_whitelist_middleware
from .api.addresses import router as addresses_router
from .api.admin import router as admin_router
from .services.background_service import background_worker

# Global background worker task
background_worker_task = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan events"""
    global background_worker_task
    
    # Startup
    init_database()
    print("🚀 Database initialized successfully")
    load_ip_whitelist()
    print("🛡️  IP whitelist loaded successfully")
    
    # Start background worker
    background_worker_task = asyncio.create_task(background_worker())
    print("🔄 Background worker started")
    
    yield
    
    # Shutdown
    if background_worker_task:
        background_worker_task.cancel()
        try:
            await background_worker_task
        except asyncio.CancelledError:
            pass
    print("🔒 Application shutting down")

def create_app() -> FastAPI:
    """Create and configure FastAPI application"""
    
    # Initialize FastAPI app
    app = FastAPI(
        title="Solana Transaction Monitor",
        description="Professional Solana address monitoring with real-time data",
        version="2.0.0",
        lifespan=lifespan
    )
    
    # Add CORS middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    
    # Add IP whitelisting middleware
    app.middleware("http")(ip_whitelist_middleware)
    
    # Include API routers
    app.include_router(addresses_router, prefix="/api", tags=["addresses"])
    app.include_router(admin_router, prefix="/api", tags=["admin"])
    
    # Create static directory if it doesn't exist
    if not os.path.exists("static"):
        os.makedirs("static")
        os.makedirs("static/css", exist_ok=True)
        os.makedirs("static/js", exist_ok=True)
    
    # Serve static files (frontend)
    app.mount("/", StaticFiles(directory="static", html=True), name="static")
    
    return app

# Create the app instance
app = create_app()
