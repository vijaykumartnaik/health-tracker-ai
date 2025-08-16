"""
REST API Specification for Local Health Advisor
FastAPI route definitions with request/response models
"""

from datetime import datetime
from typing import List, Optional, Dict, Any
from fastapi import APIRouter, UploadFile, File, Query, HTTPException, BackgroundTasks
from models.schemas import (
    SyncRequest, DashboardSummary, ChatRequest, ChatResponse,
    PDFUploadResponse, Activity, Biomarker, Goal, Insight,
    UserProfile, DataIngestionJob, CorrelationResult, TrendAnalysis
)

# API Route Specifications

# ==============================================================================
# SYNC & DATA INGESTION ENDPOINTS
# ==============================================================================

sync_router = APIRouter(prefix="/sync", tags=["sync"])

@sync_router.post("/garmin")
async def sync_garmin_data(
    sync_request: SyncRequest,
    background_tasks: BackgroundTasks
) -> DataIngestionJob:
    """
    Trigger Garmin data sync (full or incremental)
    
    Request Body:
    {
        "mode": "full" | "incremental",
        "from_date": "2024-01-01T00:00:00Z" (optional),
        "to_date": "2024-12-31T23:59:59Z" (optional),
        "force": false
    }
    
    Response: DataIngestionJob with job_id for tracking progress
    """
    pass

@sync_router.get("/garmin/status")
async def get_garmin_sync_status() -> Dict[str, Any]:
    """
    Get current sync status and last sync information
    
    Response:
    {
        "last_sync": "2024-01-15T10:30:00Z",
        "status": "completed" | "syncing" | "error",
        "total_activities": 150,
        "total_biomarkers": 45,
        "next_incremental": "2024-01-16T00:00:00Z"
    }
    """
    pass

@sync_router.post("/upload/pdf")
async def upload_pdf(
    file: UploadFile = File(...),
    background_tasks: BackgroundTasks = None
) -> PDFUploadResponse:
    """
    Upload and process PDF health report
    
    Form Data:
    - file: PDF file (multipart/form-data)
    
    Response: PDFUploadResponse with extracted biomarkers
    """
    pass

@sync_router.get("/jobs/{job_id}")
async def get_job_status(job_id: str) -> DataIngestionJob:
    """Get status of background ingestion job"""
    pass

# ==============================================================================
# DASHBOARD & SUMMARY ENDPOINTS
# ==============================================================================

dashboard_router = APIRouter(prefix="/dashboard", tags=["dashboard"])

@dashboard_router.get("/summary")
async def get_dashboard_summary(
    period: str = Query("7d", regex="^(1d|7d|30d|90d)$")
) -> DashboardSummary:
    """
    Get aggregated data for main dashboard
    
    Query Parameters:
    - period: "1d", "7d", "30d", "90d"
    
    Response: DashboardSummary with health score, goals, metrics, activities
    """
    pass

@dashboard_router.get("/health-score")
async def get_health_score(
    period: str = Query("30d", regex="^(7d|30d|90d|1y)$")
) -> Dict[str, Any]:
    """
    Get detailed health score breakdown
    
    Response:
    {
        "overall_score": 78,
        "components": {
            "fitness": {"score": 85, "weight": 0.3},
            "sleep": {"score": 72, "weight": 0.25},
            "nutrition": {"score": 68, "weight": 0.2},
            "biomarkers": {"score": 80, "weight": 0.25}
        },
        "trend_7d": 2.3,
        "interpretation": "Good overall health with room for nutrition improvement"
    }
    """
    pass

# ==============================================================================
# AI INSIGHTS & CHAT ENDPOINTS
# ==============================================================================

insights_router = APIRouter(prefix="/insights", tags=["insights"])

