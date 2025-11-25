"""Provider model for healthcare professionals."""
from sqlalchemy import Column, Integer, String, Numeric, Time, Boolean, DateTime, ARRAY
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.core.database import Base


class Provider(Base):
    """
    Provider entity - healthcare professionals who visit patients.
    
    Types include:
    - PT: Physical Therapist
    - RN: Registered Nurse
    - ST: Speech Therapist
    - OT: Occupational Therapist
    
    Attributes:
        id: Unique identifier
        name: Provider's full name
        home_latitude/longitude: Starting location for daily routes
        skills: Array of skill codes ['PT', 'RN', 'ST', 'OT']
        max_daily_encounters: Maximum visits per day (default 5)
        shift_start/end: Working hours
        experience_years: Years of experience (affects duration)
    """
    __tablename__ = "providers"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    email = Column(String(255), unique=True, nullable=True)
    
    # Home/starting location
    home_latitude = Column(Numeric(10, 8), nullable=False)
    home_longitude = Column(Numeric(11, 8), nullable=False)
    
    # Skills - PostgreSQL array of skill codes
    skills = Column(ARRAY(String(10)), nullable=False, default=[])
    
    # Capacity constraints
    max_daily_encounters = Column(Integer, default=5)
    
    # Working hours
    shift_start = Column(Time, default="08:00")
    shift_end = Column(Time, default="18:00")
    
    # ML features
    experience_years = Column(Integer, default=1)
    
    # Status
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relationships
    encounters = relationship("ScheduledEncounter", back_populates="provider")
    
    def __repr__(self):
        return f"<Provider(id={self.id}, name='{self.name}', skills={self.skills})>"
    
    @property
    def coordinates(self) -> tuple[float, float]:
        """Return (latitude, longitude) tuple for home location."""
        return (float(self.home_latitude), float(self.home_longitude))
    
    def has_skill(self, skill: str) -> bool:
        """Check if provider has a specific skill."""
        return skill in (self.skills or [])
    
    @property
    def shift_duration_hours(self) -> float:
        """Calculate shift duration in hours."""
        start_seconds = self.shift_start.hour * 3600 + self.shift_start.minute * 60
        end_seconds = self.shift_end.hour * 3600 + self.shift_end.minute * 60
        return (end_seconds - start_seconds) / 3600


