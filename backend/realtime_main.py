from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel
from pathlib import Path
import uvicorn
import asyncio
import json
import os
import tempfile
import shutil
from datetime import datetime, timedelta
from typing import Optional, List
import sqlite3
import uuid

app = FastAPI(title="Real-time Health Advisor", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class GarminSyncRequest(BaseModel):
    username: str
    password: str
    mode: str = "incremental"
    from_date: Optional[str] = None
    to_date: Optional[str] = None

class SyncJob(BaseModel):
    job_id: str
    status: str = "pending"
    progress: int = 0
    message: str = ""
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    error_message: Optional[str] = None
    live_log: List[str] = []
    process_pid: Optional[int] = None
    script_stdout: List[str] = []
    script_stderr: List[str] = []

# In-memory storage
active_jobs = {}

def init_simple_database():
    """Initialize simple SQLite database"""
    os.makedirs("data", exist_ok=True)
    conn = sqlite3.connect("data/health_advisor.db")
    
    conn.execute("DROP TABLE IF EXISTS sync_jobs")
    
    conn.execute("""
        CREATE TABLE sync_jobs (
            job_id TEXT PRIMARY KEY,
            status TEXT,
            progress INTEGER,
            message TEXT,
            error_message TEXT,
            live_log TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    conn.commit()
    conn.close()

init_simple_database()

async def execute_garmin_sync_realtime(request: GarminSyncRequest, job_id: str):
    """Execute Garmin sync with real-time monitoring"""
    job = active_jobs[job_id]
    
    try:
        # Stage 1: Initialize
        job.status = "running"
        job.progress = 5
        job.message = "🚀 Initializing Garmin sync..."
        job.live_log.append(f"[{datetime.now().strftime('%H:%M:%S')}] Starting Garmin sync")
        job.live_log.append(f"[{datetime.now().strftime('%H:%M:%S')}] Username: {request.username}")
        job.live_log.append(f"[{datetime.now().strftime('%H:%M:%S')}] Mode: {request.mode}")
        
        # Stage 2: Create temp directory
        temp_dir = Path(tempfile.mkdtemp(prefix="garmin_sync_"))
        job.progress = 10
        job.message = "📁 Created temporary directory"
        job.live_log.append(f"[{datetime.now().strftime('%H:%M:%S')}] Temp directory: {temp_dir}")
        
        # Stage 3: Prepare command
        cmd = [
            "python", "garmin_dump_all_n1.py",
            "--email", request.username,
            "--password", request.password,
            "--out", str(temp_dir),
            "--rate-sleep", "0.1",  # Very conservative
            "--page-size", "10",    # Very small pages
            "--max-pages", "2"      # Limit to 2 pages for testing
        ]
        
        # Add date range
        if request.mode == "range" and request.from_date and request.to_date:
            cmd.extend(["--from", request.from_date, "--to", request.to_date])
            job.live_log.append(f"[{datetime.now().strftime('%H:%M:%S')}] Date range: {request.from_date} to {request.to_date}")
        else:
            # Default to just yesterday for testing
            yesterday = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
            today = datetime.now().strftime("%Y-%m-%d")
            cmd.extend(["--from", yesterday, "--to", today])
            job.live_log.append(f"[{datetime.now().strftime('%H:%M:%S')}] Testing with: {yesterday} to {today}")
        
        job.progress = 15
        job.message = "🔧 Command prepared"
        job.live_log.append(f"[{datetime.now().strftime('%H:%M:%S')}] Command: {' '.join(cmd[:3])} [credentials hidden] {' '.join(cmd[6:])}")
        
        # Stage 4: Check script exists
        if not Path("garmin_dump_all_n1.py").exists():
            raise Exception("❌ Garmin script not found")
        
        job.progress = 20
        job.message = "✅ Garmin script found"
        job.live_log.append(f"[{datetime.now().strftime('%H:%M:%S')}] Garmin script verified")
        
        # Stage 5: Start process with real-time monitoring
        job.progress = 25
        job.message = "🔄 Starting Garmin script..."
        job.live_log.append(f"[{datetime.now().strftime('%H:%M:%S')}] Launching Garmin script process...")
        
        process = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=Path.cwd()
        )
        
        job.process_pid = process.pid
        job.progress = 30
        job.message = f"🏃 Garmin script running (PID: {process.pid})"
        job.live_log.append(f"[{datetime.now().strftime('%H:%M:%S')}] Process started with PID: {process.pid}")
        
        # Stage 6: Monitor process in real-time
        stdout_task = asyncio.create_task(monitor_stdout(process.stdout, job))
        stderr_task = asyncio.create_task(monitor_stderr(process.stderr, job))
        
        # Wait for process with timeout
        try:
            job.progress = 35
            job.message = "⏳ Monitoring Garmin script execution..."
            job.live_log.append(f"[{datetime.now().strftime('%H:%M:%S')}] Monitoring script output...")
            
            # Wait for process to complete (with 5 minute timeout for testing)
            await asyncio.wait_for(process.wait(), timeout=300.0)
            
        except asyncio.TimeoutError:
            job.live_log.append(f"[{datetime.now().strftime('%H:%M:%S')}] ⏰ TIMEOUT: Killing process after 5 minutes")
            process.kill()
            await process.wait()
            raise Exception("⏰ Garmin script timed out after 5 minutes")
        
        # Cancel monitoring tasks
        stdout_task.cancel()
        stderr_task.cancel()
        
        # Stage 7: Check results
        job.progress = 70
        job.message = "🔍 Checking script results..."
        job.live_log.append(f"[{datetime.now().strftime('%H:%M:%S')}] Script completed with return code: {process.returncode}")
        
        if process.returncode != 0:
            error_details = analyze_script_error(job.script_stderr, job.script_stdout)
            job.live_log.append(f"[{datetime.now().strftime('%H:%M:%S')}] ❌ Script failed: {error_details}")
            raise Exception(f"❌ Garmin script failed: {error_details}")
        
        # Stage 8: Check downloaded files
        job.progress = 80
        job.message = "📄 Checking downloaded files..."
        data_files = list(temp_dir.glob("*.json"))
        job.live_log.append(f"[{datetime.now().strftime('%H:%M:%S')}] Found {len(data_files)} data files")
        
        for file in data_files:
            size = file.stat().st_size
            job.live_log.append(f"[{datetime.now().strftime('%H:%M:%S')}] - {file.name}: {size} bytes")
        
        if not data_files:
            job.live_log.append(f"[{datetime.now().strftime('%H:%M:%S')}] ⚠️ No data files downloaded")
            raise Exception("⚠️ No data files were downloaded - check credentials or date range")
        
        # Stage 9: Process data (simplified for testing)
        job.progress = 90
        job.message = "⚙️ Processing downloaded data..."
        job.live_log.append(f"[{datetime.now().strftime('%H:%M:%S')}] Processing {len(data_files)} files...")
        
        total_records = 0
        for file in data_files:
            try:
                with open(file, 'r') as f:
                    data = json.load(f)
                    if isinstance(data, list):
                        count = len(data)
                    else:
                        count = 1 if data else 0
                    total_records += count
                    job.live_log.append(f"[{datetime.now().strftime('%H:%M:%S')}] - {file.name}: {count} records")
            except Exception as e:
                job.live_log.append(f"[{datetime.now().strftime('%H:%M:%S')}] - Error reading {file.name}: {e}")
        
        # Stage 10: Complete
        job.status = "completed"
        job.progress = 100
        job.message = f"✅ Sync completed! Processed {total_records} records from {len(data_files)} files"
        job.completed_at = datetime.now()
        job.live_log.append(f"[{datetime.now().strftime('%H:%M:%S')}] 🎉 SYNC COMPLETED SUCCESSFULLY!")
        job.live_log.append(f"[{datetime.now().strftime('%H:%M:%S')}] Total: {total_records} records from {len(data_files)} files")
        
        # Cleanup
        shutil.rmtree(temp_dir, ignore_errors=True)
        job.live_log.append(f"[{datetime.now().strftime('%H:%M:%S')}] 🧹 Cleanup completed")
        
    except Exception as e:
        job.status = "failed"
        job.error_message = str(e)
        job.message = f"❌ Sync failed: {str(e)}"
        job.completed_at = datetime.now()
        job.live_log.append(f"[{datetime.now().strftime('%H:%M:%S')}] ❌ SYNC FAILED: {str(e)}")
        
        # Save to database
        save_job_to_db(job_id, job)

async def monitor_stdout(stdout, job):
    """Monitor stdout in real-time"""
    try:
        while True:
            line = await stdout.readline()
            if not line:
                break
            line_text = line.decode().strip()
            if line_text:
                timestamp = datetime.now().strftime('%H:%M:%S')
                job.script_stdout.append(line_text)
                job.live_log.append(f"[{timestamp}] STDOUT: {line_text}")
                
                # Update progress based on stdout content
                if "login" in line_text.lower():
                    job.message = "🔐 Authenticating with Garmin..."
                elif "downloading" in line_text.lower():
                    job.message = "📥 Downloading data..."
                    job.progress = min(job.progress + 5, 65)
                elif "processing" in line_text.lower():
                    job.message = "⚙️ Processing data..."
                elif "error" in line_text.lower():
                    job.live_log.append(f"[{timestamp}] ⚠️ POTENTIAL ERROR: {line_text}")
                    
    except Exception as e:
        job.live_log.append(f"[{datetime.now().strftime('%H:%M:%S')}] Error monitoring stdout: {e}")

async def monitor_stderr(stderr, job):
    """Monitor stderr in real-time"""
    try:
        while True:
            line = await stderr.readline()
            if not line:
                break
            line_text = line.decode().strip()
            if line_text:
                timestamp = datetime.now().strftime('%H:%M:%S')
                job.script_stderr.append(line_text)
                job.live_log.append(f"[{timestamp}] STDERR: {line_text}")
                
                # Check for specific errors
                if "authentication" in line_text.lower() or "login" in line_text.lower():
                    job.live_log.append(f"[{timestamp}] 🔐 Authentication issue detected")
                elif "rate" in line_text.lower() or "too many" in line_text.lower():
                    job.live_log.append(f"[{timestamp}] 🚫 Rate limiting detected")
                elif "network" in line_text.lower() or "connection" in line_text.lower():
                    job.live_log.append(f"[{timestamp}] 🌐 Network issue detected")
                    
    except Exception as e:
        job.live_log.append(f"[{datetime.now().strftime('%H:%M:%S')}] Error monitoring stderr: {e}")

def analyze_script_error(stderr_lines, stdout_lines):
    """Analyze script output for errors"""
    all_output = " ".join(stderr_lines + stdout_lines).lower()
    
    if "authentication" in all_output or "login" in all_output or "credentials" in all_output:
        return "Authentication failed - check username/password"
    elif "2fa" in all_output or "two-factor" in all_output:
        return "Two-factor authentication required"
    elif "rate" in all_output or "too many" in all_output:
        return "Rate limited by Garmin - wait and retry"
    elif "network" in all_output or "connection" in all_output:
        return "Network connection issue"
    elif stderr_lines:
        return f"Script error: {stderr_lines[-1][:100]}"
    else:
        return "Unknown script error"

def save_job_to_db(job_id: str, job: SyncJob):
    """Save job to database"""
    try:
        conn = sqlite3.connect("data/health_advisor.db")
        conn.execute("""
            INSERT OR REPLACE INTO sync_jobs 
            (job_id, status, progress, message, error_message, live_log)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            job_id, job.status, job.progress, job.message, 
            job.error_message, json.dumps(job.live_log)
        ))
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"Failed to save job: {e}")

