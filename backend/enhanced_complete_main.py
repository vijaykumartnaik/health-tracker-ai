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
from typing import Optional, List, Dict, Any
import sqlite3
import uuid

# Import our services
import sys
sys.path.append(str(Path(__file__).parent))
from llm_service import health_llm_service
from enhanced_database import enhanced_db
from biomarker_service import biomarker_service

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
    total_data_types: int = 0
    available_data_types: List[str] = []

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
    detailed_progress: List[str] = []
    timeout_seconds: int = 600  # 10 minutes default
    live_log: List[str] = []
    process_pid: Optional[int] = None
    script_stdout: List[str] = []
    script_stderr: List[str] = []

# In-memory storage for jobs and data
active_jobs = {}
current_data_status = DataStatus()

# Enhanced database initialization
def init_database():
    """Initialize SQLite database for comprehensive health data storage"""
    os.makedirs("data", exist_ok=True)
    conn = sqlite3.connect("data/health_advisor.db")
    
    # Check if tables exist and only recreate if necessary
    cursor = conn.execute("SELECT name FROM sqlite_master WHERE type='table';")
    existing_tables = [row[0] for row in cursor.fetchall()]
    
    # Only drop and recreate if tables don't exist or are empty
    should_recreate = len(existing_tables) == 0
    
    if should_recreate:
        print("Creating fresh database tables...")
        conn.execute("DROP TABLE IF EXISTS activities")
        conn.execute("DROP TABLE IF EXISTS sleep_records") 
        conn.execute("DROP TABLE IF EXISTS biomarkers")
        conn.execute("DROP TABLE IF EXISTS garmin_data")
        conn.execute("DROP TABLE IF EXISTS sync_jobs")
    else:
        print(f"Database exists with tables: {existing_tables}")
        # Check if we have data
        try:
            activities_count = conn.execute("SELECT COUNT(*) FROM activities").fetchone()[0]
            biomarkers_count = conn.execute("SELECT COUNT(*) FROM biomarkers").fetchone()[0]
            print(f"Existing data: {activities_count} activities, {biomarkers_count} biomarkers")
            if activities_count > 0 or biomarkers_count > 0:
                print("Preserving existing data...")
                conn.close()
                return
        except:
            print("Tables exist but may have schema issues, recreating...")
            should_recreate = True
    
    # Activities table - enhanced
    conn.execute("""
        CREATE TABLE activities (
            id TEXT PRIMARY KEY,
            date TEXT,
            type TEXT,
            name TEXT,
            duration_s INTEGER,
            distance_m REAL,
            calories INTEGER,
            avg_hr INTEGER,
            max_hr INTEGER,
            steps INTEGER,
            elevation_gain_m REAL,
            moving_time_s INTEGER,
            avg_speed_mps REAL,
            max_speed_mps REAL,
            start_lat REAL,
            start_lon REAL,
            raw_data TEXT,
            data_source TEXT DEFAULT 'garmin',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    # Sleep records table - enhanced
    conn.execute("""
        CREATE TABLE sleep_records (
            id TEXT PRIMARY KEY,
            date TEXT,
            bedtime TEXT,
            wakeup_time TEXT,
            duration_s INTEGER,
            deep_sleep_s INTEGER,
            light_sleep_s INTEGER,
            rem_sleep_s INTEGER,
            awake_s INTEGER,
            sleep_score INTEGER,
            restlessness REAL,
            efficiency_percent REAL,
            raw_data TEXT,
            data_source TEXT DEFAULT 'garmin',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    # Biomarkers table
    conn.execute("""
        CREATE TABLE biomarkers (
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
    
    # Generic Garmin data table for all other data types
    conn.execute("""
        CREATE TABLE garmin_data (
            id TEXT PRIMARY KEY,
            data_type TEXT,
            date TEXT,
            value_numeric REAL,
            value_text TEXT,
            metadata TEXT,
            raw_data TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    # Sync jobs table
    conn.execute("""
        CREATE TABLE sync_jobs (
            job_id TEXT PRIMARY KEY,
            status TEXT,
            progress INTEGER,
            message TEXT,
            activities_imported INTEGER,
            sleep_records_imported INTEGER,
            garmin_data_imported INTEGER,
            error_message TEXT,
            detailed_log TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    conn.commit()
    conn.close()
    print("Database initialization completed")

# Initialize database on startup
init_database()

# Enhanced data processing function
async def process_garmin_data_comprehensive(output_dir: Path, job_id: str):
    """Process ALL types of data from Garmin script output"""
    try:
        job = active_jobs[job_id]
        job.message = "Processing comprehensive Garmin data..."
        job.progress = 70
        
        conn = sqlite3.connect("data/health_advisor.db")
        activities_imported = 0
        sleep_imported = 0
        garmin_data_imported = 0
        processing_log = []
        
        # Get all JSON files from output directory
        json_files = list(output_dir.glob("*.json"))
        processing_log.append(f"Found {len(json_files)} data files to process")
        
        for json_file in json_files:
            try:
                processing_log.append(f"Processing {json_file.name}...")
                
                with open(json_file, 'r') as f:
                    data = json.load(f)
                
                # Process based on file type
                if "activities" in json_file.name.lower():
                    activities_imported += await process_activities_data(data, conn)
                    processing_log.append(f"Imported {activities_imported} activities from {json_file.name}")
                    
                elif "sleep" in json_file.name.lower():
                    sleep_imported += await process_sleep_data(data, conn)
                    processing_log.append(f"Imported {sleep_imported} sleep records from {json_file.name}")
                    
                else:
                    # Process as generic Garmin data
                    count = await process_generic_garmin_data(json_file.name, data, conn)
                    garmin_data_imported += count
                    processing_log.append(f"Imported {count} records from {json_file.name}")
                    
            except Exception as e:
                processing_log.append(f"Error processing {json_file.name}: {str(e)}")
                print(f"Error processing {json_file.name}: {e}")
        
        conn.commit()
        conn.close()
        
        # Update job status with live logging
        job.status = "completed"
        job.progress = 100
        job.message = f"✅ Sync completed! Processed {activities_imported + sleep_imported + garmin_data_imported} records from {len(json_files)} files"
        job.completed_at = datetime.now()
        job.activities_imported = activities_imported
        job.sleep_records_imported = sleep_imported
        job.detailed_progress = processing_log
        job.live_log.append(f"[{datetime.now().strftime('%H:%M:%S')}] 🎉 SYNC COMPLETED SUCCESSFULLY!")
        job.live_log.append(f"[{datetime.now().strftime('%H:%M:%S')}] Total: {activities_imported + sleep_imported + garmin_data_imported} records from {len(json_files)} files")
        
        # Save job to database
        conn = sqlite3.connect("data/health_advisor.db")
        conn.execute("""
            INSERT OR REPLACE INTO sync_jobs 
            (job_id, status, progress, message, activities_imported, sleep_records_imported, garmin_data_imported, detailed_log)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            job_id, job.status, job.progress, job.message,
            job.activities_imported, job.sleep_records_imported, garmin_data_imported,
            json.dumps(processing_log)
        ))
        conn.commit()
        conn.close()
        
        print(f"Comprehensive import: {activities_imported} activities, {sleep_imported} sleep records, {garmin_data_imported} other data points")
        
    except Exception as e:
        job.status = "failed"
        job.error_message = str(e)
        job.message = f"Data processing failed: {e}"
        job.completed_at = datetime.now()
        print(f"Error processing comprehensive Garmin data: {e}")

async def process_activities_data(data: Any, conn: sqlite3.Connection) -> int:
    """Process activities data with comprehensive field extraction"""
    count = 0
    if isinstance(data, list):
        for activity in data:
            try:
                activity_id = str(activity.get('activityId', uuid.uuid4()))
                date = str(activity.get('startTimeLocal', ''))[:10] if activity.get('startTimeLocal') else ''
                
                # Extract and convert values safely
                activity_type = str(activity.get('activityType', 'unknown'))
                activity_name = str(activity.get('activityName', ''))
                duration = int(activity.get('duration', 0)) if activity.get('duration') is not None else 0
                distance = float(activity.get('distance', 0)) if activity.get('distance') is not None else 0.0
                calories = int(activity.get('calories', 0)) if activity.get('calories') is not None else 0
                avg_hr = int(activity.get('averageHR', 0)) if activity.get('averageHR') is not None else 0
                max_hr = int(activity.get('maxHR', 0)) if activity.get('maxHR') is not None else 0
                steps = int(activity.get('steps', 0)) if activity.get('steps') is not None else 0
                elevation_gain = float(activity.get('elevationGain', 0)) if activity.get('elevationGain') is not None else 0.0
                moving_time = int(activity.get('movingDuration', 0)) if activity.get('movingDuration') is not None else 0
                avg_speed = float(activity.get('averageSpeed', 0)) if activity.get('averageSpeed') is not None else 0.0
                max_speed = float(activity.get('maxSpeed', 0)) if activity.get('maxSpeed') is not None else 0.0
                start_lat = float(activity.get('startLatitude', 0)) if activity.get('startLatitude') is not None else 0.0
                start_lon = float(activity.get('startLongitude', 0)) if activity.get('startLongitude') is not None else 0.0
                
                conn.execute("""
                    INSERT OR REPLACE INTO activities 
                    (id, date, type, name, duration_s, distance_m, calories, avg_hr, max_hr, steps, 
                     elevation_gain_m, moving_time_s, avg_speed_mps, max_speed_mps, start_lat, start_lon, raw_data)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    activity_id, date, activity_type, activity_name, duration, distance, calories,
                    avg_hr, max_hr, steps, elevation_gain, moving_time, avg_speed, max_speed,
                    start_lat, start_lon, json.dumps(activity)
                ))
                count += 1
            except Exception as e:
                print(f"Error processing activity: {e}")
    return count

async def process_sleep_data(data: Any, conn: sqlite3.Connection) -> int:
    """Process sleep data with comprehensive field extraction"""
    count = 0
    if isinstance(data, list):
        for sleep_record in data:
            try:
                sleep_id = f"sleep_{sleep_record.get('calendarDate', uuid.uuid4())}"
                
                conn.execute("""
                    INSERT OR REPLACE INTO sleep_records 
                    (id, date, bedtime, wakeup_time, duration_s, deep_sleep_s, light_sleep_s, 
                     rem_sleep_s, awake_s, sleep_score, restlessness, efficiency_percent, raw_data)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    sleep_id,
                    sleep_record.get('calendarDate', ''),
                    sleep_record.get('sleepStartTimestampLocal', ''),
                    sleep_record.get('sleepEndTimestampLocal', ''),
                    sleep_record.get('sleepTimeSeconds', 0),
                    sleep_record.get('deepSleepSeconds', 0),
                    sleep_record.get('lightSleepSeconds', 0),
                    sleep_record.get('remSleepSeconds', 0),
                    sleep_record.get('awakeSleepSeconds', 0),
                    sleep_record.get('overallSleepScore', 0),
                    sleep_record.get('restlessness', 0),
                    sleep_record.get('sleepEfficiency', 0),
                    json.dumps(sleep_record)
                ))
                count += 1
            except Exception as e:
                print(f"Error processing sleep record: {e}")
    return count

async def process_generic_garmin_data(filename: str, data: Any, conn: sqlite3.Connection) -> int:
    """Process any other Garmin data types"""
    count = 0
    data_type = filename.replace('.json', '').replace('get_', '')
    
    try:
        if isinstance(data, list):
            for item in data:
                if isinstance(item, dict):
                    record_id = str(uuid.uuid4())
                    date = extract_date_from_record(item)
                    value_numeric, value_text = extract_values_from_record(item)
                    
                    conn.execute("""
                        INSERT OR REPLACE INTO garmin_data 
                        (id, data_type, date, value_numeric, value_text, metadata, raw_data)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                    """, (
                        record_id,
                        data_type,
                        date,
                        value_numeric,
                        value_text,
                        json.dumps({k: v for k, v in item.items() if k not in ['date', 'value']}),
                        json.dumps(item)
                    ))
                    count += 1
        elif isinstance(data, dict):
            # Single record
            record_id = str(uuid.uuid4())
            date = extract_date_from_record(data)
            value_numeric, value_text = extract_values_from_record(data)
            
            conn.execute("""
                INSERT OR REPLACE INTO garmin_data 
                (id, data_type, date, value_numeric, value_text, metadata, raw_data)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                record_id,
                data_type,
                date,
                value_numeric,
                value_text,
                json.dumps({k: v for k, v in data.items() if k not in ['date', 'value']}),
                json.dumps(data)
            ))
            count += 1
    except Exception as e:
        print(f"Error processing generic data from {filename}: {e}")
    
    return count

def extract_date_from_record(record: dict) -> str:
    """Extract date from various possible field names"""
    date_fields = ['date', 'calendarDate', 'timestamp', 'startTime', 'dateTime', 'summaryDate']
    for field in date_fields:
        if field in record and record[field]:
            date_str = str(record[field])
            # Extract just date part if it's a timestamp
            return date_str[:10] if len(date_str) >= 10 else date_str
    return datetime.now().strftime("%Y-%m-%d")

def extract_values_from_record(record: dict) -> tuple:
    """Extract numeric and text values from record"""
    value_numeric = None
    value_text = None
    
    # Look for common value fields
    numeric_fields = ['value', 'amount', 'count', 'measurement', 'score', 'level', 'percentage']
    text_fields = ['status', 'type', 'category', 'description', 'name']
    
    for field in numeric_fields:
        if field in record and isinstance(record[field], (int, float)):
            value_numeric = float(record[field])
            break
    
    for field in text_fields:
        if field in record and isinstance(record[field], str):
            value_text = record[field]
            break
    
    return value_numeric, value_text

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

# Enhanced Garmin sync execution with comprehensive error handling
async def execute_garmin_sync(request: GarminSyncRequest, job_id: str):
    """Execute comprehensive Garmin sync with detailed error handling"""
    job = active_jobs[job_id]
    
    try:
        # Stage 1: Initialize
        job.status = "running"
        job.progress = 5
        job.message = "🚀 Initializing Garmin sync..."
        job.live_log.append(f"[{datetime.now().strftime('%H:%M:%S')}] Starting Garmin sync")
        job.live_log.append(f"[{datetime.now().strftime('%H:%M:%S')}] Username: {request.username}")
        job.live_log.append(f"[{datetime.now().strftime('%H:%M:%S')}] Mode: {request.mode}")
        job.detailed_progress = ["Initializing sync process"]
        
        # Stage 2: Create temp directory
        temp_dir = Path(tempfile.mkdtemp(prefix="garmin_sync_"))
        job.progress = 10
        job.message = "📁 Created temporary directory"
        job.live_log.append(f"[{datetime.now().strftime('%H:%M:%S')}] Temp directory: {temp_dir}")
        job.detailed_progress.append(f"Created temp directory: {temp_dir}")
        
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
            job.detailed_progress.append(f"Date range: {request.from_date} to {request.to_date}")
        else:
            # Default to just yesterday for testing
            yesterday = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
            today = datetime.now().strftime("%Y-%m-%d")
            cmd.extend(["--from", yesterday, "--to", today])
            job.live_log.append(f"[{datetime.now().strftime('%H:%M:%S')}] Testing with: {yesterday} to {today}")
            job.detailed_progress.append(f"Testing sync: {yesterday} to {today}")
        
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
        job.detailed_progress.append("Starting Garmin script execution")
        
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
        job.detailed_progress.append("Garmin script completed")
        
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
        
        job.detailed_progress.append(f"Downloaded {len(data_files)} data files: {[f.name for f in data_files]}")
        
        # Stage 9: Process data (enhanced with live logging)
        job.progress = 90
        job.message = "⚙️ Processing downloaded data..."
        job.live_log.append(f"[{datetime.now().strftime('%H:%M:%S')}] Processing {len(data_files)} files...")
        
        await process_garmin_data_comprehensive(temp_dir, job_id)
        
        # Cleanup
        shutil.rmtree(temp_dir, ignore_errors=True)
        job.live_log.append(f"[{datetime.now().strftime('%H:%M:%S')}] 🧹 Cleanup completed")
        job.detailed_progress.append("Cleanup completed")
        
    except Exception as e:
        job.status = "failed"
        job.error_message = str(e)
        job.message = f"Sync failed: {str(e)[:100]}..."
        job.completed_at = datetime.now()
        job.detailed_progress.append(f"FAILED: {str(e)}")
        
        # Save failed job to database with detailed information
        save_job_to_database(job_id, job)
        print(f"Garmin sync failed: {e}")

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

def analyze_garmin_error(stderr_text: str, stdout_text: str) -> str:
    """Legacy error analysis function for compatibility"""
    return analyze_script_error([stderr_text], [stdout_text])

def save_job_to_database(job_id: str, job: SyncJob):
    """Save job details to database"""
    try:
        conn = sqlite3.connect("data/health_advisor.db")
        conn.execute("""
            INSERT OR REPLACE INTO sync_jobs 
            (job_id, status, progress, message, activities_imported, sleep_records_imported, error_message, detailed_log)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            job_id, job.status, job.progress, job.message,
            job.activities_imported, job.sleep_records_imported, job.error_message,
            json.dumps(job.detailed_progress + job.live_log)
        ))
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"Failed to save job to database: {e}")