@insights_router.get("/")
async def get_insights(
    period: str = Query("30d", regex="^(7d|30d|90d|1y)$"),
    severity: Optional[str] = Query(None, regex="^(info|warning|critical)$"),
    topics: Optional[List[str]] = Query(None),
    limit: int = Query(10, ge=1, le=50)
) -> List[Insight]:
    """
    Get AI-generated health insights
    
    Query Parameters:
    - period: Time range for analysis
    - severity: Filter by severity level
    - topics: Filter by topics (fitness, sleep, nutrition, biomarkers)
    - limit: Maximum number of insights
    """
    pass

@insights_router.post("/chat")
async def chat_with_health_advisor(
    chat_request: ChatRequest
) -> ChatResponse:
    """
    Chat with AI health advisor
    
    Request Body:
    {
        "question": "How has my sleep affected my blood pressure?",
        "scope": "correlation" | "fitness" | "nutrition" | "general",
        "include_context": true,
        "max_history": 5
    }
    
    Response: ChatResponse with LLM response and UI-ready data
    """
    pass

@insights_router.get("/correlations")
async def get_correlations(
    metric1: str = Query(..., description="Primary metric name"),
    metric2: Optional[str] = Query(None, description="Secondary metric (auto-discover if null)"),
    period: str = Query("90d", regex="^(30d|90d|180d|1y)$"),
    min_correlation: float = Query(0.3, ge=0.0, le=1.0)
) -> List[CorrelationResult]:
    """
    Find correlations between health metrics
    """
    pass

# ==============================================================================
# ACTIVITY & FITNESS ENDPOINTS
# ==============================================================================

activity_router = APIRouter(prefix="/activity", tags=["activity"])

@activity_router.get("/summary")
async def get_activity_summary(
    period: str = Query("7d", regex="^(7d|30d|90d|1y)$"),
    activity_type: Optional[str] = Query(None)
) -> Dict[str, Any]:
    """
    Get activity summary and statistics
    
    Response:
    {
        "total_activities": 25,
        "total_duration_hours": 18.5,
        "avg_hr": 145,
        "calories_burned": 3420,
        "distance_km": 85.2,
        "trends": {...},
        "weekly_pattern": {...}
    }
    """
    pass

@activity_router.get("/")
async def get_activities(
    from_date: Optional[datetime] = Query(None),
    to_date: Optional[datetime] = Query(None),
    activity_type: Optional[str] = Query(None),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0)
) -> List[Activity]:
    """Get paginated list of activities with optional filtering"""
    pass

@activity_router.get("/{activity_id}")
async def get_activity_detail(activity_id: str) -> Activity:
    """Get detailed activity data including route and HR zones"""
    pass

@activity_router.get("/trends")
async def get_activity_trends(
    metric: str = Query("duration", regex="^(duration|distance|calories|avg_hr)$"),
    period: str = Query("30d", regex="^(30d|90d|180d|1y)$")
) -> TrendAnalysis:
    """Get trend analysis for activity metrics"""
    pass

# ==============================================================================
# HEALTH RECORDS & LAB RESULTS ENDPOINTS
# ==============================================================================

labs_router = APIRouter(prefix="/labs", tags=["labs"])

@labs_router.get("/biomarkers")
async def get_biomarkers(
    marker_name: Optional[str] = Query(None),
    from_date: Optional[datetime] = Query(None),
    to_date: Optional[datetime] = Query(None),
    limit: int = Query(50, ge=1, le=200)
) -> List[Biomarker]:
    """Get biomarker data with optional filtering"""
    pass

@labs_router.get("/timeline")
async def get_biomarker_timeline(
    marker: str = Query(..., description="Biomarker name (e.g., 'LDL', 'glucose')"),
    from_date: Optional[datetime] = Query(None),
    to_date: Optional[datetime] = Query(None)
) -> Dict[str, Any]:
    """
    Get timeline data for specific biomarker
    
    Response:
    {
        "marker_name": "LDL Cholesterol",
        "unit": "mg/dL",
        "reference_range": {"low": 0, "high": 100},
        "data_points": [
            {"date": "2024-01-15", "value": 95, "source": "lab_import"},
            {"date": "2024-03-20", "value": 88, "source": "pdf_upload"}
        ],
        "trend": {...},
        "interpretation": "Trending downward, within healthy range"
    }
    """
    pass