# API Endpoints
@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "message": "Real-time Health Advisor running!",
        "version": "1.0.0",
        "garmin_script": Path("garmin_dump_all_n1.py").exists()
    }

@app.post("/api/sync/garmin")
async def start_realtime_sync(request: GarminSyncRequest, background_tasks: BackgroundTasks):
    """Start real-time monitored Garmin sync"""
    
    if not Path("garmin_dump_all_n1.py").exists():
        raise HTTPException(status_code=404, detail="Garmin script not found")
    
    job_id = str(uuid.uuid4())
    job = SyncJob(
        job_id=job_id,
        started_at=datetime.now(),
        live_log=[f"[{datetime.now().strftime('%H:%M:%S')}] Job created with ID: {job_id}"]
    )
    active_jobs[job_id] = job
    
    background_tasks.add_task(execute_garmin_sync_realtime, request, job_id)
    
    return {
        "job_id": job_id,
        "status": "started",
        "message": "Real-time Garmin sync started"
    }

@app.get("/api/sync/garmin/status/{job_id}")
def get_realtime_status(job_id: str):
    """Get real-time sync status with live log"""
    if job_id not in active_jobs:
        raise HTTPException(status_code=404, detail="Job not found")
    
    job = active_jobs[job_id]
    return {
        "job_id": job_id,
        "status": job.status,
        "progress": job.progress,
        "message": job.message,
        "error_message": job.error_message,
        "live_log": job.live_log,
        "process_pid": job.process_pid,
        "script_stdout_lines": len(job.script_stdout),
        "script_stderr_lines": len(job.script_stderr),
        "last_stdout": job.script_stdout[-1] if job.script_stdout else None,
        "last_stderr": job.script_stderr[-1] if job.script_stderr else None
    }

