"""Patient model for post-surgery care recipients."""
from sqlalchemy import Column, Integer, String, Text, Numeric, Time, DateTime, Boolean
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.core.database import Base


class Patient(Base):
    """
    Patient entity - individuals receiving post-surgery care at home.
    
    Attributes:
        id: Unique identifier
        name: Patient's full name
        address: Street address for home visits
        latitude/longitude: Geocoded location for routing
        preferred_time_start/end: Patient's preferred visit time window
        care_plan_id: Reference to care plan (external system)
        mobility_score: 1-10 score affecting visit duration
        age: Patient age (affects duration predictions)
        days_since_surgery: Days since surgery date
        previous_cancellations: Count of past cancellations
    """
    __tablename__ = "patients"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    address = Column(Text, nullable=False)
    latitude = Column(Numeric(10, 8), nullable=False)
    longitude = Column(Numeric(11, 8), nullable=False)
    
    # Time window preferences (in local time)
    preferred_time_start = Column(Time, default="08:00")
    preferred_time_end = Column(Time, default="18:00")
    
    # Care plan reference
    care_plan_id = Column(Integer, nullable=True)
    
    # ML features for predictions
    age = Column(Integer, nullable=True)
    mobility_score = Column(Integer, default=5)  # 1-10 scale
    days_since_surgery = Column(Integer, default=0)
    previous_cancellations = Column(Integer, default=0)
    
    # Status
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relationships
    encounters = relationship("ScheduledEncounter", back_populates="patient")
    
    def __repr__(self):
        return f"<Patient(id={self.id}, name='{self.name}')>"
    
    @property
    def coordinates(self) -> tuple[float, float]:
        """Return (latitude, longitude) tuple."""
        return (float(self.latitude), float(self.longitude))


