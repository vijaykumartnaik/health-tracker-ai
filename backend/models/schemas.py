from datetime import datetime
from typing import Optional, Dict, List, Any
from pydantic import BaseModel, Field
from enum import Enum


class DataSource(str, Enum):
    GARMIN = "garmin"
    MANUAL = "manual"
    PDF_UPLOAD = "pdf_upload"
    LAB_IMPORT = "lab_import"


class ActivityType(str, Enum):
    RUNNING = "running"
    CYCLING = "cycling"
    WALKING = "walking"
    SWIMMING = "swimming"
    STRENGTH = "strength_training"
    YOGA = "yoga"
    OTHER = "other"


class SeverityLevel(str, Enum):
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


class GoalStatus(str, Enum):
    ACTIVE = "active"
    COMPLETED = "completed"
    PAUSED = "paused"
    ABANDONED = "abandoned"


# Core Health Data Models
class Activity(BaseModel):
    id: str
    source: DataSource
    start_time_utc: datetime
    duration_s: int
    type: ActivityType
    steps: Optional[int] = None
    distance_m: Optional[float] = None
    calories_kcal: Optional[int] = None
    avg_hr_bpm: Optional[int] = None
    max_hr_bpm: Optional[int] = None
    hr_zones: Optional[Dict[str, int]] = None  # zone1: minutes, zone2: minutes, etc.
    route_geojson: Optional[Dict[str, Any]] = None
    elevation_gain_m: Optional[float] = None
    avg_pace_s_per_km: Optional[float] = None
    raw_payload_ref: Optional[str] = None  # Reference to raw JSON storage
    created_at: datetime = Field(default_factory=datetime.utcnow)


class Biomarker(BaseModel):
    id: str
    name: str
    value: float
    unit: str
    normalized_value: float
    normalized_unit: str
    ref_low: Optional[float] = None
    ref_high: Optional[float] = None
    collection_time_utc: datetime
    source: DataSource
    uncertainty: Optional[float] = None  # 0-1 confidence score
    notes: Optional[str] = None
    lab_name: Optional[str] = None
    raw_payload_ref: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)


class SleepSummary(BaseModel):
    id: str
    date: datetime  # Sleep date (not start time)
    duration_s: int
    bedtime_utc: datetime
    wake_time_utc: datetime
    stages: Dict[str, int]  # awake_s, light_s, deep_s, rem_s
    hr_avg: Optional[int] = None
    hr_var: Optional[float] = None  # HRV
    resp_rate: Optional[float] = None
    sleep_score: Optional[int] = None  # 0-100
    source: DataSource
    raw_payload_ref: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)


class Goal(BaseModel):
    id: str
    user_id: str
    metric: str  # "steps_daily", "weight_loss", "cholesterol_ldl"
    target_value: float
    current_value: Optional[float] = None
    unit: str
    period: str  # "daily", "weekly", "monthly", "yearly"
    status: GoalStatus
    progress_pct: Optional[float] = None  # 0-100
    start_date: datetime
    target_date: Optional[datetime] = None
    notes: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class Insight(BaseModel):
    id: str
    title: str
    body_md: str  # Markdown formatted content
    tags: List[str] = Field(default_factory=list)
    severity: SeverityLevel
    confidence: float = Field(ge=0.0, le=1.0)  # 0-1 confidence score
    data_sources: List[DataSource] = Field(default_factory=list)
    related_metrics: List[str] = Field(default_factory=list)
    actionable: bool = True
    dismissed: bool = False
    created_at: datetime = Field(default_factory=datetime.utcnow)


class UserProfile(BaseModel):
    id: str
    name: str
    email: Optional[str] = None
    birth_date: Optional[datetime] = None
    height_cm: Optional[float] = None
    weight_kg: Optional[float] = None
    gender: Optional[str] = None
    activity_level: Optional[str] = None  # sedentary, lightly_active, moderately_active, very_active
    medical_conditions: List[str] = Field(default_factory=list)
    medications: List[str] = Field(default_factory=list)
    goals_summary: Optional[str] = None
    preferences: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


