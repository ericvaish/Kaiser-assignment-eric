"""
FastAPI routes for Healthcare Scheduling API.

Provides endpoints for:
- Schedule generation and retrieval
- Provider and patient management
- Event handling (cancellations, new requests)
- Analytics and utilization metrics
"""

from datetime import date, datetime
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, BackgroundTasks
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field

from app.core.database import get_db
from app.models import Patient, Provider, ScheduledEncounter, EncounterType
from app.models.encounter import EncounterStatus
from app.tasks.scheduling_tasks import (
    optimize_daily_schedule,
    handle_cancellation,
    handle_new_request,
    handle_provider_unavailable
)
from app.services.ml_predictor import MLPredictor

router = APIRouter()


# ============================================
# SCHEMAS
# ============================================

class PatientCreate(BaseModel):
    name: str
    address: str
    latitude: float
    longitude: float
    preferred_time_start: Optional[str] = "08:00"
    preferred_time_end: Optional[str] = "18:00"
    age: Optional[int] = None
    mobility_score: Optional[int] = 5


class PatientResponse(BaseModel):
    id: int
    name: str
    address: str
    latitude: float
    longitude: float
    is_active: bool
    
    class Config:
        from_attributes = True


class ProviderCreate(BaseModel):
    name: str
    email: Optional[str] = None
    home_latitude: float
    home_longitude: float
    skills: list[str] = Field(default_factory=list)
    max_daily_encounters: int = 5


class ProviderResponse(BaseModel):
    id: int
    name: str
    skills: list[str]
    is_active: bool
    max_daily_encounters: int
    
    class Config:
        from_attributes = True


class EncounterCreate(BaseModel):
    patient_id: int
    encounter_type_id: int
    scheduled_date: str  # YYYY-MM-DD


class EncounterResponse(BaseModel):
    id: int
    patient_id: int
    provider_id: Optional[int]
    encounter_type_id: int
    scheduled_date: date
    scheduled_time: Optional[str]
    route_order: Optional[int]
    estimated_duration_mins: Optional[int]
    status: str
    
    class Config:
        from_attributes = True


class ScheduleRequest(BaseModel):
    date: str  # YYYY-MM-DD
    provider_ids: Optional[list[int]] = None


class RouteStop(BaseModel):
    encounter_id: int
    patient_id: int
    patient_name: str
    patient_address: str
    scheduled_time: Optional[str]
    estimated_duration_mins: int
    encounter_type: str


class ProviderRoute(BaseModel):
    provider_id: int
    provider_name: str
    stops: list[RouteStop]
    total_encounters: int


class DailySchedule(BaseModel):
    date: str
    routes: list[ProviderRoute]
    unassigned_count: int


class CancellationRequest(BaseModel):
    encounter_id: int
    reason: Optional[str] = None


class NewRequestPayload(BaseModel):
    patient_id: int
    encounter_type_id: int
    preferred_date: str


class UtilizationMetrics(BaseModel):
    date: str
    total_providers: int
    active_providers: int
    total_encounters: int
    completed_encounters: int
    cancelled_encounters: int
    average_encounters_per_provider: float
    total_travel_time_mins: int


# ============================================
# PATIENT ENDPOINTS
# ============================================

@router.post("/patients", response_model=PatientResponse, tags=["Patients"])
def create_patient(patient: PatientCreate, db: Session = Depends(get_db)):
    """Create a new patient."""
    db_patient = Patient(
        name=patient.name,
        address=patient.address,
        latitude=patient.latitude,
        longitude=patient.longitude,
        preferred_time_start=datetime.strptime(patient.preferred_time_start, "%H:%M").time(),
        preferred_time_end=datetime.strptime(patient.preferred_time_end, "%H:%M").time(),
        age=patient.age,
        mobility_score=patient.mobility_score
    )
    db.add(db_patient)
    db.commit()
    db.refresh(db_patient)
    return db_patient


@router.get("/patients", response_model=list[PatientResponse], tags=["Patients"])
def list_patients(
    skip: int = 0,
    limit: int = 100,
    active_only: bool = True,
    db: Session = Depends(get_db)
):
    """List all patients."""
    query = db.query(Patient)
    if active_only:
        query = query.filter(Patient.is_active == True)
    return query.offset(skip).limit(limit).all()