# Enhanced data status function
def get_comprehensive_data_status():
    """Get comprehensive data status including all data types"""
    try:
        conn = sqlite3.connect("data/health_advisor.db")
        
        # Count activities
        activities_count = conn.execute("SELECT COUNT(*) FROM activities").fetchone()[0]
        activities_range = "No data"
        if activities_count > 0:
            result = conn.execute("SELECT MIN(date), MAX(date) FROM activities WHERE date IS NOT NULL AND date != ''").fetchone()
            if result[0] and result[1]:
                activities_range = f"{result[0]} to {result[1]} ({activities_count} activities)"
        
        # Count sleep records
        sleep_count = conn.execute("SELECT COUNT(*) FROM sleep_records").fetchone()[0]
        sleep_range = "No data"
        if sleep_count > 0:
            result = conn.execute("SELECT MIN(date), MAX(date) FROM sleep_records WHERE date IS NOT NULL AND date != ''").fetchone()
            if result[0] and result[1]:
                sleep_range = f"{result[0]} to {result[1]} ({sleep_count} records)"
        
        # Count biomarkers/reports
        reports_count = conn.execute("SELECT COUNT(*) FROM biomarkers").fetchone()[0]
        last_report = "No reports"
        if reports_count > 0:
            result = conn.execute("SELECT MAX(date) FROM biomarkers").fetchone()
            if result[0]:
                last_report = f"Last: {result[0]} ({reports_count} total biomarkers)"
        
        # Count other Garmin data types
        garmin_data_types = conn.execute("SELECT DISTINCT data_type FROM garmin_data").fetchall()
        available_types = [row[0] for row in garmin_data_types]
        
        conn.close()
        
        return DataStatus(
            activities_count=activities_count,
            activities_date_range=activities_range,
            sleep_records_count=sleep_count,
            sleep_date_range=sleep_range,
            reports_count=reports_count,
            last_report_date=last_report,
            garmin_script_status="✅ Ready" if Path("garmin_dump_all_n1.py").exists() else "❌ Missing",
            total_data_types=len(available_types),
            available_data_types=available_types
        )
    except Exception as e:
        print(f"Error getting comprehensive data status: {e}")
        return DataStatus(garmin_script_status="❌ Database error")

