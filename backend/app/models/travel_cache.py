"""Travel matrix cache for storing OSRM routing results."""
from sqlalchemy import Column, Integer, Numeric, DateTime, Index
from sqlalchemy.sql import func
from app.core.database import Base


class TravelMatrixCache(Base):
    """
    Cache for travel times and distances between locations.
    
    Stores OSRM routing results to avoid repeated API calls.
    Cache entries expire after a configurable period.
    """
    __tablename__ = "travel_matrix_cache"
    
    id = Column(Integer, primary_key=True, index=True)
    
    # Origin coordinates
    origin_lat = Column(Numeric(10, 8), nullable=False)
    origin_lng = Column(Numeric(11, 8), nullable=False)
    
    # Destination coordinates
    dest_lat = Column(Numeric(10, 8), nullable=False)
    dest_lng = Column(Numeric(11, 8), nullable=False)
    
    # Routing results
    distance_meters = Column(Integer, nullable=False)
    duration_seconds = Column(Integer, nullable=False)
    
    # Cache metadata
    cached_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Composite index for fast lookups
    __table_args__ = (
        Index(
            'idx_travel_cache_coords',
            'origin_lat', 'origin_lng', 'dest_lat', 'dest_lng'
        ),
    )
    
    def __repr__(self):
        return f"<TravelCache(({self.origin_lat},{self.origin_lng})->({self.dest_lat},{self.dest_lng}): {self.duration_seconds}s)>"


