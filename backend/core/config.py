"""
Configuration management for Local Health Advisor
"""

from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings
from typing import List

class Settings(BaseSettings):
    """Application settings"""
    
    # App configuration
    app_name: str = "Local Health Advisor"
    app_version: str = "1.0.0"
    debug: bool = False
    
    # Database settings
    database_url: str = "sqlite:///./data/health_advisor.db"
    analytics_db_url: str = "duckdb:///./data/analytics.db"
    
    # File storage
    data_dir: Path = Path("./data")
    upload_dir: Path = Path("./data/uploads")
    cache_dir: Path = Path("./data/cache")
    embeddings_dir: Path = Path("./data/embeddings")
    
    # LLM settings
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.2:3b-instruct-q4_K_M"
    ollama_embedding_model: str = "nomic-embed-text:latest"
    llm_timeout: int = 60
    llm_max_tokens: int = 2048
    llm_temperature: float = 0.3
    
    # Garmin integration
    garmin_script_path: str = "./garmin_dump_all_n1.py"
    garmin_data_dir: Path = Path("./data/garmin")
    
    # PDF processing
    tesseract_path: str = "/opt/homebrew/bin/tesseract"  # macOS default
    max_pdf_size_mb: int = 50
    
    # Security
    secret_key: str = "local-health-advisor-secret-key-change-in-production"
    session_expire_minutes: int = 1440  # 24 hours
    
    # Performance
    max_workers: int = 4
    cache_ttl_seconds: int = 3600
    background_job_interval_minutes: int = 60
    
    # Privacy settings
    telemetry_enabled: bool = False
    external_apis_enabled: bool = False
    data_retention_days: int = 1095  # 3 years
    
    class Config:
        env_file = ".env"
        case_sensitive = False

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        # Ensure data directories exist
        self.data_dir.mkdir(exist_ok=True)
        self.upload_dir.mkdir(exist_ok=True)
        self.cache_dir.mkdir(exist_ok=True)
        self.embeddings_dir.mkdir(exist_ok=True)
        self.garmin_data_dir.mkdir(exist_ok=True)

@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance"""
    return Settings()