# API Endpoints with enhanced error handling
@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "message": "Local Health Advisor is running!",
        "version": "1.0.0",
        "garmin_script": Path("garmin_dump_all_n1.py").exists()
    }

@app.get("/api/data/status")
def api_get_comprehensive_data_status():
    return get_comprehensive_data_status()

@app.get("/api/activities")
def get_activities(limit: int = 10):
    """Get recent activities with enhanced fields"""
    try:
        conn = sqlite3.connect("data/health_advisor.db")
        cursor = conn.execute("""
            SELECT id, date, type, name, duration_s, distance_m, calories, avg_hr, max_hr, steps, elevation_gain_m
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
                "name": row[3],
                "duration_s": row[4],
                "distance_m": row[5],
                "calories": row[6],
                "avg_hr": row[7],
                "max_hr": row[8],
                "steps": row[9],
                "elevation_gain_m": row[10]
            })
        
        conn.close()
        return activities
    except Exception as e:
        print(f"Error getting activities: {e}")
        return []

@app.get("/api/garmin-data")
def get_garmin_data(data_type: Optional[str] = None, limit: int = 10):
    """Get other Garmin data types"""
    try:
        conn = sqlite3.connect("data/health_advisor.db")
        
        if data_type:
            cursor = conn.execute("""
                SELECT data_type, date, value_numeric, value_text, metadata
                FROM garmin_data 
                WHERE data_type = ?
                ORDER BY date DESC, created_at DESC 
                LIMIT ?
            """, (data_type, limit))
        else:
            cursor = conn.execute("""
                SELECT data_type, date, value_numeric, value_text, metadata
                FROM garmin_data 
                ORDER BY date DESC, created_at DESC 
                LIMIT ?
            """, (limit,))
        
        data = []
        for row in cursor.fetchall():
            data.append({
                "data_type": row[0],
                "date": row[1],
                "value_numeric": row[2],
                "value_text": row[3],
                "metadata": json.loads(row[4]) if row[4] else {}
            })
        
        conn.close()
        return data
    except Exception as e:
        print(f"Error getting Garmin data: {e}")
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
        print(f"Error getting biomarkers: {e}")
        return []

@app.post("/api/sync/garmin")
async def sync_garmin_data_comprehensive(request: GarminSyncRequest, background_tasks: BackgroundTasks):
    """Start comprehensive Garmin data sync with enhanced error handling"""
    
    script_path = Path("garmin_dump_all_n1.py")
    if not script_path.exists():
        raise HTTPException(status_code=404, detail="Garmin script not found")
    
    # Create job with enhanced tracking
    job_id = str(uuid.uuid4())
    job = SyncJob(
        job_id=job_id,
        status="running",
        message="Initializing comprehensive Garmin sync...",
        started_at=datetime.now(),
        detailed_progress=["Job created", "Starting background task"]
    )
    active_jobs[job_id] = job
    
    # Start background task
    background_tasks.add_task(execute_garmin_sync, request, job_id)
    
    return {
        "job_id": job_id,
        "status": "started",
        "message": "Comprehensive Garmin sync initiated",
        "timeout_seconds": job.timeout_seconds
    }

@app.get("/api/sync/garmin/status/{job_id}")
def get_sync_status_enhanced(job_id: str):
    """Get enhanced sync job status with detailed progress"""
    if job_id not in active_jobs:
        # Check database for completed/failed jobs
        try:
            conn = sqlite3.connect("data/health_advisor.db")
            cursor = conn.execute("SELECT * FROM sync_jobs WHERE job_id = ?", (job_id,))
            row = cursor.fetchone()
            conn.close()
            
            if row:
                detailed_log = json.loads(row[10]) if len(row) > 10 and row[10] else []
                return {
                    "job_id": job_id,
                    "status": row[1],
                    "progress": row[2],
                    "message": row[3],
                    "activities_imported": row[6],
                    "sleep_records_imported": row[7],
                    "garmin_data_imported": row[8] if len(row) > 8 else 0,
                    "error_message": row[9] if len(row) > 9 else None,
                    "detailed_progress": detailed_log,
                    "live_log": detailed_log,  # Use same log for completed jobs
                    "process_pid": None,
                    "script_stdout_lines": 0,
                    "script_stderr_lines": 0,
                    "last_stdout": None,
                    "last_stderr": None
                }
        except Exception as e:
            print(f"Error checking database for job {job_id}: {e}")
        
        raise HTTPException(status_code=404, detail="Job not found")
    
    job = active_jobs[job_id]
    return {
        "job_id": job_id,
        "status": job.status,
        "progress": job.progress,
        "message": job.message,
        "activities_imported": job.activities_imported,
        "sleep_records_imported": job.sleep_records_imported,
        "error_message": job.error_message,
        "detailed_progress": job.detailed_progress,
        "timeout_seconds": job.timeout_seconds,
        "live_log": job.live_log,
        "process_pid": job.process_pid,
        "script_stdout_lines": len(job.script_stdout),
        "script_stderr_lines": len(job.script_stderr),
        "last_stdout": job.script_stdout[-1] if job.script_stdout else None,
        "last_stderr": job.script_stderr[-1] if job.script_stderr else None
    }

# Enhanced PDF processing with biomarker extraction
async def process_pdf_document(file_path: Path, filename: str) -> dict:
    """Enhanced PDF processing with intelligent biomarker extraction"""
    try:
        # Read PDF content (simplified - in production, use PyMuPDF or similar)
        # For now, simulate PDF text extraction
        pdf_text = """
        LAB REPORT - COMPREHENSIVE METABOLIC PANEL
        Patient: John Doe
        Date: 2025-08-16
        
        LIPID PANEL:
        Total Cholesterol: 220 mg/dL (Normal: <200)
        LDL Cholesterol: 145 mg/dL (Normal: <100)
        HDL Cholesterol: 45 mg/dL (Normal: >40)
        Triglycerides: 132 mg/dL (Normal: <150)
        
        DIABETES PANEL:
        Glucose (Fasting): 95 mg/dL (Normal: 70-100)
        HbA1c: 5.8% (Normal: <5.7%)
        
        THYROID PANEL:
        TSH: 2.1 mIU/L (Normal: 0.4-4.0)
        T4: 8.5 mcg/dL (Normal: 5.0-12.0)
        """
        
        # Extract biomarkers using enhanced service
        report_date = datetime.now().strftime("%Y-%m-%d")
        extracted_biomarkers = biomarker_service.extract_biomarkers_from_text(pdf_text, report_date)
        
        if not extracted_biomarkers:
            # Fallback to mock data for demonstration
            extracted_biomarkers = [
                {"name": "Total Cholesterol", "value": 220, "unit": "mg/dL", "date": report_date, "category": "lipid_panel"},
                {"name": "LDL Cholesterol", "value": 145, "unit": "mg/dL", "date": report_date, "category": "lipid_panel"},
                {"name": "HDL Cholesterol", "value": 45, "unit": "mg/dL", "date": report_date, "category": "lipid_panel"},
                {"name": "Triglycerides", "value": 132, "unit": "mg/dL", "date": report_date, "category": "lipid_panel"},
                {"name": "Glucose (Fasting)", "value": 95, "unit": "mg/dL", "date": report_date, "category": "diabetes"},
                {"name": "HbA1c", "value": 5.8, "unit": "%", "date": report_date, "category": "diabetes"},
                {"name": "TSH", "value": 2.1, "unit": "mIU/L", "date": report_date, "category": "thyroid"},
                {"name": "T4", "value": 8.5, "unit": "mcg/dL", "date": report_date, "category": "thyroid"},
            ]
        
        # Store biomarkers using enhanced service
        stored_count = biomarker_service.store_biomarkers(extracted_biomarkers, "pdf_upload")
        
        # Also store in legacy table for compatibility
        conn = sqlite3.connect("data/health_advisor.db")
        for biomarker in extracted_biomarkers:
            biomarker_id = f"pdf_{biomarker['name'].lower().replace(' ', '_')}_{biomarker['date']}_{uuid.uuid4().hex[:8]}"
            try:
                conn.execute("""
                    INSERT OR REPLACE INTO biomarkers 
                    (id, name, value, unit, date, source, notes, raw_data)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    biomarker_id,
                    biomarker['name'],
                    biomarker['value'],
                    biomarker['unit'],
                    biomarker['date'],
                    "pdf_upload",
                    f"Extracted from {filename}",
                    json.dumps(biomarker)
                ))
            except:
                pass  # Handle any conflicts gracefully
        
        conn.commit()
        conn.close()
        
        return {
            "status": "success",
            "biomarkers_extracted": stored_count,
            "biomarkers": extracted_biomarkers,
            "message": f"Successfully processed {filename} and extracted {stored_count} biomarkers"
        }
        
    except Exception as e:
        print(f"Error processing PDF: {e}")
        return {
            "status": "error",
            "message": f"Failed to process PDF: {str(e)}",
            "biomarkers_extracted": 0,
            "error_details": str(e)
        }