@router.get("/patients/{patient_id}", response_model=PatientResponse, tags=["Patients"])
def get_patient(patient_id: int, db: Session = Depends(get_db)):
    """Get a specific patient."""
    patient = db.query(Patient).get(patient_id)
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")
    return patient


# ============================================
# PROVIDER ENDPOINTS
# ============================================

@router.post("/providers", response_model=ProviderResponse, tags=["Providers"])
def create_provider(provider: ProviderCreate, db: Session = Depends(get_db)):
    """Create a new provider."""
    db_provider = Provider(
        name=provider.name,
        email=provider.email,
        home_latitude=provider.home_latitude,
        home_longitude=provider.home_longitude,
        skills=provider.skills,
        max_daily_encounters=provider.max_daily_encounters
    )
    db.add(db_provider)
    db.commit()
    db.refresh(db_provider)
    return db_provider


@router.get("/providers", response_model=list[ProviderResponse], tags=["Providers"])
def list_providers(
    skill: Optional[str] = None,
    active_only: bool = True,
    db: Session = Depends(get_db)
):
    """List all providers, optionally filtered by skill."""
    query = db.query(Provider)
    if active_only:
        query = query.filter(Provider.is_active == True)
    if skill:
        query = query.filter(Provider.skills.contains([skill]))
    return query.all()


@router.get("/providers/{provider_id}", response_model=ProviderResponse, tags=["Providers"])
def get_provider(provider_id: int, db: Session = Depends(get_db)):
    """Get a specific provider."""
    provider = db.query(Provider).get(provider_id)
    if not provider:
        raise HTTPException(status_code=404, detail="Provider not found")
    return provider


@router.get("/providers/{provider_id}/route/{route_date}", tags=["Providers"])
def get_provider_route(
    provider_id: int,
    route_date: str,
    db: Session = Depends(get_db)
):
    """Get a provider's route for a specific date."""
    try:
        target_date = datetime.strptime(route_date, "%Y-%m-%d").date()
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid date format")
    
    provider = db.query(Provider).get(provider_id)
    if not provider:
        raise HTTPException(status_code=404, detail="Provider not found")
    
    encounters = db.query(ScheduledEncounter).filter(
        ScheduledEncounter.provider_id == provider_id,
        ScheduledEncounter.scheduled_date == target_date,
        ScheduledEncounter.status.in_([EncounterStatus.SCHEDULED, EncounterStatus.IN_PROGRESS])
    ).order_by(ScheduledEncounter.route_order).all()
    
    stops = []
    for enc in encounters:
        patient = db.query(Patient).get(enc.patient_id)
        enc_type = db.query(EncounterType).get(enc.encounter_type_id)
        
        stops.append(RouteStop(
            encounter_id=enc.id,
            patient_id=enc.patient_id,
            patient_name=patient.name if patient else "Unknown",
            patient_address=patient.address if patient else "",
            scheduled_time=str(enc.scheduled_time) if enc.scheduled_time else None,
            estimated_duration_mins=enc.estimated_duration_mins or 30,
            encounter_type=enc_type.name if enc_type else "Unknown"
        ))
    
    return ProviderRoute(
        provider_id=provider_id,
        provider_name=provider.name,
        stops=stops,
        total_encounters=len(stops)
    )


# ============================================
# ENCOUNTER ENDPOINTS
# ============================================

@router.post("/encounters", response_model=EncounterResponse, tags=["Encounters"])
def create_encounter(encounter: EncounterCreate, db: Session = Depends(get_db)):
    """Create a new encounter (unassigned)."""
    try:
        scheduled_date = datetime.strptime(encounter.scheduled_date, "%Y-%m-%d").date()
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid date format")
    
    # Validate patient and encounter type exist
    patient = db.query(Patient).get(encounter.patient_id)
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")
    
    enc_type = db.query(EncounterType).get(encounter.encounter_type_id)
    if not enc_type:
        raise HTTPException(status_code=404, detail="Encounter type not found")
    
    # Count previous visits for this patient
    visit_count = db.query(ScheduledEncounter).filter(
        ScheduledEncounter.patient_id == encounter.patient_id
    ).count()
    
    db_encounter = ScheduledEncounter(
        patient_id=encounter.patient_id,
        encounter_type_id=encounter.encounter_type_id,
        scheduled_date=scheduled_date,
        visit_number=visit_count + 1,
        estimated_duration_mins=enc_type.base_duration_mins
    )
    db.add(db_encounter)
    db.commit()
    db.refresh(db_encounter)
    return db_encounter


