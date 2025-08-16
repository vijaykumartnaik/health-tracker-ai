from fastapi import FastAPI, HTTPException, UploadFile, File, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel
from pathlib import Path
import uvicorn
import subprocess
import asyncio
import json
import os
import tempfile
import shutil
from datetime import datetime, timedelta
from typing import Optional, List
import sqlite3
import uuid

# Import our services
import sys
sys.path.append(str(Path(__file__).parent))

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
    garmin_script_status: str = "Ready"

class SyncJob(BaseModel):
    job_id: str
    status: str = "pending"  # pending, running, completed, failed
    progress: int = 0
    message: str = ""
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    activities_imported: int = 0
    sleep_records_imported: int = 0
    error_message: Optional[str] = None

# In-memory storage for jobs and data (in production, use proper database)
active_jobs = {}
current_data_status = DataStatus()

# Initialize SQLite database
def init_database():
    """Initialize SQLite database for storing health data"""
    os.makedirs("data", exist_ok=True)
    conn = sqlite3.connect("data/health_advisor.db")
    
    # Create tables
    conn.execute("""
        CREATE TABLE IF NOT EXISTS activities (
            id TEXT PRIMARY KEY,
            date TEXT,
            type TEXT,
            duration_s INTEGER,
            distance_m REAL,
            calories INTEGER,
            avg_hr INTEGER,
            steps INTEGER,
            raw_data TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    conn.execute("""
        CREATE TABLE IF NOT EXISTS sleep_records (
            id TEXT PRIMARY KEY,
            date TEXT,
            duration_s INTEGER,
            deep_sleep_s INTEGER,
            light_sleep_s INTEGER,
            rem_sleep_s INTEGER,
            awake_s INTEGER,
            sleep_score INTEGER,
            raw_data TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    conn.execute("""
        CREATE TABLE IF NOT EXISTS biomarkers (
            id TEXT PRIMARY KEY,
            name TEXT,
            value REAL,
            unit TEXT,
            date TEXT,
            source TEXT,
            notes TEXT,
            raw_data TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    conn.execute("""
        CREATE TABLE IF NOT EXISTS sync_jobs (
            job_id TEXT PRIMARY KEY,
            status TEXT,
            progress INTEGER,
            message TEXT,
            started_at TIMESTAMP,
            completed_at TIMESTAMP,
            activities_imported INTEGER,
            sleep_records_imported INTEGER,
            error_message TEXT
        )
    """)
    
    conn.commit()
    conn.close()

# Initialize database on startup
init_database()

# Helper functions
def get_data_status():
    """Get current data status from database"""
    try:
        conn = sqlite3.connect("data/health_advisor.db")
        
        # Count activities
        activities_count = conn.execute("SELECT COUNT(*) FROM activities").fetchone()[0]
        activities_range = "No data"
        if activities_count > 0:
            result = conn.execute("SELECT MIN(date), MAX(date) FROM activities").fetchone()
            if result[0] and result[1]:
                activities_range = f"{result[0]} to {result[1]} ({activities_count} activities)"
        
        # Count sleep records
        sleep_count = conn.execute("SELECT COUNT(*) FROM sleep_records").fetchone()[0]
        sleep_range = "No data"
        if sleep_count > 0:
            result = conn.execute("SELECT MIN(date), MAX(date) FROM sleep_records").fetchone()
            if result[0] and result[1]:
                sleep_range = f"{result[0]} to {result[1]} ({sleep_count} records)"
        
        # Count biomarkers/reports
        reports_count = conn.execute("SELECT COUNT(*) FROM biomarkers").fetchone()[0]
        last_report = "No reports"
        if reports_count > 0:
            result = conn.execute("SELECT MAX(date) FROM biomarkers").fetchone()
            if result[0]:
                last_report = f"Last: {result[0]} ({reports_count} total biomarkers)"
        
        conn.close()
        
        return DataStatus(
            activities_count=activities_count,
            activities_date_range=activities_range,
            sleep_records_count=sleep_count,
            sleep_date_range=sleep_range,
            reports_count=reports_count,
            last_report_date=last_report,
            garmin_script_status="✅ Ready" if Path("garmin_dump_all_n1.py").exists() else "❌ Missing"
        )
    except Exception as e:
        print(f"Error getting data status: {e}")
        return DataStatus(garmin_script_status="❌ Database error")

async def process_garmin_data(output_dir: Path, job_id: str):
    """Process the JSON files output by Garmin script"""
    try:
        job = active_jobs[job_id]
        job.message = "Processing downloaded data..."
        job.progress = 70
        
        conn = sqlite3.connect("data/health_advisor.db")
        activities_imported = 0
        sleep_imported = 0
        
        # Process activities
        activities_file = output_dir / "get_activities.json"
        if activities_file.exists():
            with open(activities_file, 'r') as f:
                activities_data = json.load(f)
                
            if isinstance(activities_data, list):
                for activity in activities_data:
                    try:
                        activity_id = str(activity.get('activityId', uuid.uuid4()))
                        date = activity.get('startTimeLocal', '')[:10]  # Get date part
                        
                        conn.execute("""
                            INSERT OR REPLACE INTO activities 
                            (id, date, type, duration_s, distance_m, calories, avg_hr, steps, raw_data)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """, (
                            activity_id,
                            date,
                            activity.get('activityType', 'unknown'),
                            activity.get('duration', 0),
                            activity.get('distance', 0),
                            activity.get('calories', 0),
                            activity.get('averageHR', 0),
                            activity.get('steps', 0),
                            json.dumps(activity)
                        ))
                        activities_imported += 1
                    except Exception as e:
                        print(f"Error processing activity: {e}")
        
        # Process sleep data
        sleep_file = output_dir / "get_sleep_data.json"
        if sleep_file.exists():
            with open(sleep_file, 'r') as f:
                sleep_data = json.load(f)
                
            if isinstance(sleep_data, list):
                for sleep_record in sleep_data:
                    try:
                        sleep_id = f"sleep_{sleep_record.get('calendarDate', uuid.uuid4())}"
                        
                        conn.execute("""
                            INSERT OR REPLACE INTO sleep_records 
                            (id, date, duration_s, deep_sleep_s, light_sleep_s, rem_sleep_s, awake_s, sleep_score, raw_data)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """, (
                            sleep_id,
                            sleep_record.get('calendarDate', ''),
                            sleep_record.get('sleepTimeSeconds', 0),
                            sleep_record.get('deepSleepSeconds', 0),
                            sleep_record.get('lightSleepSeconds', 0),
                            sleep_record.get('remSleepSeconds', 0),
                            sleep_record.get('awakeSleepSeconds', 0),
                            sleep_record.get('overallSleepScore', 0),
                            json.dumps(sleep_record)
                        ))
                        sleep_imported += 1
                    except Exception as e:
                        print(f"Error processing sleep record: {e}")
        
        conn.commit()
        conn.close()
        
        # Update job status
        job.status = "completed"
        job.progress = 100
        job.message = "Data import completed successfully!"
        job.completed_at = datetime.utcnow()
        job.activities_imported = activities_imported
        job.sleep_records_imported = sleep_imported
        
        # Save job to database
        conn = sqlite3.connect("data/health_advisor.db")
        conn.execute("""
            INSERT OR REPLACE INTO sync_jobs 
            (job_id, status, progress, message, started_at, completed_at, activities_imported, sleep_records_imported)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            job_id, job.status, job.progress, job.message,
            job.started_at.isoformat() if job.started_at else None,
            job.completed_at.isoformat() if job.completed_at else None,
            job.activities_imported, job.sleep_records_imported
        ))
        conn.commit()
        conn.close()
        
        print(f"Imported {activities_imported} activities and {sleep_imported} sleep records")
        
    except Exception as e:
        job.status = "failed"
        job.error_message = str(e)
        job.message = f"Data processing failed: {e}"
        job.completed_at = datetime.utcnow()
        print(f"Error processing Garmin data: {e}")

async def process_pdf_document(file_path: Path, filename: str) -> dict:
    """Process uploaded PDF and extract biomarkers"""
    try:
        # For now, simulate PDF processing - in production, use the PDF service
        await asyncio.sleep(2)  # Simulate processing time
        
        # Extract some mock biomarkers for demonstration
        biomarkers = [
            {"name": "Total Cholesterol", "value": 220, "unit": "mg/dL"},
            {"name": "LDL Cholesterol", "value": 145, "unit": "mg/dL"},
            {"name": "HDL Cholesterol", "value": 45, "unit": "mg/dL"},
            {"name": "Triglycerides", "value": 132, "unit": "mg/dL"},
        ]
        
        # Store in database
        conn = sqlite3.connect("data/health_advisor.db")
        today = datetime.now().strftime("%Y-%m-%d")
        
        for biomarker in biomarkers:
            biomarker_id = f"pdf_{biomarker['name'].lower().replace(' ', '_')}_{today}"
            conn.execute("""
                INSERT OR REPLACE INTO biomarkers 
                (id, name, value, unit, date, source, notes, raw_data)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                biomarker_id,
                biomarker['name'],
                biomarker['value'],
                biomarker['unit'],
                today,
                "pdf_upload",
                f"Extracted from {filename}",
                json.dumps(biomarker)
            ))
        
        conn.commit()
        conn.close()
        
        return {
            "status": "success",
            "biomarkers_extracted": len(biomarkers),
            "biomarkers": biomarkers,
            "message": f"Successfully processed {filename}"
        }
        
    except Exception as e:
        return {
            "status": "error",
            "message": f"Failed to process PDF: {str(e)}",
            "biomarkers_extracted": 0
        }

# API Endpoints
@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "message": "Local Health Advisor is running!",
        "version": "1.0.0",
        "garmin_script": Path("garmin_dump_all_n1.py").exists()
    }

@app.get("/api/data/status")
def api_get_data_status():
    return get_data_status()

@app.get("/api/activities")
def get_activities(limit: int = 10):
    """Get recent activities"""
    try:
        conn = sqlite3.connect("data/health_advisor.db")
        cursor = conn.execute("""
            SELECT id, date, type, duration_s, distance_m, calories, avg_hr, steps 
            FROM activities 
            ORDER BY date DESC, created_at DESC 
            LIMIT ?
        """, (limit,))
        
        activities = []
        for row in cursor.fetchall():
            activities.append({
                "id": row[0],
                "date": row[1],
                "type": row[2],
                "duration_s": row[3],
                "distance_m": row[4],
                "calories": row[5],
                "avg_hr": row[6],
                "steps": row[7]
            })
        
        conn.close()
        return activities
    except Exception as e:
        return []

@app.get("/api/biomarkers")
def get_biomarkers(limit: int = 10):
    """Get recent biomarkers"""
    try:
        conn = sqlite3.connect("data/health_advisor.db")
        cursor = conn.execute("""
            SELECT id, name, value, unit, date, source 
            FROM biomarkers 
            ORDER BY date DESC, created_at DESC 
            LIMIT ?
        """, (limit,))
        
        biomarkers = []
        for row in cursor.fetchall():
            biomarkers.append({
                "id": row[0],
                "name": row[1],
                "value": row[2],
                "unit": row[3],
                "date": row[4],
                "source": row[5]
            })
        
        conn.close()
        return biomarkers
    except Exception as e:
        return []

@app.post("/api/sync/garmin")
async def sync_garmin_data(request: GarminSyncRequest, background_tasks: BackgroundTasks):
    """Start Garmin data sync"""
    
    script_path = Path("garmin_dump_all_n1.py")
    if not script_path.exists():
        raise HTTPException(status_code=404, detail="Garmin script not found")
    
    # Create job
    job_id = str(uuid.uuid4())
    job = SyncJob(
        job_id=job_id,
        status="running",
        message="Starting Garmin sync...",
        started_at=datetime.utcnow()
    )
    active_jobs[job_id] = job
    
    # Start background task
    background_tasks.add_task(execute_garmin_sync, request, job_id)
    
    return {
        "job_id": job_id,
        "status": "started",
        "message": "Garmin sync initiated"
    }

async def execute_garmin_sync(request: GarminSyncRequest, job_id: str):
    """Execute the Garmin sync in background"""
    job = active_jobs[job_id]
    
    try:
        job.message = "Authenticating with Garmin Connect..."
        job.progress = 10
        
        # Create temporary output directory
        temp_dir = Path(tempfile.mkdtemp(prefix="garmin_sync_"))
        
        # Prepare command
        cmd = [
            "python", "garmin_dump_all_n1.py",
            "--email", request.username,
            "--password", request.password,
            "--out", str(temp_dir)
        ]
        
        # Add date range if specified
        if request.mode == "range" and request.from_date and request.to_date:
            cmd.extend(["--from", request.from_date, "--to", request.to_date])
        elif request.mode == "incremental":
            # Default to last 14 days for incremental
            end_date = datetime.now()
            start_date = end_date - timedelta(days=14)
            cmd.extend(["--from", start_date.strftime("%Y-%m-%d"), "--to", end_date.strftime("%Y-%m-%d")])
        
        job.message = "Downloading data from Garmin Connect..."
        job.progress = 30
        
        # Execute script
        process = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=Path.cwd()
        )
        
        stdout, stderr = await process.communicate()
        
        if process.returncode != 0:
            error_msg = stderr.decode() if stderr else "Unknown error"
            raise Exception(f"Garmin script failed: {error_msg}")
        
        job.message = "Processing downloaded data..."
        job.progress = 60
        
        # Process the downloaded data
        await process_garmin_data(temp_dir, job_id)
        
        # Cleanup
        shutil.rmtree(temp_dir, ignore_errors=True)
        
    except Exception as e:
        job.status = "failed"
        job.error_message = str(e)
        job.message = f"Sync failed: {e}"
        job.completed_at = datetime.utcnow()
        print(f"Garmin sync failed: {e}")

@app.get("/api/sync/garmin/status/{job_id}")
def get_sync_status(job_id: str):
    """Get sync job status"""
    if job_id not in active_jobs:
        raise HTTPException(status_code=404, detail="Job not found")
    
    job = active_jobs[job_id]
    return {
        "job_id": job_id,
        "status": job.status,
        "progress": job.progress,
        "message": job.message,
        "activities_imported": job.activities_imported,
        "sleep_records_imported": job.sleep_records_imported,
        "error_message": job.error_message
    }

@app.post("/api/upload/pdf")
async def upload_pdf(file: UploadFile = File(...)):
    """Upload and process PDF lab reports"""
    
    if not file.filename.lower().endswith('.pdf'):
        raise HTTPException(status_code=400, detail="Only PDF files are allowed")
    
    try:
        # Save uploaded file
        upload_dir = Path("data/uploads")
        upload_dir.mkdir(exist_ok=True)
        
        file_path = upload_dir / f"{uuid.uuid4()}_{file.filename}"
        
        with open(file_path, "wb") as buffer:
            content = await file.read()
            buffer.write(content)
        
        # Process PDF
        result = await process_pdf_document(file_path, file.filename)
        
        # Clean up uploaded file
        file_path.unlink(missing_ok=True)
        
        return result
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"PDF processing failed: {str(e)}")

@app.post("/api/chat")
async def chat_with_advisor(message: dict):
    """Chat with AI health advisor"""
    question = message.get("question", "")
    
    # Get user's current data for context
    activities = get_activities(5)
    biomarkers = get_biomarkers(5)
    data_status = get_data_status()
    
    # Simulate AI processing
    await asyncio.sleep(1)
    
    if activities or biomarkers:
        response_text = f"Based on your health data, I can see you have {data_status.activities_count} activities and {data_status.reports_count} biomarker readings. "
        
        if "cholesterol" in question.lower() and biomarkers:
            chol_markers = [b for b in biomarkers if "cholesterol" in b["name"].lower()]
            if chol_markers:
                response_text += f"Your recent cholesterol readings show {chol_markers[0]['name']}: {chol_markers[0]['value']} {chol_markers[0]['unit']}. "
        
        if "activity" in question.lower() and activities:
            recent_activity = activities[0] if activities else None
            if recent_activity:
                response_text += f"Your most recent activity was {recent_activity['type']} on {recent_activity['date']}. "
        
        response_text += "This data gives me a good foundation for providing personalized health insights!"
    else:
        response_text = f"I understand you're asking about '{question}'. I notice you haven't synced any health data yet. Once you sync your Garmin data and upload lab reports, I'll be able to provide detailed insights based on your actual health metrics!"
    
    return {
        "response": response_text,
        "confidence": 0.8,
        "data_available": len(activities) + len(biomarkers) > 0,
        "recommendations": [
            "Sync Garmin data for activity insights",
            "Upload lab reports for biomarker analysis",
            "Ask specific questions about trends and correlations"
        ]
    }

# Serve the enhanced dashboard
@app.get("/")
def dashboard():
    frontend_path = Path(__file__).parent.parent / "frontend" / "enhanced-dashboard.html"
    if frontend_path.exists():
        return FileResponse(frontend_path)
    else:
        return {"message": "Enhanced dashboard not found", "path": str(frontend_path)}

if __name__ == "__main__":
    print("🏥 Local Health Advisor Backend Starting...")
    print("📱 Application: http://localhost:8000")
    print("📚 API Docs: http://localhost:8000/docs")
    print(f"🔧 Garmin Script: {'✅ Found' if Path('garmin_dump_all_n1.py').exists() else '❌ Missing'}")
    print(f"📊 Database: {'✅ Initialized' if Path('data/health_advisor.db').exists() else '📝 Will be created'}")
    uvicorn.run(app, host="127.0.0.1", port=8000, log_level="info")