# LLM Context and Response Models
class LLMContext(BaseModel):
    recent_metrics: List[Dict[str, Any]] = Field(default_factory=list)
    trends: List[Dict[str, Any]] = Field(default_factory=list)
    labs_recent: List[Biomarker] = Field(default_factory=list)
    goals: List[Goal] = Field(default_factory=list)
    user_profile: Optional[UserProfile] = None
    question: Optional[str] = None
    scope: Optional[str] = None  # "fitness", "nutrition", "sleep", "general"
    time_range: Optional[str] = None  # "7d", "30d", "90d", "1y"


class LLMResponse(BaseModel):
    text: str  # Natural language response
    confidence: float = Field(ge=0.0, le=1.0)
    ui_cards: List[Dict[str, Any]] = Field(default_factory=list)  # Structured data for UI
    recommendations: List[str] = Field(default_factory=list)
    data_sources_used: List[str] = Field(default_factory=list)
    uncertainty_notes: Optional[str] = None
    medical_disclaimer: bool = True


# Sync and Data Management Models
class SyncState(BaseModel):
    id: str
    source: DataSource
    last_timestamp: Optional[datetime] = None
    last_id: Optional[str] = None
    checksum: Optional[str] = None
    total_records: int = 0
    last_sync_at: Optional[datetime] = None
    status: str = "never_synced"  # never_synced, syncing, completed, error
    error_message: Optional[str] = None
    notes: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class DataIngestionJob(BaseModel):
    id: str
    job_type: str  # "garmin_full", "garmin_incremental", "pdf_upload"
    status: str  # "pending", "running", "completed", "failed"
    progress_pct: float = 0.0
    total_items: Optional[int] = None
    processed_items: int = 0
    error_message: Optional[str] = None
    result_summary: Optional[Dict[str, Any]] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)


# API Request/Response Models
class SyncRequest(BaseModel):
    mode: str = Field(regex="^(full|incremental)$")
    from_date: Optional[datetime] = None
    to_date: Optional[datetime] = None
    force: bool = False


class DashboardSummary(BaseModel):
    health_score: Optional[int] = None  # 0-100 composite score
    daily_goals: Dict[str, Dict[str, Any]] = Field(default_factory=dict)  # steps, calories, etc.
    focus_metrics: List[Dict[str, Any]] = Field(default_factory=list)  # Top 3-4 metrics
    at_glance_grid: List[Dict[str, Any]] = Field(default_factory=list)  # 6-8 secondary metrics
    recent_activities: List[Activity] = Field(default_factory=list)
    alerts: List[Insight] = Field(default_factory=list)
    last_updated: datetime = Field(default_factory=datetime.utcnow)


class ChatRequest(BaseModel):
    question: str
    scope: Optional[str] = None
    include_context: bool = True
    max_history: int = 5


class ChatResponse(BaseModel):
    response: LLMResponse
    conversation_id: str
    context_used: Optional[LLMContext] = None


class PDFUploadResponse(BaseModel):
    job_id: str
    filename: str
    pages_processed: int
    biomarkers_extracted: List[Biomarker]
    text_content: Optional[str] = None
    processing_errors: List[str] = Field(default_factory=list)


# Analytical Models
class CorrelationResult(BaseModel):
    metric1: str
    metric2: str
    correlation_coefficient: float = Field(ge=-1.0, le=1.0)
    p_value: Optional[float] = None
    sample_size: int
    time_range: str
    confidence_interval: Optional[List[float]] = None  # [lower, upper]
    interpretation: Optional[str] = None


class TrendAnalysis(BaseModel):
    metric: str
    trend_direction: str  # "increasing", "decreasing", "stable", "volatile"
    slope: Optional[float] = None
    r_squared: Optional[float] = None
    forecast_7d: Optional[float] = None
    forecast_30d: Optional[float] = None
    confidence_bands: Optional[Dict[str, List[float]]] = None
    significant: bool = False
    interpretation: Optional[str] = None