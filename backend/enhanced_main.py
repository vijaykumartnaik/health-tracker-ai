from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel
from pathlib import Path
import uvicorn
import subprocess
import asyncio
import json
from datetime import datetime
from typing import Optional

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

# Data models
class GarminSyncRequest(BaseModel):
    username: str
    password: str
    mode: str = "incremental"  # incremental, range, full
    from_date: Optional[str] = None
    to_date: Optional[str] = None

class DataStatus(BaseModel):
    activities_count: int = 0
    activities_date_range: str = "No data"
    sleep_records_count: int = 0
    sleep_date_range: str = "No data"
    reports_count: int = 0
    last_report_date: str = "No reports"

# Global data status (in production, this would come from database)
current_data_status = DataStatus()

# Health check endpoint
@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "message": "Local Health Advisor is running!",
        "version": "1.0.0",
        "garmin_script": Path("garmin_dump_all_n1.py").exists()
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

# Data status endpoint
@app.get("/api/data/status")
def get_data_status():
    return current_data_status

# Garmin sync endpoint
@app.post("/api/sync/garmin")
async def sync_garmin_data(request: GarminSyncRequest):
    """Sync Garmin data using the garmin_dump_all_n1.py script"""
    
    script_path = Path("garmin_dump_all_n1.py")
    if not script_path.exists():
        raise HTTPException(status_code=404, detail="Garmin script not found")
    
    try:
        # Prepare command arguments
        cmd = ["python", str(script_path)]
        
        # Add authentication (script should accept these as args or env vars)
        # Note: In production, handle credentials more securely
        
        if request.mode == "range" and request.from_date and request.to_date:
            cmd.extend(["--from", request.from_date, "--to", request.to_date])
        elif request.mode == "incremental":
            # For incremental, use last 7 days as default
            from datetime import timedelta
            end_date = datetime.now()
            start_date = end_date - timedelta(days=7)
            cmd.extend(["--from", start_date.strftime("%Y-%m-%d"), "--to", end_date.strftime("%Y-%m-%d")])
        
        # Create output file
        output_file = f"garmin_data_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        cmd.extend(["--output", output_file])
        
        # Note: For security, credentials should be passed via environment variables
        # The actual script execution would need to be modified to accept credentials properly
        
        return {
            "status": "started",
            "message": "Garmin sync initiated",
            "mode": request.mode,
            "output_file": output_file,
            "estimated_time": "2-5 minutes"
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Sync failed: {str(e)}")

# Mock endpoint for sync status
@app.get("/api/sync/garmin/status/{job_id}")
def get_sync_status(job_id: str):
    # In production, this would track actual sync jobs
    return {
        "job_id": job_id,
        "status": "completed",
        "progress": 100,
        "message": "Sync completed successfully",
        "activities_imported": 25,
        "sleep_records_imported": 7,
        "date_range": "2024-01-01 to 2024-01-15"
    }

# Chat endpoint (placeholder)
@app.post("/api/chat")
async def chat_with_advisor(message: dict):
    """Chat with AI health advisor"""
    question = message.get("question", "")
    
    # Placeholder response - in production, this would call the LLM service
    await asyncio.sleep(1)  # Simulate processing time
    
    return {
        "response": f"Thank you for asking about '{question}'. This is a placeholder response. Once your health data is synced, I'll provide personalized insights based on your actual metrics, trends, and correlations.",
        "confidence": 0.8,
        "sources": ["placeholder"],
        "recommendations": [
            "Sync your Garmin data to get activity-based insights",
            "Upload lab reports for biomarker analysis",
            "Set up health goals for personalized tracking"
        ]
    }

# PDF upload endpoint (placeholder)
@app.post("/api/upload/pdf")
async def upload_pdf():
    """Upload and process PDF lab reports"""
    return {
        "status": "success",
        "message": "PDF upload endpoint ready",
        "biomarkers_extracted": 0,
        "processing_time": "N/A"
    }

# Serve the enhanced dashboard as the main page
@app.get("/")
def dashboard():
    frontend_path = Path(__file__).parent.parent / "frontend" / "enhanced-dashboard.html"
    if frontend_path.exists():
        return FileResponse(frontend_path)
    else:
        return {"message": "Enhanced dashboard not found", "path": str(frontend_path)}

if __name__ == "__main__":
    print("🏥 Local Health Advisor Backend Starting...")
    print("📱 Enhanced Dashboard: http://localhost:8000")
    print("📚 API Docs: http://localhost:8000/docs")
    print(f"🔧 Garmin Script: {'✅ Found' if Path('garmin_dump_all_n1.py').exists() else '❌ Missing'}")
    uvicorn.run(app, host="127.0.0.1", port=8000, log_level="info")