@app.get("/api/sync/garmin/kill/{job_id}")
def kill_sync_job(job_id: str):
    """Kill a running sync job"""
    if job_id not in active_jobs:
        raise HTTPException(status_code=404, detail="Job not found")
    
    job = active_jobs[job_id]
    if job.process_pid:
        try:
            import signal
            os.kill(job.process_pid, signal.SIGTERM)
            job.status = "killed"
            job.message = "❌ Job killed by user"
            job.live_log.append(f"[{datetime.now().strftime('%H:%M:%S')}] 💀 Job killed by user request")
            return {"message": f"Killed job {job_id}"}
        except Exception as e:
            return {"error": f"Failed to kill job: {e}"}
    else:
        return {"error": "No process to kill"}

@app.get("/")
def dashboard():
    frontend_path = Path(__file__).parent.parent / "frontend" / "realtime-dashboard.html"
    if frontend_path.exists():
        return FileResponse(frontend_path)
    else:
        return {"message": "Real-time Health Advisor", "frontend_path": str(frontend_path), "exists": False}

if __name__ == "__main__":
    print("🏥 Real-time Health Advisor Starting...")
    print("📱 Application: http://localhost:8002")
    print("🔧 Features: Real-time monitoring, Live logs, Process tracking")
    uvicorn.run(app, host="127.0.0.1", port=8002, log_level="info")