@router.get("/encounters/{encounter_id}", response_model=EncounterResponse, tags=["Encounters"])
def get_encounter(encounter_id: int, db: Session = Depends(get_db)):
    """Get a specific encounter."""
    encounter = db.query(ScheduledEncounter).get(encounter_id)
    if not encounter:
        raise HTTPException(status_code=404, detail="Encounter not found")
    return encounter


# ============================================
# SCHEDULING ENDPOINTS
# ============================================

@router.post("/schedules/generate", tags=["Scheduling"])
def generate_schedule(
    request: ScheduleRequest,
    background_tasks: BackgroundTasks
):
    """
    Generate optimized schedule for a date.
    
    This triggers an async optimization task.
    """
    # Trigger Celery task
    task = optimize_daily_schedule.delay(
        target_date=request.date,
        provider_ids=request.provider_ids
    )
    
    return {
        "message": "Schedule optimization started",
        "task_id": task.id,
        "date": request.date
    }


@router.get("/schedules/{schedule_date}", response_model=DailySchedule, tags=["Scheduling"])
def get_schedule(schedule_date: str, db: Session = Depends(get_db)):
    """Get the complete schedule for a date."""
    try:
        target_date = datetime.strptime(schedule_date, "%Y-%m-%d").date()
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid date format")
    
    # Get all providers with encounters on this date
    providers = db.query(Provider).filter(Provider.is_active == True).all()
    
    routes = []
    for provider in providers:
        encounters = db.query(ScheduledEncounter).filter(
            ScheduledEncounter.provider_id == provider.id,
            ScheduledEncounter.scheduled_date == target_date,
            ScheduledEncounter.status.in_([EncounterStatus.SCHEDULED, EncounterStatus.IN_PROGRESS])
        ).order_by(ScheduledEncounter.route_order).all()
        
        if encounters:
            stops = []
            for enc in encounters:
                patient = db.query(Patient).get(enc.patient_id)
                enc_type = db.query(EncounterType).get(enc.encounter_type_id)
                
                stops.append(RouteStop(
                    encounter_id=enc.id,
                    patient_id=enc.patient_id,
                    patient_name=patient.name if patient else "Unknown",
                    patient_address=patient.address if patient else "",
                    scheduled_time=str(enc.scheduled_time) if enc.scheduled_time else None,
                    estimated_duration_mins=enc.estimated_duration_mins or 30,
                    encounter_type=enc_type.name if enc_type else "Unknown"
                ))
            
            routes.append(ProviderRoute(
                provider_id=provider.id,
                provider_name=provider.name,
                stops=stops,
                total_encounters=len(stops)
            ))
    
    # Count unassigned encounters
    unassigned = db.query(ScheduledEncounter).filter(
        ScheduledEncounter.scheduled_date == target_date,
        ScheduledEncounter.provider_id == None,
        ScheduledEncounter.status == EncounterStatus.SCHEDULED
    ).count()
    
    return DailySchedule(
        date=schedule_date,
        routes=routes,
        unassigned_count=unassigned
    )


# ============================================
# EVENT ENDPOINTS
# ============================================

@router.post("/events/cancellation", tags=["Events"])
def report_cancellation(request: CancellationRequest, background_tasks: BackgroundTasks):
    """Report a patient cancellation."""
    task = handle_cancellation.delay(request.encounter_id)
    return {
        "message": "Cancellation processing started",
        "task_id": task.id,
        "encounter_id": request.encounter_id
    }


@router.post("/events/new-request", tags=["Events"])
def submit_new_request(request: NewRequestPayload, background_tasks: BackgroundTasks):
    """Submit a new same-day encounter request."""
    task = handle_new_request.delay(
        patient_id=request.patient_id,
        encounter_type_id=request.encounter_type_id,
        preferred_date=request.preferred_date
    )
    return {
        "message": "New request processing started",
        "task_id": task.id
    }


