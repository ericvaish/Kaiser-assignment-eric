"""
Celery tasks for scheduling operations.

Handles:
1. Full schedule optimization for a date
2. Real-time event handling (cancellations, new requests, etc.)
3. Local repair heuristics for minor changes
"""

from datetime import date, datetime, timedelta
from typing import Optional
import logging
import redis
import json

from app.tasks.celery_app import celery_app
from app.core.config import settings
from app.core.database import SessionLocal
from app.models import Patient, Provider, ScheduledEncounter, EncounterType
from app.models.encounter import EncounterStatus
from app.services.optimizer import (
    VRPTWOptimizer, OptimizationInput, Location,
    EncounterRequest, ProviderInfo, cheapest_insertion
)
from app.services.routing import OSRMRoutingService
from app.services.ml_predictor import MLPredictor

logger = logging.getLogger(__name__)

# Redis client for pub/sub notifications
redis_client = redis.from_url(settings.REDIS_URL)


def get_db():
    """Get database session for tasks."""
    db = SessionLocal()
    try:
        return db
    finally:
        pass  # Caller must close


@celery_app.task(bind=True, max_retries=3)
def optimize_daily_schedule(
    self,
    target_date: Optional[str] = None,
    date_offset_days: int = 0,
    provider_ids: Optional[list[int]] = None
) -> dict:
    """
    Optimize the schedule for a specific date.
    
    This is the main optimization task that:
    1. Fetches all pending encounters for the date
    2. Fetches all available providers
    3. Calculates distance matrix via OSRM
    4. Runs OR-Tools VRPTW solver
    5. Updates database with assignments
    6. Publishes results via Redis
    
    Args:
        target_date: Date string (YYYY-MM-DD) or None for today
        date_offset_days: Days to add to today if target_date is None
        provider_ids: Optional list of provider IDs to include (None = all)
        
    Returns:
        Dictionary with optimization results
    """
    db = get_db()
    try:
        # Determine target date
        if target_date:
            schedule_date = datetime.strptime(target_date, "%Y-%m-%d").date()
        else:
            schedule_date = date.today() + timedelta(days=date_offset_days)
        
        logger.info(f"Starting optimization for {schedule_date}")
        
        # Fetch encounters that need scheduling
        encounters_query = db.query(ScheduledEncounter).filter(
            ScheduledEncounter.scheduled_date == schedule_date,
            ScheduledEncounter.status == EncounterStatus.SCHEDULED
        )
        encounters = encounters_query.all()
        
        if not encounters:
            logger.info("No encounters to schedule")
            return {"success": True, "message": "No encounters to schedule", "date": str(schedule_date)}
        
        # Fetch providers
        providers_query = db.query(Provider).filter(Provider.is_active == True)
        if provider_ids:
            providers_query = providers_query.filter(Provider.id.in_(provider_ids))
        providers = providers_query.all()
        
        if not providers:
            logger.error("No active providers available")
            return {"success": False, "error": "No providers available"}
        
        # Build location list (providers first as depots, then patients)
        locations = []
        location_idx = 0
        provider_depot_map = {}  # provider_id -> depot_idx
        
        # Add provider home locations as depots
        for provider in providers:
            locations.append(Location(
                id=provider.id,
                latitude=float(provider.home_latitude),
                longitude=float(provider.home_longitude),
                is_depot=True,
                provider_id=provider.id
            ))
            provider_depot_map[provider.id] = location_idx
            location_idx += 1
        
        # Add patient locations for each encounter
        encounter_location_map = {}  # encounter_id -> location_idx
        patient_cache = {}  # patient_id -> Patient
        
        for encounter in encounters:
            patient = patient_cache.get(encounter.patient_id)
            if not patient:
                patient = db.query(Patient).get(encounter.patient_id)
                patient_cache[encounter.patient_id] = patient
            
            if not patient:
                logger.warning(f"Patient {encounter.patient_id} not found for encounter {encounter.id}")
                continue
            
            locations.append(Location(
                id=encounter.id,
                latitude=float(patient.latitude),
                longitude=float(patient.longitude),
                is_depot=False
            ))
            encounter_location_map[encounter.id] = location_idx
            location_idx += 1
        
        # Get distance matrix from OSRM
        routing_service = OSRMRoutingService()
        coords = [(loc.latitude, loc.longitude) for loc in locations]
        matrix_result = routing_service.get_distance_matrix(coords)
        
        # Build ML predictor for duration estimates
        ml_predictor = MLPredictor()
        ml_predictor.load_models()
        
        # Build encounter requests with ML-enhanced durations
        encounter_requests = []
        for encounter in encounters:
            if encounter.id not in encounter_location_map:
                continue
            
            patient = patient_cache.get(encounter.patient_id)
            encounter_type = db.query(EncounterType).get(encounter.encounter_type_id)
            
            # Get ML duration prediction
            base_duration = encounter_type.base_duration_mins if encounter_type else 30
            duration_pred = ml_predictor.predict_duration({
                'encounter_type_id': encounter.encounter_type_id,
                'patient_age': patient.age if patient else 60,
                'visit_number': encounter.visit_number,
                'provider_experience_years': 5,  # Will be refined after assignment
                'mobility_score': patient.mobility_score if patient else 5,
                'base_duration_mins': base_duration
            })
            
            # Time windows (convert to minutes from midnight)
            if patient and patient.preferred_time_start:
                tw_start = patient.preferred_time_start.hour * 60 + patient.preferred_time_start.minute
            else:
                tw_start = 8 * 60  # 8 AM default
            
            if patient and patient.preferred_time_end:
                tw_end = patient.preferred_time_end.hour * 60 + patient.preferred_time_end.minute
            else:
                tw_end = 18 * 60  # 6 PM default
            
            encounter_requests.append(EncounterRequest(
                id=encounter.id,
                patient_id=encounter.patient_id,
                location_idx=encounter_location_map[encounter.id],
                required_skill=encounter_type.required_skill if encounter_type else 'RN',
                duration_mins=duration_pred.estimated_minutes,
                time_window_start=tw_start,
                time_window_end=tw_end
            ))
        
        # Build provider info
        provider_infos = []
        for provider in providers:
            shift_start = provider.shift_start.hour * 60 + provider.shift_start.minute if provider.shift_start else 480
            shift_end = provider.shift_end.hour * 60 + provider.shift_end.minute if provider.shift_end else 1080
            
            provider_infos.append(ProviderInfo(
                id=provider.id,
                depot_idx=provider_depot_map[provider.id],
                skills=list(provider.skills) if provider.skills else [],
                max_encounters=provider.max_daily_encounters,
                shift_start=shift_start,
                shift_end=shift_end
            ))
        
        # Create optimization input
        opt_input = OptimizationInput(
            locations=locations,
            encounters=encounter_requests,
            providers=provider_infos,
            distance_matrix=matrix_result.durations
        )
        
        # Run optimizer
        optimizer = VRPTWOptimizer(time_limit_seconds=settings.OPTIMIZATION_TIME_LIMIT_SECONDS)
        result = optimizer.solve(opt_input)
        
        # Update database with results
        if result.success:
            for provider_id, route in result.routes.items():
                for order, stop in enumerate(route.stops):
                    encounter = db.query(ScheduledEncounter).get(stop.encounter_id)
                    if encounter:
                        encounter.provider_id = provider_id
                        encounter.route_order = order + 1
                        encounter.scheduled_time = datetime.strptime(
                            f"{stop.arrival_time // 60:02d}:{stop.arrival_time % 60:02d}",
                            "%H:%M"
                        ).time()
                        encounter.estimated_duration_mins = stop.service_duration
            
            db.commit()
            logger.info(f"Schedule optimization complete: {result.total_encounters_assigned} assigned")
        
        # Publish results via Redis
        result_data = {
            "date": str(schedule_date),
            "success": result.success,
            "total_assigned": result.total_encounters_assigned,
            "unassigned": result.unassigned_encounters,
            "total_travel_time_mins": result.total_travel_time // 60,
            "solver_status": result.solver_status
        }
        redis_client.publish("schedule_updates", json.dumps(result_data))
        
        return result_data
        
    except Exception as e:
        logger.exception(f"Optimization failed: {e}")
        db.rollback()
        raise self.retry(exc=e, countdown=60)
    finally:
        db.close()


