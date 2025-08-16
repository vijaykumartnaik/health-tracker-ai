"""
Background task management and scheduling
"""

import asyncio
from datetime import datetime, timedelta
import logging
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from core.config import get_settings
from services.analytics import update_daily_aggregations
from services.garmin_service import check_incremental_sync

logger = logging.getLogger(__name__)
settings = get_settings()

scheduler = AsyncIOScheduler()

async def daily_analytics_job():
    """Run daily analytics aggregation"""
    try:
        logger.info("Starting daily analytics aggregation...")
        await update_daily_aggregations()
        logger.info("Daily analytics aggregation completed")
    except Exception as e:
        logger.error(f"Daily analytics job failed: {e}")

async def incremental_sync_job():
    """Check for incremental Garmin sync"""
    try:
        if settings.external_apis_enabled:
            logger.info("Checking for incremental sync...")
            await check_incremental_sync()
            logger.info("Incremental sync check completed")
    except Exception as e:
        logger.error(f"Incremental sync job failed: {e}")

async def cleanup_job():
    """Clean up old cache files and temporary data"""
    try:
        logger.info("Starting cleanup job...")
        
        # Clean old cache files
        cutoff_date = datetime.now() - timedelta(days=7)
        cache_dir = settings.cache_dir
        
        for cache_file in cache_dir.glob("*.cache"):
            if cache_file.stat().st_mtime < cutoff_date.timestamp():
                cache_file.unlink()
                logger.debug(f"Deleted old cache file: {cache_file}")
        
        # Clean old upload files
        upload_dir = settings.upload_dir
        for upload_file in upload_dir.glob("*"):
            if upload_file.stat().st_mtime < cutoff_date.timestamp():
                upload_file.unlink()
                logger.debug(f"Deleted old upload: {upload_file}")
                
        logger.info("Cleanup job completed")
    except Exception as e:
        logger.error(f"Cleanup job failed: {e}")

def start_background_scheduler():
    """Start the background job scheduler"""
    logger.info("Starting background scheduler...")
    
    # Daily analytics at 2 AM
    scheduler.add_job(
        daily_analytics_job,
        CronTrigger(hour=2, minute=0),
        id="daily_analytics",
        name="Daily Analytics Aggregation"
    )
    
    # Incremental sync every 4 hours during day
    scheduler.add_job(
        incremental_sync_job,
        CronTrigger(hour="8,12,16,20", minute=0),
        id="incremental_sync",
        name="Incremental Garmin Sync"
    )
    
    # Cleanup job daily at 3 AM
    scheduler.add_job(
        cleanup_job,
        CronTrigger(hour=3, minute=0),
        id="cleanup",
        name="Cache and File Cleanup"
    )
    
    scheduler.start()
    logger.info("Background scheduler started with {} jobs".format(
        len(scheduler.get_jobs())
    ))

def stop_background_scheduler():
    """Stop the background scheduler"""
    if scheduler.running:
        scheduler.shutdown()
        logger.info("Background scheduler stopped")