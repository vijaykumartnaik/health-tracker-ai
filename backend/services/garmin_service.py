"""
Garmin data ingestion service with incremental sync support
Wraps the existing garmin_dump_all_n1.py script
"""

import asyncio
import subprocess
import json
import hashlib
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Any
import logging

from sqlalchemy.orm import Session
from core.config import get_settings
from core.database import get_db_session, get_analytics_db
from models.schemas import (
    Activity, SleepSummary, Biomarker, SyncState, DataIngestionJob,
    ActivityType, DataSource
)

logger = logging.getLogger(__name__)
settings = get_settings()

class GarminIngestionService:
    """Service for ingesting Garmin data with incremental sync support"""
    
    def __init__(self):
        self.script_path = Path(settings.garmin_script_path)
        self.data_dir = settings.garmin_data_dir
        self.sync_state_key = "garmin_connect"
    
    async def sync_data(
        self, 
        mode: str = "incremental",
        from_date: Optional[datetime] = None,
        to_date: Optional[datetime] = None,
        force: bool = False
    ) -> DataIngestionJob:
        """
        Trigger Garmin data sync with incremental support
        
        Args:
            mode: 'full' or 'incremental'
            from_date: Start date for sync (optional)
            to_date: End date for sync (optional)
            force: Force resync even if data exists
        """
        
        job = DataIngestionJob(
            id=f"garmin_{mode}_{datetime.now().isoformat()}",
            job_type=f"garmin_{mode}",
            status="pending"
        )
        
        try:
            # Start background sync process
            asyncio.create_task(self._sync_worker(job, mode, from_date, to_date, force))
            return job
            
        except Exception as e:
            job.status = "failed"
            job.error_message = str(e)
            logger.error(f"Failed to start Garmin sync: {e}")
            return job
    
    async def _sync_worker(
        self,
        job: DataIngestionJob,
        mode: str,
        from_date: Optional[datetime],
        to_date: Optional[datetime],
        force: bool
    ):
        """Background worker for Garmin data sync"""
        
        try:
            job.status = "running"
            job.started_at = datetime.utcnow()
            
            # Get sync state for incremental mode
            if mode == "incremental" and not force:
                sync_state = await self._get_sync_state()
                if sync_state and sync_state.last_timestamp:
                    from_date = sync_state.last_timestamp
                    logger.info(f"Incremental sync from: {from_date}")
            
            # Determine date range
            if not from_date:
                from_date = datetime.now() - timedelta(days=365)  # Default: last year
            if not to_date:
                to_date = datetime.now()
            
            # Execute Garmin script
            raw_data = await self._execute_garmin_script(from_date, to_date)
            
            # Process and store data
            result = await self._process_garmin_data(raw_data, force)
            
            # Update sync state
            await self._update_sync_state(to_date, result["total_records"])
            
            # Update job status
            job.status = "completed"
            job.completed_at = datetime.utcnow()
            job.processed_items = result["total_records"]
            job.result_summary = result
            
            logger.info(f"Garmin sync completed: {result['total_records']} records processed")
            
        except Exception as e:
            job.status = "failed"
            job.error_message = str(e)
            job.completed_at = datetime.utcnow()
            logger.error(f"Garmin sync failed: {e}")
    
    async def _execute_garmin_script(
        self, 
        from_date: datetime, 
        to_date: datetime
    ) -> Dict[str, Any]:
        """Execute the existing Garmin script to fetch data"""
        
        if not self.script_path.exists():
            raise FileNotFoundError(f"Garmin script not found: {self.script_path}")
        
        # Prepare command arguments
        cmd = [
            "python", str(self.script_path),
            "--from", from_date.strftime("%Y-%m-%d"),
            "--to", to_date.strftime("%Y-%m-%d"),
            "--output", str(self.data_dir / f"garmin_data_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json")
        ]
        
        logger.info(f"Executing Garmin script: {' '.join(cmd)}")
        
        try:
            # Execute script asynchronously
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            stdout, stderr = await process.communicate()
            
            if process.returncode != 0:
                error_msg = stderr.decode() if stderr else "Unknown error"
                raise RuntimeError(f"Garmin script failed: {error_msg}")
            
            # Load the output JSON file
            output_file = Path(cmd[-1])  # Last argument is output file
            if not output_file.exists():
                raise FileNotFoundError("Garmin script did not create output file")
            
            with open(output_file, 'r') as f:
                raw_data = json.load(f)
            
            logger.info(f"Garmin script completed: {len(raw_data)} records fetched")
            return raw_data
            
        except Exception as e:
            logger.error(f"Failed to execute Garmin script: {e}")
            raise
    
    async def _process_garmin_data(
        self, 
        raw_data: Dict[str, Any], 
        force: bool = False
    ) -> Dict[str, Any]:
        """Process raw Garmin data into structured format"""
        
        result = {
            "total_records": 0,
            "activities": 0,
            "sleep_records": 0,
            "biomarkers": 0,
            "duplicates_skipped": 0
        }
        
        async with get_db_session() as db:
            
            # Process activities
            if "activities" in raw_data:
                for activity_data in raw_data["activities"]:
                    try:
                        activity = self._parse_activity(activity_data)
                        
                        # Check for duplicates unless force=True
                        if not force and await self._activity_exists(db, activity.id):
                            result["duplicates_skipped"] += 1
                            continue
                        
                        # Store activity
                        db.add(activity)
                        result["activities"] += 1
                        
                    except Exception as e:
                        logger.warning(f"Failed to process activity: {e}")
            
            # Process sleep data
            if "sleep" in raw_data:
                for sleep_data in raw_data["sleep"]:
                    try:
                        sleep_summary = self._parse_sleep(sleep_data)
                        
                        if not force and await self._sleep_exists(db, sleep_summary.id):
                            result["duplicates_skipped"] += 1
                            continue
                        
                        db.add(sleep_summary)
                        result["sleep_records"] += 1
                        
                    except Exception as e:
                        logger.warning(f"Failed to process sleep data: {e}")
            
            # Process health metrics/biomarkers
            if "health_metrics" in raw_data:
                for metric_data in raw_data["health_metrics"]:
                    try:
                        biomarker = self._parse_health_metric(metric_data)
                        
                        if not force and await self._biomarker_exists(db, biomarker.id):
                            result["duplicates_skipped"] += 1
                            continue
                        
                        db.add(biomarker)
                        result["biomarkers"] += 1
                        
                    except Exception as e:
                        logger.warning(f"Failed to process health metric: {e}")
            
            await db.commit()
        
        result["total_records"] = result["activities"] + result["sleep_records"] + result["biomarkers"]
        
        # Update analytics database
        await self._update_analytics_tables()
        
        return result
    
    def _parse_activity(self, activity_data: Dict[str, Any]) -> Activity:
        """Parse Garmin activity data into Activity model"""
        
        # Map Garmin activity types to our enum
        activity_type_map = {
            "running": ActivityType.RUNNING,
            "cycling": ActivityType.CYCLING, 
            "walking": ActivityType.WALKING,
            "swimming": ActivityType.SWIMMING,
            "strength_training": ActivityType.STRENGTH,
            "yoga": ActivityType.YOGA
        }
        
        activity_type = activity_type_map.get(
            activity_data.get("activityType", "").lower(),
            ActivityType.OTHER
        )
        
        # Parse heart rate zones
        hr_zones = None
        if "heartRateZones" in activity_data:
            hr_zones = {}
            for i, zone in enumerate(activity_data["heartRateZones"]):
                hr_zones[f"zone{i+1}"] = zone.get("timeInZone", 0)
        
        return Activity(
            id=str(activity_data["activityId"]),
            source=DataSource.GARMIN,
            start_time_utc=datetime.fromisoformat(activity_data["startTimeGMT"]),
            duration_s=activity_data.get("duration", 0),
            type=activity_type,
            steps=activity_data.get("steps"),
            distance_m=activity_data.get("distance"),
            calories_kcal=activity_data.get("calories"),
            avg_hr_bpm=activity_data.get("averageHR"),
            max_hr_bpm=activity_data.get("maxHR"),
            hr_zones=hr_zones,
            elevation_gain_m=activity_data.get("elevationGain"),
            avg_pace_s_per_km=activity_data.get("avgPace"),
            route_geojson=activity_data.get("geoPolyline"),
            raw_payload_ref=self._store_raw_payload(activity_data)
        )
    
    def _parse_sleep(self, sleep_data: Dict[str, Any]) -> SleepSummary:
        """Parse Garmin sleep data into SleepSummary model"""
        
        # Parse sleep stages
        stages = {
            "awake_s": sleep_data.get("awakeTimeSeconds", 0),
            "light_s": sleep_data.get("lightSleepSeconds", 0),
            "deep_s": sleep_data.get("deepSleepSeconds", 0),
            "rem_s": sleep_data.get("remSleepSeconds", 0)
        }
        
        return SleepSummary(
            id=f"sleep_{sleep_data['sleepDate']}",
            date=datetime.fromisoformat(sleep_data["sleepDate"]),
            duration_s=sleep_data.get("sleepTimeSeconds", 0),
            bedtime_utc=datetime.fromisoformat(sleep_data["sleepStartGMT"]),
            wake_time_utc=datetime.fromisoformat(sleep_data["sleepEndGMT"]),
            stages=stages,
            hr_avg=sleep_data.get("averageHR"),
            hr_var=sleep_data.get("hrv"),
            resp_rate=sleep_data.get("averageRespiration"),
            sleep_score=sleep_data.get("sleepScore"),
            source=DataSource.GARMIN,
            raw_payload_ref=self._store_raw_payload(sleep_data)
        )
    
    def _parse_health_metric(self, metric_data: Dict[str, Any]) -> Biomarker:
        """Parse Garmin health metric into Biomarker model"""
        
        return Biomarker(
            id=f"garmin_{metric_data['metricType']}_{metric_data['measurementDate']}",
            name=metric_data["metricType"],
            value=float(metric_data["value"]),
            unit=metric_data.get("unit", ""),
            normalized_value=float(metric_data["value"]),  # TODO: Add unit conversion
            normalized_unit=metric_data.get("unit", ""),
            collection_time_utc=datetime.fromisoformat(metric_data["measurementDate"]),
            source=DataSource.GARMIN,
            uncertainty=0.9,  # High confidence for device data
            raw_payload_ref=self._store_raw_payload(metric_data)
        )
    
    def _store_raw_payload(self, data: Dict[str, Any]) -> str:
        """Store raw JSON payload and return reference"""
        payload_hash = hashlib.md5(json.dumps(data, sort_keys=True).encode()).hexdigest()
        payload_file = self.data_dir / f"raw_{payload_hash}.json"
        
        if not payload_file.exists():
            with open(payload_file, 'w') as f:
                json.dump(data, f, indent=2)
        
        return str(payload_file)
    
    async def _activity_exists(self, db: Session, activity_id: str) -> bool:
        """Check if activity already exists"""
        # TODO: Implement database query
        return False
    
    async def _sleep_exists(self, db: Session, sleep_id: str) -> bool:
        """Check if sleep record already exists"""
        # TODO: Implement database query
        return False
    
    async def _biomarker_exists(self, db: Session, biomarker_id: str) -> bool:
        """Check if biomarker already exists"""
        # TODO: Implement database query
        return False
    
    async def _get_sync_state(self) -> Optional[SyncState]:
        """Get current sync state for Garmin"""
        # TODO: Implement database query
        return None
    
    async def _update_sync_state(self, last_timestamp: datetime, record_count: int):
        """Update sync state after successful sync"""
        async with get_db_session() as db:
            sync_state = SyncState(
                id=self.sync_state_key,
                source=DataSource.GARMIN,
                last_timestamp=last_timestamp,
                total_records=record_count,
                last_sync_at=datetime.utcnow(),
                status="completed"
            )
            # TODO: Implement upsert logic
            db.add(sync_state)
            await db.commit()
    
    async def _update_analytics_tables(self):
        """Update DuckDB analytics tables with new data"""
        # TODO: Implement analytics aggregation
        analytics_db = get_analytics_db()
        
        # Example: Update daily activity metrics
        query = """
        INSERT INTO activity_metrics_daily 
        SELECT 
            DATE_TRUNC('day', start_time_utc) as date,
            'default_user' as user_id,
            SUM(steps) as total_steps,
            SUM(distance_m) as total_distance_m,
            SUM(calories_kcal) as total_calories,
            SUM(CASE WHEN type IN ('running', 'cycling') THEN duration_s/60 ELSE 0 END) as active_minutes,
            AVG(avg_hr_bpm) as avg_hr,
            COUNT(*) as workout_count
        FROM activities 
        WHERE start_time_utc >= CURRENT_DATE - INTERVAL 30 DAYS
        GROUP BY DATE_TRUNC('day', start_time_utc)
        ON CONFLICT (date, user_id) DO UPDATE SET
            total_steps = excluded.total_steps,
            total_distance_m = excluded.total_distance_m,
            total_calories = excluded.total_calories,
            active_minutes = excluded.active_minutes,
            avg_hr = excluded.avg_hr,
            workout_count = excluded.workout_count
        """
        
        try:
            analytics_db.execute(query)
            analytics_db.commit()
            logger.info("Analytics tables updated successfully")
        except Exception as e:
            logger.error(f"Failed to update analytics tables: {e}")

# Service instance
garmin_service = GarminIngestionService()

async def check_incremental_sync():
    """Check if incremental sync is needed (called by background scheduler)"""
    try:
        sync_state = await garmin_service._get_sync_state()
        
        # Skip if synced recently (within last 4 hours)
        if (sync_state and sync_state.last_sync_at and 
            datetime.utcnow() - sync_state.last_sync_at < timedelta(hours=4)):
            logger.debug("Skipping incremental sync - synced recently")
            return
        
        # Trigger incremental sync
        job = await garmin_service.sync_data(mode="incremental")
        logger.info(f"Triggered incremental sync: {job.id}")
        
    except Exception as e:
        logger.error(f"Failed to check incremental sync: {e}")