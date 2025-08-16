"""
Database initialization and connection management
"""

import sqlite3
import duckdb
import asyncio
from sqlalchemy import create_engine, MetaData, inspect
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker, declarative_base
from contextlib import asynccontextmanager
import logging

from core.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

# SQLite async engine for app data
engine = create_async_engine(
    settings.database_url.replace("sqlite:", "sqlite+aiosqlite:"),
    echo=settings.debug,
    connect_args={"check_same_thread": False}
)

# Session factory
AsyncSessionLocal = sessionmaker(
    engine, class_=AsyncSession, expire_on_commit=False
)

# Base class for SQLAlchemy models
Base = declarative_base()

# DuckDB connection for analytics (synchronous)
analytics_conn = None

async def init_database():
    """Initialize databases and create tables"""
    logger.info("Initializing databases...")
    
    # Create SQLite tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    
    # Initialize DuckDB for analytics
    global analytics_conn
    analytics_conn = duckdb.connect(str(settings.data_dir / "analytics.db"))
    
    # Create analytics tables
    await create_analytics_tables()
    
    logger.info("Database initialization complete")

async def create_analytics_tables():
    """Create DuckDB analytics tables"""
    analytics_queries = [
        """
        CREATE TABLE IF NOT EXISTS activity_metrics_daily (
            date DATE,
            user_id VARCHAR,
            total_steps INTEGER,
            total_distance_m FLOAT,
            total_calories INTEGER,
            active_minutes INTEGER,
            avg_hr INTEGER,
            workout_count INTEGER,
            PRIMARY KEY (date, user_id)
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS biomarker_trends (
            date DATE,
            user_id VARCHAR,
            marker_name VARCHAR,
            value FLOAT,
            normalized_value FLOAT,
            unit VARCHAR,
            z_score FLOAT,
            PRIMARY KEY (date, user_id, marker_name)
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS health_correlations (
            metric1 VARCHAR,
            metric2 VARCHAR, 
            correlation FLOAT,
            p_value FLOAT,
            sample_size INTEGER,
            time_period VARCHAR,
            user_id VARCHAR,
            calculated_at TIMESTAMP,
            PRIMARY KEY (metric1, metric2, user_id, time_period)
        )
        """
    ]
    
    for query in analytics_queries:
        analytics_conn.execute(query)
    
    analytics_conn.commit()

@asynccontextmanager
async def get_db_session():
    """Get database session with proper cleanup"""
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()

def get_analytics_db():
    """Get DuckDB connection for analytics queries"""
    return analytics_conn

async def close_database():
    """Close database connections"""
    logger.info("Closing database connections...")
    await engine.dispose()
    if analytics_conn:
        analytics_conn.close()

# Database dependency for FastAPI
async def get_db():
    """FastAPI dependency to get database session"""
    async with get_db_session() as session:
        yield session