@labs_router.post("/biomarkers")
async def add_biomarker(biomarker: Biomarker) -> Biomarker:
    """Manually add biomarker data"""
    pass

@labs_router.get("/markers/available")
async def get_available_markers() -> List[Dict[str, Any]]:
    """
    Get list of available biomarkers with reference ranges
    
    Response: List of markers with names, units, and reference ranges
    """
    pass

# ==============================================================================
# GOALS & PROFILE ENDPOINTS
# ==============================================================================

goals_router = APIRouter(prefix="/goals", tags=["goals"])

@goals_router.get("/")
async def get_goals(
    status: Optional[str] = Query(None, regex="^(active|completed|paused)$"),
    user_id: Optional[str] = Query(None)
) -> List[Goal]:
    """Get user goals with optional status filtering"""
    pass

@goals_router.post("/")
async def create_goal(goal: Goal) -> Goal:
    """Create new health goal"""
    pass

@goals_router.patch("/{goal_id}")
async def update_goal(goal_id: str, goal_update: Dict[str, Any]) -> Goal:
    """Update existing goal"""
    pass

@goals_router.delete("/{goal_id}")
async def delete_goal(goal_id: str) -> Dict[str, str]:
    """Delete goal"""
    pass

@goals_router.get("/{goal_id}/progress")
async def get_goal_progress(
    goal_id: str,
    period: str = Query("30d", regex="^(7d|30d|90d|1y)$")
) -> Dict[str, Any]:
    """
    Get detailed goal progress analysis
    
    Response:
    {
        "goal": {...},
        "current_progress": 75.2,
        "projected_completion": "2024-06-15",
        "daily_progress": [...],
        "recommendations": [...]
    }
    """
    pass

# ==============================================================================
# PROFILE & SETTINGS ENDPOINTS
# ==============================================================================

profile_router = APIRouter(prefix="/profile", tags=["profile"])

@profile_router.get("/")
async def get_profile(user_id: Optional[str] = Query(None)) -> UserProfile:
    """Get user profile"""
    pass

@profile_router.patch("/")
async def update_profile(profile_update: Dict[str, Any]) -> UserProfile:
    """Update user profile"""
    pass

@profile_router.get("/settings")
async def get_settings() -> Dict[str, Any]:
    """
    Get application settings
    
    Response:
    {
        "privacy": {"external_sync": false, "data_sharing": false},
        "notifications": {"insights": true, "goals": true},
        "display": {"theme": "dark", "units": "metric"},
        "llm": {"model": "llama3.2:3b", "confidence_threshold": 0.7}
    }
    """
    pass

@profile_router.patch("/settings")
async def update_settings(settings_update: Dict[str, Any]) -> Dict[str, Any]:
    """Update application settings"""
    pass

# ==============================================================================
# ANALYTICS & EXPORT ENDPOINTS
# ==============================================================================

analytics_router = APIRouter(prefix="/analytics", tags=["analytics"])

@analytics_router.get("/trends")
async def get_trends_analysis(
    metrics: List[str] = Query(..., description="List of metrics to analyze"),
    period: str = Query("90d", regex="^(30d|90d|180d|1y)$")
) -> List[TrendAnalysis]:
    """Get trend analysis for multiple metrics"""
    pass

@analytics_router.get("/export")
async def export_data(
    format: str = Query("json", regex="^(json|csv|pdf)$"),
    from_date: Optional[datetime] = Query(None),
    to_date: Optional[datetime] = Query(None),
    include_raw: bool = Query(False)
) -> Dict[str, Any]:
    """
    Export health data in various formats
    
    Response: Download URL or direct data based on format
    """
    pass

# Combined router for main application
api_router = APIRouter()
api_router.include_router(sync_router)
api_router.include_router(dashboard_router)
api_router.include_router(insights_router)
api_router.include_router(activity_router)
api_router.include_router(labs_router)
api_router.include_router(goals_router)
api_router.include_router(profile_router)
api_router.include_router(analytics_router)