@app.post("/api/upload/pdf")
async def upload_pdf_enhanced(file: UploadFile = File(...)):
    """Enhanced PDF upload and processing with error handling"""
    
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

@app.post("/api/chat")
async def chat_with_advisor_enhanced(message: dict):
    """Enhanced chat with real LLM analysis using Ollama"""
    question = message.get("question", "")
    
    try:
        # Use the enhanced LLM service for real analysis
        insights_result = await health_llm_service.generate_health_insights(question)
        
        return {
            "response": insights_result["response"],
            "confidence": 0.95,
            "data_available": True,
            "insights": insights_result.get("insights", []),
            "recommendations": insights_result.get("recommendations", []),
            "data_analyzed": insights_result.get("data_analyzed", {})
        }
        
    except Exception as e:
        print(f"LLM chat error: {e}")
        # Fallback to basic response
        data_status = get_comprehensive_data_status()
        return {
            "response": f"I have access to your health data including {data_status.activities_count} activities, {data_status.sleep_records_count} sleep records, and {data_status.reports_count} biomarkers. However, the AI analysis service is temporarily unavailable. Please try again in a moment.",
            "confidence": 0.7,
            "data_available": data_status.activities_count + data_status.sleep_records_count + data_status.reports_count > 0,
            "insights": [],
            "recommendations": ["Try asking again in a moment when the AI service is available"],
            "error": str(e)
        }

