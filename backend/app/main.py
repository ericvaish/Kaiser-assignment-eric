"""
Healthcare Scheduler - Main FastAPI Application

A solution for optimizing post-surgery home care provider scheduling and routing.
Uses OR-Tools for VRPTW optimization with ML-enhanced predictions.
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.database import init_db, engine, Base
from app.api.routes import router


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler."""
    # Startup
    print(f"Starting {settings.APP_NAME}...")
    
    # Initialize database
    init_db()
    print("Database initialized")
    
    # Seed initial encounter types if needed
    from sqlalchemy.orm import Session
    from app.models import EncounterType
    
    with Session(engine) as db:
        if db.query(EncounterType).count() == 0:
            initial_types = [
                EncounterType(
                    name="Physical Therapy Session",
                    required_skill="PT",
                    base_duration_mins=45,
                    description="Standard physical therapy home visit"
                ),
                EncounterType(
                    name="Nursing Assessment",
                    required_skill="RN",
                    base_duration_mins=30,
                    description="General nursing assessment and vital signs"
                ),
                EncounterType(
                    name="Speech Therapy",
                    required_skill="ST",
                    base_duration_mins=60,
                    description="Speech and language therapy session"
                ),
                EncounterType(
                    name="Wound Care",
                    required_skill="RN",
                    base_duration_mins=30,
                    description="Post-surgical wound care and dressing"
                ),
                EncounterType(
                    name="Occupational Therapy",
                    required_skill="OT",
                    base_duration_mins=45,
                    description="Occupational therapy for daily activities"
                ),
            ]
            db.add_all(initial_types)
            db.commit()
            print("Seeded initial encounter types")
    
    yield
    
    # Shutdown
    print("Shutting down...")


# Create FastAPI app
app = FastAPI(
    title=settings.APP_NAME,
    description="""
## Post-Surgery Home Care Scheduling API

Optimizes provider scheduling and routing for home healthcare visits using:

- **OR-Tools VRPTW Solver**: Minimizes travel time while respecting constraints
- **ML Predictions**: Cancellation probability and duration estimation
- **Real-time Events**: Handles cancellations, new requests, and provider changes

### Key Constraints
- Max 5 encounters per provider per day
- Skill matching (PT, RN, ST, OT)
- Variable encounter durations
- Patient time window preferences

### Architecture
- FastAPI + PostgreSQL + Redis + Celery
- OSRM for self-hosted routing (no paid APIs)
- MLflow for model tracking
""",
    version="1.0.0",
    lifespan=lifespan
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API router
app.include_router(router, prefix="/api/v1")


@app.get("/", tags=["Health"])
def root():
    """API root - health check."""
    return {
        "service": settings.APP_NAME,
        "status": "healthy",
        "version": "1.0.0"
    }


@app.get("/health", tags=["Health"])
def health_check():
    """Detailed health check."""
    from app.core.database import engine
    
    # Check database connection
    db_healthy = True
    try:
        from sqlalchemy import text
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception:
        db_healthy = False
    
    # Check Redis connection
    redis_healthy = True
    try:
        import redis
        r = redis.from_url(settings.REDIS_URL)
        r.ping()
    except Exception:
        redis_healthy = False
    
    return {
        "status": "healthy" if (db_healthy and redis_healthy) else "degraded",
        "checks": {
            "database": "up" if db_healthy else "down",
            "redis": "up" if redis_healthy else "down"
        }
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)