@celery_app.task(bind=True)
def handle_cancellation(self, encounter_id: int) -> dict:
    """
    Handle patient cancellation event.
    
    Steps:
    1. Mark encounter as cancelled
    2. Check if local repair can fill the slot
    3. If not, notify about open slot
    4. Publish update via Redis
    """
    db = get_db()
    try:
        encounter = db.query(ScheduledEncounter).get(encounter_id)
        if not encounter:
            return {"success": False, "error": "Encounter not found"}
        
        # Update patient's cancellation count
        patient = db.query(Patient).get(encounter.patient_id)
        if patient:
            patient.previous_cancellations = (patient.previous_cancellations or 0) + 1
        
        # Mark as cancelled
        encounter.status = EncounterStatus.CANCELLED
        
        # Get affected provider's route for the day
        provider_id = encounter.provider_id
        schedule_date = encounter.scheduled_date
        
        remaining_encounters = db.query(ScheduledEncounter).filter(
            ScheduledEncounter.provider_id == provider_id,
            ScheduledEncounter.scheduled_date == schedule_date,
            ScheduledEncounter.status == EncounterStatus.SCHEDULED,
            ScheduledEncounter.id != encounter_id
        ).order_by(ScheduledEncounter.route_order).all()
        
        # Re-number route orders
        for i, enc in enumerate(remaining_encounters):
            enc.route_order = i + 1
        
        db.commit()
        
        # Publish cancellation event
        event_data = {
            "event": "cancellation",
            "encounter_id": encounter_id,
            "provider_id": provider_id,
            "date": str(schedule_date),
            "remaining_encounters": len(remaining_encounters)
        }
        redis_client.publish("schedule_updates", json.dumps(event_data))
        
        logger.info(f"Cancellation processed for encounter {encounter_id}")
        
        return {
            "success": True,
            "encounter_id": encounter_id,
            "remaining_encounters": len(remaining_encounters)
        }
        
    except Exception as e:
        logger.exception(f"Failed to handle cancellation: {e}")
        db.rollback()
        return {"success": False, "error": str(e)}
    finally:
        db.close()