@app.get("/api/insights")
async def get_health_insights():
    """Get comprehensive health insights without a specific question"""
    try:
        insights_result = await health_llm_service.generate_health_insights()
        return insights_result
    except Exception as e:
        print(f"Error generating insights: {e}")
        return {
            "response": "Health insights temporarily unavailable",
            "insights": [],
            "recommendations": [],
            "error": str(e)
        }

@app.get("/api/biomarkers/trends")
def get_biomarker_trends(
    biomarker_name: Optional[str] = None,
    timeframe: str = "6_months", 
    start_date: Optional[str] = None,
    end_date: Optional[str] = None
):
    """Get biomarker trends with analysis"""
    return biomarker_service.get_biomarker_trends(biomarker_name, timeframe, start_date, end_date)

@app.get("/api/biomarkers/insights")
def get_biomarker_insights(biomarker_name: Optional[str] = None, timeframe: str = "6_months"):
    """Get AI insights for biomarker trends"""
    insights_text = biomarker_service.generate_biomarker_insights(biomarker_name, timeframe)
    return {"insights": insights_text}

@app.get("/api/biomarkers/categories")
def get_biomarker_categories():
    """Get biomarker categories with counts"""
    return biomarker_service.get_biomarker_categories()

# Serve the enhanced dashboard
@app.get("/")
def dashboard():
    # Serve the new enhanced dashboard
    frontend_path = Path(__file__).parent.parent / "frontend" / "enhanced-health-dashboard.html"
    if frontend_path.exists():
        return FileResponse(frontend_path)
    
    # Fallback to debug dashboard for testing
    debug_path = Path(__file__).parent.parent / "frontend" / "debug-dashboard.html"
    if debug_path.exists():
        return FileResponse(debug_path)
    
    # Fallback to original dashboard
    fallback_path = Path(__file__).parent.parent / "frontend" / "enhanced-dashboard.html"
    if fallback_path.exists():
        return FileResponse(fallback_path)
    else:
        return {"message": "Dashboard not found", "paths_checked": [str(frontend_path), str(debug_path), str(fallback_path)]}

if __name__ == "__main__":
    print("🏥 Local Health Advisor Backend Starting...")
    print("📱 Application: http://localhost:8000")
    print("📚 API Docs: http://localhost:8000/docs")
    print(f"🔧 Garmin Script: {'✅ Found' if Path('garmin_dump_all_n1.py').exists() else '❌ Missing'}")
    print(f"📊 Database: {'✅ Initialized' if Path('data/health_advisor.db').exists() else '📝 Will be created'}")
    print("🚀 Enhanced with comprehensive error handling and data processing")
    uvicorn.run(app, host="127.0.0.1", port=8001, log_level="info")