@router.post("/events/provider-unavailable", tags=["Events"])
def report_provider_unavailable(provider_id: int, date: str, background_tasks: BackgroundTasks):
    """Report a provider becoming unavailable."""
    task = handle_provider_unavailable.delay(provider_id, date)
    return {
        "message": "Provider unavailability processing started",
        "task_id": task.id
    }


# ============================================
# ANALYTICS ENDPOINTS
# ============================================

@router.get("/analytics/utilization/{analytics_date}", response_model=UtilizationMetrics, tags=["Analytics"])
def get_utilization_metrics(analytics_date: str, db: Session = Depends(get_db)):
    """Get provider utilization metrics for a date."""
    try:
        target_date = datetime.strptime(analytics_date, "%Y-%m-%d").date()
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid date format")
    
    # Count providers
    total_providers = db.query(Provider).filter(Provider.is_active == True).count()
    
    # Providers with at least one encounter
    active_providers = db.query(ScheduledEncounter.provider_id).filter(
        ScheduledEncounter.scheduled_date == target_date,
        ScheduledEncounter.provider_id != None
    ).distinct().count()
    
    # Encounter counts by status
    total_encounters = db.query(ScheduledEncounter).filter(
        ScheduledEncounter.scheduled_date == target_date
    ).count()
    
    completed = db.query(ScheduledEncounter).filter(
        ScheduledEncounter.scheduled_date == target_date,
        ScheduledEncounter.status == EncounterStatus.COMPLETED
    ).count()
    
    cancelled = db.query(ScheduledEncounter).filter(
        ScheduledEncounter.scheduled_date == target_date,
        ScheduledEncounter.status == EncounterStatus.CANCELLED
    ).count()
    
    # Average encounters per active provider
    avg_encounters = total_encounters / active_providers if active_providers > 0 else 0
    
    return UtilizationMetrics(
        date=analytics_date,
        total_providers=total_providers,
        active_providers=active_providers,
        total_encounters=total_encounters,
        completed_encounters=completed,
        cancelled_encounters=cancelled,
        average_encounters_per_provider=round(avg_encounters, 2),
        total_travel_time_mins=0  # Would need to calculate from actual routes
    )


# ============================================
# ML PREDICTION ENDPOINTS
# ============================================

@router.get("/predictions/cancellation/{encounter_id}", tags=["Predictions"])
def predict_cancellation(encounter_id: int, db: Session = Depends(get_db)):
    """Get cancellation prediction for an encounter."""
    encounter = db.query(ScheduledEncounter).get(encounter_id)
    if not encounter:
        raise HTTPException(status_code=404, detail="Encounter not found")
    
    patient = db.query(Patient).get(encounter.patient_id)
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")
    
    predictor = MLPredictor()
    predictor.load_models()
    
    prediction = predictor.predict_cancellation({
        'patient_age': patient.age or 60,
        'days_since_surgery': patient.days_since_surgery or 0,
        'previous_cancellations': patient.previous_cancellations or 0,
        'day_of_week': encounter.scheduled_date.weekday(),
        'hour_of_day': 10,  # Placeholder
        'encounter_type_id': encounter.encounter_type_id,
        'visit_number': encounter.visit_number,
        'mobility_score': patient.mobility_score or 5
    })
    
    return {
        "encounter_id": encounter_id,
        "cancellation_probability": round(prediction.probability, 3),
        "risk_level": prediction.risk_level
    }


# ============================================
# ENCOUNTER TYPES ENDPOINTS
# ============================================

@router.get("/encounter-types", tags=["Encounter Types"])
def list_encounter_types(db: Session = Depends(get_db)):
    """List all encounter types."""
    return db.query(EncounterType).all()


@router.post("/encounter-types", tags=["Encounter Types"])
def create_encounter_type(
    name: str,
    required_skill: str,
    base_duration_mins: int,
    description: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """Create a new encounter type."""
    enc_type = EncounterType(
        name=name,
        required_skill=required_skill,
        base_duration_mins=base_duration_mins,
        description=description
    )
    db.add(enc_type)
    db.commit()
    db.refresh(enc_type)
    return enc_type