@celery_app.task(bind=True)
def handle_new_request(
    self,
    patient_id: int,
    encounter_type_id: int,
    preferred_date: str
) -> dict:
    """
    Handle new same-day encounter request.
    
    Uses cheapest insertion heuristic to find best slot.
    """
    db = get_db()
    try:
        schedule_date = datetime.strptime(preferred_date, "%Y-%m-%d").date()
        
        patient = db.query(Patient).get(patient_id)
        encounter_type = db.query(EncounterType).get(encounter_type_id)
        
        if not patient or not encounter_type:
            return {"success": False, "error": "Patient or encounter type not found"}
        
        # Find providers with required skill and capacity
        providers = db.query(Provider).filter(
            Provider.is_active == True,
            Provider.skills.contains([encounter_type.required_skill])
        ).all()
        
        best_insertion = None
        best_cost = float('inf')
        best_provider = None
        
        routing_service = OSRMRoutingService()
        
        for provider in providers:
            # Check current load
            current_encounters = db.query(ScheduledEncounter).filter(
                ScheduledEncounter.provider_id == provider.id,
                ScheduledEncounter.scheduled_date == schedule_date,
                ScheduledEncounter.status == EncounterStatus.SCHEDULED
            ).count()
            
            if current_encounters >= provider.max_daily_encounters:
                continue
            
            # Get current route
            route_encounters = db.query(ScheduledEncounter).filter(
                ScheduledEncounter.provider_id == provider.id,
                ScheduledEncounter.scheduled_date == schedule_date,
                ScheduledEncounter.status == EncounterStatus.SCHEDULED
            ).order_by(ScheduledEncounter.route_order).all()
            
            # Build current route coordinates
            route_coords = [(float(provider.home_latitude), float(provider.home_longitude))]
            for enc in route_encounters:
                p = db.query(Patient).get(enc.patient_id)
                if p:
                    route_coords.append((float(p.latitude), float(p.longitude)))
            route_coords.append((float(provider.home_latitude), float(provider.home_longitude)))
            
            # Add new patient location
            all_coords = route_coords[:-1] + [(float(patient.latitude), float(patient.longitude))] + [route_coords[-1]]
            
            # Get distance matrix
            matrix = routing_service.get_distance_matrix(all_coords)
            
            # Find cheapest insertion
            new_idx = len(route_coords) - 1  # Position of new patient
            current_route = list(range(len(route_coords)))
            
            position, cost = cheapest_insertion(current_route, new_idx, matrix.durations)
            
            if cost < best_cost:
                best_cost = cost
                best_insertion = position
                best_provider = provider
        
        if best_provider:
            # Create new encounter
            new_encounter = ScheduledEncounter(
                patient_id=patient_id,
                provider_id=best_provider.id,
                encounter_type_id=encounter_type_id,
                scheduled_date=schedule_date,
                route_order=best_insertion,
                estimated_duration_mins=encounter_type.base_duration_mins,
                status=EncounterStatus.SCHEDULED
            )
            db.add(new_encounter)
            
            # Reorder existing encounters
            existing = db.query(ScheduledEncounter).filter(
                ScheduledEncounter.provider_id == best_provider.id,
                ScheduledEncounter.scheduled_date == schedule_date,
                ScheduledEncounter.status == EncounterStatus.SCHEDULED,
                ScheduledEncounter.route_order >= best_insertion
            ).all()
            
            for enc in existing:
                enc.route_order += 1
            
            db.commit()
            
            result = {
                "success": True,
                "encounter_id": new_encounter.id,
                "provider_id": best_provider.id,
                "provider_name": best_provider.name,
                "insertion_position": best_insertion,
                "additional_travel_time_mins": best_cost // 60
            }
            
            redis_client.publish("schedule_updates", json.dumps({
                "event": "new_encounter",
                **result
            }))
            
            return result
        else:
            return {
                "success": False,
                "error": "No provider available with capacity and required skill"
            }
        
    except Exception as e:
        logger.exception(f"Failed to handle new request: {e}")
        db.rollback()
        return {"success": False, "error": str(e)}
    finally:
        db.close()


