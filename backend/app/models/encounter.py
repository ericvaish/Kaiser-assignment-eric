"""Encounter models for visit types and scheduled encounters."""
from sqlalchemy import Column, Integer, String, Date, Time, DateTime, ForeignKey, Enum
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.core.database import Base
import enum


class EncounterStatus(str, enum.Enum):
    """Status of a scheduled encounter."""
    SCHEDULED = "scheduled"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    RESCHEDULED = "rescheduled"


class EncounterType(Base):
    """
    Encounter type definitions.
    
    Each type requires a specific skill and has a base duration.
    
    Examples:
    - Physical Therapy Session: PT, 45 mins
    - Nursing Assessment: RN, 30 mins
    - Speech Therapy: ST, 60 mins
    - Wound Care: RN, 30 mins
    """
    __tablename__ = "encounter_types"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False, unique=True)
    description = Column(String(500), nullable=True)
    
    # Required skill code (PT, RN, ST, OT)
    required_skill = Column(String(10), nullable=False)
    
    # Base duration in minutes (can be adjusted by ML model)
    base_duration_mins = Column(Integer, nullable=False)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    encounters = relationship("ScheduledEncounter", back_populates="encounter_type")
    
    def __repr__(self):
        return f"<EncounterType(name='{self.name}', skill={self.required_skill}, duration={self.base_duration_mins}min)>"


class ScheduledEncounter(Base):
    """
    Scheduled encounter - a specific visit between provider and patient.
    
    This is the core scheduling entity that the optimization engine works with.
    """
    __tablename__ = "scheduled_encounters"
    
    id = Column(Integer, primary_key=True, index=True)
    
    # Foreign keys
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=False)
    provider_id = Column(Integer, ForeignKey("providers.id"), nullable=True)  # Null until assigned
    encounter_type_id = Column(Integer, ForeignKey("encounter_types.id"), nullable=False)
    
    # Scheduling
    scheduled_date = Column(Date, nullable=False, index=True)
    scheduled_time = Column(Time, nullable=True)  # Set after optimization
    
    # Duration (may differ from base due to ML prediction)
    estimated_duration_mins = Column(Integer, nullable=True)
    actual_duration_mins = Column(Integer, nullable=True)  # Recorded after completion
    
    # Route order (position in provider's daily route)
    route_order = Column(Integer, nullable=True)
    
    # Status tracking
    status = Column(
        Enum(EncounterStatus),
        default=EncounterStatus.SCHEDULED,
        nullable=False
    )
    
    # ML features
    visit_number = Column(Integer, default=1)  # Nth visit for this patient
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    
    # Relationships
    patient = relationship("Patient", back_populates="encounters")
    provider = relationship("Provider", back_populates="encounters")
    encounter_type = relationship("EncounterType", back_populates="encounters")
    
    def __repr__(self):
        return f"<ScheduledEncounter(id={self.id}, patient={self.patient_id}, provider={self.provider_id}, date={self.scheduled_date})>"
    
    @property
    def duration_mins(self) -> int:
        """Get effective duration (estimated or base from type)."""
        if self.estimated_duration_mins:
            return self.estimated_duration_mins
        if self.encounter_type:
            return self.encounter_type.base_duration_mins
        return 30  # Default fallback
    
    @property
    def required_skill(self) -> str:
        """Get required skill from encounter type."""
        if self.encounter_type:
            return self.encounter_type.required_skill
        return ""


