"""Application configuration settings."""
from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    # Application
    APP_NAME: str = "Healthcare Scheduler"
    DEBUG: bool = True
    
    # Database
    DATABASE_URL: str = "postgresql://admin:localdev@localhost:5432/scheduler"
    
    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"
    
    # OSRM (Self-hosted routing)
    OSRM_URL: str = "http://localhost:5000"
    
    # MLflow
    MLFLOW_TRACKING_URI: str = "http://localhost:5001"
    
    # Optimization settings
    OPTIMIZATION_TIME_LIMIT_SECONDS: int = 30
    MAX_ENCOUNTERS_PER_PROVIDER: int = 5
    DEFAULT_SHIFT_START_HOUR: int = 8
    DEFAULT_SHIFT_END_HOUR: int = 18
    
    class Config:
        env_file = ".env"
        case_sensitive = True


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()


settings = get_settings()