@celery_app.task(bind=True)
def handle_provider_unavailable(self, provider_id: int, date_str: str) -> dict:
    """
    Handle provider becoming unavailable.
    
    Triggers full re-optimization to reassign all encounters.
    """
    db = get_db()
    try:
        schedule_date = datetime.strptime(date_str, "%Y-%m-%d").date()
        
        # Get affected encounters
        affected = db.query(ScheduledEncounter).filter(
            ScheduledEncounter.provider_id == provider_id,
            ScheduledEncounter.scheduled_date == schedule_date,
            ScheduledEncounter.status == EncounterStatus.SCHEDULED
        ).all()
        
        # Unassign encounters
        for encounter in affected:
            encounter.provider_id = None
            encounter.route_order = None
            encounter.scheduled_time = None
        
        db.commit()
        
        logger.info(f"Provider {provider_id} unavailable: {len(affected)} encounters need reassignment")
        
        # Trigger re-optimization
        optimize_daily_schedule.delay(target_date=date_str)
        
        return {
            "success": True,
            "affected_encounters": len(affected),
            "reoptimization_triggered": True
        }
        
    except Exception as e:
        logger.exception(f"Failed to handle provider unavailable: {e}")
        db.rollback()
        return {"success": False, "error": str(e)}
    finally:
        db.close()


