"""
OSRM Routing Service - Self-hosted routing using OpenStreetMap data.

This service interfaces with a local OSRM instance to calculate:
- Travel times between locations
- Distance matrices for the optimizer
- Turn-by-turn directions for providers

No paid APIs required - uses freely available OpenStreetMap data.
"""

import httpx
import logging
from typing import Optional
from dataclasses import dataclass
from app.core.config import settings

logger = logging.getLogger(__name__)


@dataclass
class RouteResult:
    """Result of a single route calculation."""
    distance_meters: int
    duration_seconds: int
    geometry: Optional[str] = None  # Encoded polyline
    

@dataclass
class MatrixResult:
    """Result of a distance matrix calculation."""
    durations: list[list[int]]  # Matrix of travel times in seconds
    distances: list[list[int]]  # Matrix of distances in meters
    

class OSRMRoutingService:
    """
    Service for calculating routes and distance matrices using OSRM.
    
    OSRM (Open Source Routing Machine) is a self-hosted routing engine
    that uses OpenStreetMap data. It provides:
    - Fast route calculations
    - Distance matrix calculations (table service)
    - No API key required
    
    Setup requires downloading OSM data and preprocessing:
    1. Download OSM extract (e.g., california-latest.osm.pbf)
    2. Run osrm-extract, osrm-partition, osrm-customize
    3. Start osrm-routed server
    """
    
    def __init__(self, base_url: Optional[str] = None):
        """
        Initialize OSRM service.
        
        Args:
            base_url: OSRM server URL (default from settings)
        """
        self.base_url = base_url or settings.OSRM_URL
        self.client = httpx.Client(timeout=30.0)
    
    async def get_route(
        self,
        origin: tuple[float, float],
        destination: tuple[float, float],
        include_geometry: bool = False
    ) -> RouteResult:
        """
        Calculate route between two points.
        
        Args:
            origin: (latitude, longitude) of origin
            destination: (latitude, longitude) of destination
            include_geometry: Whether to include route geometry
            
        Returns:
            RouteResult with distance and duration
        """
        # OSRM uses lon,lat format
        coords = f"{origin[1]},{origin[0]};{destination[1]},{destination[0]}"
        url = f"{self.base_url}/route/v1/driving/{coords}"
        
        params = {
            "overview": "full" if include_geometry else "false",
            "steps": "false"
        }
        
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(url, params=params)
            response.raise_for_status()
            data = response.json()
        
        if data.get("code") != "Ok":
            raise ValueError(f"OSRM error: {data.get('message', 'Unknown error')}")
        
        route = data["routes"][0]
        return RouteResult(
            distance_meters=int(route["distance"]),
            duration_seconds=int(route["duration"]),
            geometry=route.get("geometry") if include_geometry else None
        )
    
    def get_distance_matrix(
        self,
        locations: list[tuple[float, float]]
    ) -> MatrixResult:
        """
        Calculate distance matrix for multiple locations.
        
        Uses OSRM's table service to efficiently calculate all pairwise
        travel times and distances in a single request.
        
        Args:
            locations: List of (latitude, longitude) tuples
            
        Returns:
            MatrixResult with duration and distance matrices
        """
        if not locations:
            return MatrixResult(durations=[], distances=[])
        
        if len(locations) == 1:
            return MatrixResult(durations=[[0]], distances=[[0]])
        
        # OSRM uses lon,lat format
        coords = ";".join([f"{lng},{lat}" for lat, lng in locations])
        url = f"{self.base_url}/table/v1/driving/{coords}"
        
        params = {
            "annotations": "duration,distance"
        }
        
        try:
            response = self.client.get(url, params=params)
            response.raise_for_status()
            data = response.json()
            
            if data.get("code") != "Ok":
                logger.error(f"OSRM error: {data.get('message', 'Unknown error')}")
                # Return fallback matrix with estimated values
                return self._fallback_matrix(locations)
            
            durations = data.get("durations", [])
            distances = data.get("distances", [])
            
            # Convert None values to large numbers (unreachable)
            durations = [
                [int(d) if d is not None else 999999 for d in row]
                for row in durations
            ]
            distances = [
                [int(d) if d is not None else 999999 for d in row]
                for row in distances
            ]
            
            return MatrixResult(durations=durations, distances=distances)
            
        except httpx.RequestError as e:
            logger.warning(f"OSRM request failed: {e}, using fallback")
            return self._fallback_matrix(locations)
    
    def _fallback_matrix(self, locations: list[tuple[float, float]]) -> MatrixResult:
        """
        Calculate fallback distance matrix using Haversine distance.
        
        Used when OSRM is unavailable. Estimates travel time assuming
        average speed of 30 km/h.
        """
        import math
        
        def haversine(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
            """Calculate Haversine distance in meters."""
            R = 6371000  # Earth radius in meters
            
            phi1 = math.radians(lat1)
            phi2 = math.radians(lat2)
            delta_phi = math.radians(lat2 - lat1)
            delta_lambda = math.radians(lon2 - lon1)
            
            a = (math.sin(delta_phi / 2) ** 2 +
                 math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2) ** 2)
            c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
            
            return R * c
        
        n = len(locations)
        distances = [[0] * n for _ in range(n)]
        durations = [[0] * n for _ in range(n)]
        
        avg_speed_mps = 30 * 1000 / 3600  # 30 km/h in m/s
        
        for i in range(n):
            for j in range(n):
                if i != j:
                    dist = haversine(
                        locations[i][0], locations[i][1],
                        locations[j][0], locations[j][1]
                    )
                    distances[i][j] = int(dist * 1.3)  # Add 30% for road detours
                    durations[i][j] = int(distances[i][j] / avg_speed_mps)
        
        return MatrixResult(durations=durations, distances=distances)
    
    def get_route_sync(
        self,
        origin: tuple[float, float],
        destination: tuple[float, float]
    ) -> RouteResult:
        """Synchronous version of get_route."""
        coords = f"{origin[1]},{origin[0]};{destination[1]},{destination[0]}"
        url = f"{self.base_url}/route/v1/driving/{coords}"
        
        params = {"overview": "false", "steps": "false"}
        
        try:
            response = self.client.get(url, params=params)
            response.raise_for_status()
            data = response.json()
            
            if data.get("code") != "Ok":
                # Use Haversine fallback
                return self._fallback_route(origin, destination)
            
            route = data["routes"][0]
            return RouteResult(
                distance_meters=int(route["distance"]),
                duration_seconds=int(route["duration"])
            )
        except httpx.RequestError:
            return self._fallback_route(origin, destination)
    
    def _fallback_route(
        self,
        origin: tuple[float, float],
        destination: tuple[float, float]
    ) -> RouteResult:
        """Fallback route calculation using Haversine."""
        import math
        
        lat1, lon1 = origin
        lat2, lon2 = destination
        
        R = 6371000
        phi1, phi2 = math.radians(lat1), math.radians(lat2)
        delta_phi = math.radians(lat2 - lat1)
        delta_lambda = math.radians(lon2 - lon1)
        
        a = (math.sin(delta_phi / 2) ** 2 +
             math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2) ** 2)
        c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
        
        distance = int(R * c * 1.3)
        duration = int(distance / (30 * 1000 / 3600))
        
        return RouteResult(distance_meters=distance, duration_seconds=duration)
    
    def close(self):
        """Close the HTTP client."""
        self.client.close()
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()


