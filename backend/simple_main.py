from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pathlib import Path
import uvicorn

app = FastAPI(
    title="Local Health Advisor",
    description="Private wellness dashboard with AI insights",
    version="1.0.0"
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Health check endpoint
@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "message": "Local Health Advisor is running!",
        "version": "1.0.0"
    }

@app.get("/api/info")
def app_info():
    return {
        "name": "Local Health Advisor",
        "description": "Private wellness dashboard",
        "features": [
            "Local LLM analysis",
            "Garmin data integration", 
            "PDF lab report processing",
            "Correlation analysis",
            "Complete privacy"
        ]
    }

# Serve frontend static files
frontend_path = Path(__file__).parent.parent / "frontend"
if frontend_path.exists():
    app.mount("/", StaticFiles(directory=frontend_path, html=True), name="frontend")

if __name__ == "__main__":
    print("🏥 Local Health Advisor Backend Starting...")
    print("📱 Frontend: http://localhost:8000")
    print("📚 API Docs: http://localhost:8000/docs")
    uvicorn.run(app, host="127.0.0.1", port=8000, log_level="info")
