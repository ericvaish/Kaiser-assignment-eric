"""
OR-Tools VRPTW Optimizer for Healthcare Scheduling.

This module implements a Vehicle Routing Problem with Time Windows (VRPTW) solver
using Google OR-Tools. It handles the core optimization constraints:

1. Max 5 encounters per provider per day (capacity constraint)
2. Skill-type matching (providers can only handle encounters matching their skills)
3. Variable encounter durations
4. Patient time window preferences
5. Provider working hours

The objective is to minimize total travel time while respecting all constraints.
"""

from dataclasses import dataclass, field
from typing import Optional
from ortools.constraint_solver import routing_enums_pb2, pywrapcp
import logging

logger = logging.getLogger(__name__)


@dataclass
class Location:
    """A location (patient or provider depot) in the routing problem."""
    id: int
    latitude: float
    longitude: float
    is_depot: bool = False
    provider_id: Optional[int] = None  # Set if this is a provider's home/depot


@dataclass 
class EncounterRequest:
    """An encounter that needs to be scheduled."""
    id: int
    patient_id: int
    location_idx: int  # Index in the locations list
    required_skill: str  # 'PT', 'RN', 'ST', etc.
    duration_mins: int
    time_window_start: int  # Minutes from midnight
    time_window_end: int  # Minutes from midnight


@dataclass
class ProviderInfo:
    """Information about a provider (vehicle in VRPTW terms)."""
    id: int
    depot_idx: int  # Index of home location in locations list
    skills: list[str]
    max_encounters: int = 5
    shift_start: int = 480  # 8:00 AM in minutes
    shift_end: int = 1080  # 6:00 PM in minutes


@dataclass
class OptimizationInput:
    """Input data for the VRPTW optimization."""
    locations: list[Location]
    encounters: list[EncounterRequest]
    providers: list[ProviderInfo]
    distance_matrix: list[list[int]]  # Travel times in seconds
    
    def __post_init__(self):
        """Validate input data."""
        num_locations = len(self.locations)
        if len(self.distance_matrix) != num_locations:
            raise ValueError(f"Distance matrix size {len(self.distance_matrix)} doesn't match locations count {num_locations}")
        for row in self.distance_matrix:
            if len(row) != num_locations:
                raise ValueError("Distance matrix must be square")


@dataclass
class RouteStop:
    """A stop in a provider's optimized route."""
    encounter_id: int
    patient_id: int
    location_idx: int
    arrival_time: int  # Minutes from midnight
    departure_time: int  # Minutes from midnight
    service_duration: int  # Minutes


@dataclass
class ProviderRoute:
    """An optimized route for a single provider."""
    provider_id: int
    stops: list[RouteStop] = field(default_factory=list)
    total_travel_time: int = 0  # Seconds
    total_encounters: int = 0
    
    @property
    def is_empty(self) -> bool:
        return len(self.stops) == 0


@dataclass
class OptimizationResult:
    """Result of the VRPTW optimization."""
    success: bool
    routes: dict[int, ProviderRoute]  # provider_id -> route
    unassigned_encounters: list[int]  # encounter IDs that couldn't be assigned
    total_travel_time: int  # Total travel time across all routes (seconds)
    solver_status: str
    
    @property
    def total_encounters_assigned(self) -> int:
        return sum(route.total_encounters for route in self.routes.values())


class VRPTWOptimizer:
    """
    Vehicle Routing Problem with Time Windows optimizer.
    
    Uses Google OR-Tools to find optimal routes for providers
    to visit patients while respecting all constraints.
    """
    
    def __init__(self, time_limit_seconds: int = 30):
        """
        Initialize optimizer.
        
        Args:
            time_limit_seconds: Maximum time to spend solving (default 30s)
        """
        self.time_limit_seconds = time_limit_seconds
    
    def solve(self, data: OptimizationInput) -> OptimizationResult:
        """
        Solve the VRPTW problem.
        
        Args:
            data: Input data containing locations, encounters, providers, and distances
            
        Returns:
            OptimizationResult with routes for each provider
        """
        logger.info(f"Starting optimization with {len(data.encounters)} encounters and {len(data.providers)} providers")
        
        if not data.encounters:
            return OptimizationResult(
                success=True,
                routes={p.id: ProviderRoute(provider_id=p.id) for p in data.providers},
                unassigned_encounters=[],
                total_travel_time=0,
                solver_status="NO_ENCOUNTERS"
            )
        
        num_locations = len(data.locations)
        num_providers = len(data.providers)
        
        # Get depot indices for each provider
        depot_indices = [p.depot_idx for p in data.providers]
        
        # Create routing index manager
        # Each provider starts and ends at their own depot
        manager = pywrapcp.RoutingIndexManager(
            num_locations,
            num_providers,
            depot_indices,  # Start depots
            depot_indices   # End depots (return home)
        )
        
        # Create routing model
        routing = pywrapcp.RoutingModel(manager)
        
        # Build index mappings
        encounter_by_location = {e.location_idx: e for e in data.encounters}
        provider_by_vehicle = {i: p for i, p in enumerate(data.providers)}
        
        # ============================================
        # CALLBACK 1: Transit time (travel + service)
        # ============================================
        def time_callback(from_index: int, to_index: int) -> int:
            """Calculate time to travel from one location to another, plus service time."""
            from_node = manager.IndexToNode(from_index)
            to_node = manager.IndexToNode(to_index)
            
            # Travel time in seconds
            travel_time = data.distance_matrix[from_node][to_node]
            
            # Add service time at origin if it's an encounter (not depot)
            service_time = 0
            if from_node in encounter_by_location:
                service_time = encounter_by_location[from_node].duration_mins * 60
            
            return travel_time + service_time
        
        transit_callback_index = routing.RegisterTransitCallback(time_callback)
        
        # Set arc cost evaluator (minimize total time)
        routing.SetArcCostEvaluatorOfAllVehicles(transit_callback_index)
        
        # ============================================
        # DIMENSION 1: Time windows
        # ============================================
        # Maximum time: 12 hours in seconds
        max_time = 12 * 3600
        
        routing.AddDimension(
            transit_callback_index,
            3600,  # Allow 1 hour waiting time (slack)
            max_time,  # Maximum time per route
            False,  # Don't force start cumul to zero
            "Time"
        )
        time_dimension = routing.GetDimensionOrDie("Time")
        
        # Set time windows for each encounter location
        for encounter in data.encounters:
            index = manager.NodeToIndex(encounter.location_idx)
            # Convert minutes to seconds
            start_seconds = encounter.time_window_start * 60
            end_seconds = encounter.time_window_end * 60
            time_dimension.CumulVar(index).SetRange(start_seconds, end_seconds)
        
        # Set time windows for provider depots (shift hours)
        for vehicle_id, provider in enumerate(data.providers):
            start_index = routing.Start(vehicle_id)
            end_index = routing.End(vehicle_id)
            
            shift_start_seconds = provider.shift_start * 60
            shift_end_seconds = provider.shift_end * 60
            
            time_dimension.CumulVar(start_index).SetRange(shift_start_seconds, shift_end_seconds)
            time_dimension.CumulVar(end_index).SetRange(shift_start_seconds, shift_end_seconds)
        
        # ============================================
        # DIMENSION 2: Capacity (max 5 encounters)
        # ============================================
        def demand_callback(from_index: int) -> int:
            """Each encounter location has demand of 1."""
            from_node = manager.IndexToNode(from_index)
            # Depots have 0 demand, encounters have 1
            if from_node in encounter_by_location:
                return 1
            return 0
        
        demand_callback_index = routing.RegisterUnaryTransitCallback(demand_callback)
        
        # Get capacities for each provider
        capacities = [p.max_encounters for p in data.providers]
        
        routing.AddDimensionWithVehicleCapacity(
            demand_callback_index,
            0,  # Null capacity slack
            capacities,  # Vehicle capacities
            True,  # Start cumul at zero
            "Capacity"
        )
        
        # ============================================
        # CONSTRAINT: Skill matching
        # ============================================
        for encounter in data.encounters:
            node_index = manager.NodeToIndex(encounter.location_idx)
            
            # Find all providers (vehicles) with the required skill
            allowed_vehicles = []
            for vehicle_id, provider in enumerate(data.providers):
                if encounter.required_skill in provider.skills:
                    allowed_vehicles.append(vehicle_id)
            
            if not allowed_vehicles:
                logger.warning(f"No provider has skill {encounter.required_skill} for encounter {encounter.id}")
                # Allow dropping this encounter
                routing.AddDisjunction([node_index], 100000)  # High penalty
            else:
                routing.SetAllowedVehiclesForIndex(allowed_vehicles, node_index)
        
        # Allow dropping encounters with a penalty (for infeasible cases)
        for encounter in data.encounters:
            node_index = manager.NodeToIndex(encounter.location_idx)
            routing.AddDisjunction([node_index], 100000)  # Penalty for dropping
        
        # ============================================
        # SEARCH PARAMETERS
        # ============================================
        search_parameters = pywrapcp.DefaultRoutingSearchParameters()
        
        # First solution strategy
        search_parameters.first_solution_strategy = (
            routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC
        )
        
        # Local search metaheuristic
        search_parameters.local_search_metaheuristic = (
            routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH
        )
        
        # Time limit
        search_parameters.time_limit.FromSeconds(self.time_limit_seconds)
        
        # Log search progress
        search_parameters.log_search = True
        
        # ============================================
        # SOLVE
        # ============================================
        logger.info("Starting OR-Tools solver...")
        solution = routing.SolveWithParameters(search_parameters)
        
        # Get solver status
        status_map = {
            0: "ROUTING_NOT_SOLVED",
            1: "ROUTING_SUCCESS",
            2: "ROUTING_PARTIAL_SUCCESS_LOCAL_OPTIMUM_NOT_REACHED",
            3: "ROUTING_FAIL",
            4: "ROUTING_FAIL_TIMEOUT",
            5: "ROUTING_INVALID",
            6: "ROUTING_INFEASIBLE"
        }
        solver_status = status_map.get(routing.status(), "UNKNOWN")
        logger.info(f"Solver status: {solver_status}")
        
        if not solution:
            return OptimizationResult(
                success=False,
                routes={p.id: ProviderRoute(provider_id=p.id) for p in data.providers},
                unassigned_encounters=[e.id for e in data.encounters],
                total_travel_time=0,
                solver_status=solver_status
            )
        
        # ============================================
        # EXTRACT SOLUTION
        # ============================================
        routes = {}
        total_travel_time = 0
        assigned_encounters = set()
        
        for vehicle_id in range(num_providers):
            provider = provider_by_vehicle[vehicle_id]
            route = ProviderRoute(provider_id=provider.id)
            
            index = routing.Start(vehicle_id)
            route_travel_time = 0
            
            while not routing.IsEnd(index):
                node = manager.IndexToNode(index)
                
                # Skip depot nodes
                if node in encounter_by_location:
                    encounter = encounter_by_location[node]
                    time_var = time_dimension.CumulVar(index)
                    
                    arrival_seconds = solution.Min(time_var)
                    arrival_mins = arrival_seconds // 60
                    
                    stop = RouteStop(
                        encounter_id=encounter.id,
                        patient_id=encounter.patient_id,
                        location_idx=node,
                        arrival_time=arrival_mins,
                        departure_time=arrival_mins + encounter.duration_mins,
                        service_duration=encounter.duration_mins
                    )
                    route.stops.append(stop)
                    assigned_encounters.add(encounter.id)
                
                # Add arc cost to travel time
                next_index = solution.Value(routing.NextVar(index))
                route_travel_time += routing.GetArcCostForVehicle(index, next_index, vehicle_id)
                index = next_index
            
            route.total_travel_time = route_travel_time
            route.total_encounters = len(route.stops)
            total_travel_time += route_travel_time
            routes[provider.id] = route
        
        # Find unassigned encounters
        unassigned = [e.id for e in data.encounters if e.id not in assigned_encounters]
        
        logger.info(f"Optimization complete: {len(assigned_encounters)} assigned, {len(unassigned)} unassigned")
        
        return OptimizationResult(
            success=True,
            routes=routes,
            unassigned_encounters=unassigned,
            total_travel_time=total_travel_time,
            solver_status=solver_status
        )


# ============================================
# LOCAL REPAIR HEURISTICS
# ============================================

def cheapest_insertion(
    current_route: list[int],
    new_location_idx: int,
    distance_matrix: list[list[int]]
) -> tuple[int, int]:
    """
    Find the best position to insert a new location into an existing route.
    
    Args:
        current_route: List of location indices in route order
        new_location_idx: Index of new location to insert
        distance_matrix: Matrix of travel times
        
    Returns:
        Tuple of (best_position, cost_increase)
    """
    if len(current_route) < 2:
        return 1, 0
    
    best_position = None
    best_cost_increase = float('inf')
    
    for i in range(1, len(current_route)):
        prev_node = current_route[i - 1]
        next_node = current_route[i]
        
        # Cost of inserting between prev and next
        cost_increase = (
            distance_matrix[prev_node][new_location_idx] +
            distance_matrix[new_location_idx][next_node] -
            distance_matrix[prev_node][next_node]
        )
        
        if cost_increase < best_cost_increase:
            best_cost_increase = cost_increase
            best_position = i
    
    return best_position, best_cost_increase


def two_opt_swap(route: list[int], i: int, j: int) -> list[int]:
    """
    Perform 2-opt swap on a route.
    
    Reverses the segment between positions i and j.
    
    Args:
        route: Current route as list of location indices
        i: Start position of segment to reverse
        j: End position of segment to reverse
        
    Returns:
        New route with segment reversed
    """
    new_route = route[:i] + route[i:j+1][::-1] + route[j+1:]
    return new_route


def calculate_route_cost(route: list[int], distance_matrix: list[list[int]]) -> int:
    """Calculate total travel time for a route."""
    total = 0
    for i in range(len(route) - 1):
        total += distance_matrix[route[i]][route[i + 1]]
    return total


def improve_route_2opt(
    route: list[int],
    distance_matrix: list[list[int]],
    max_iterations: int = 100
) -> list[int]:
    """
    Improve a route using 2-opt local search.
    
    Args:
        route: Current route as list of location indices
        distance_matrix: Matrix of travel times
        max_iterations: Maximum improvement iterations
        
    Returns:
        Improved route
    """
    improved = True
    iteration = 0
    best_route = route.copy()
    best_cost = calculate_route_cost(best_route, distance_matrix)
    
    while improved and iteration < max_iterations:
        improved = False
        iteration += 1
        
        for i in range(1, len(best_route) - 2):
            for j in range(i + 1, len(best_route) - 1):
                new_route = two_opt_swap(best_route, i, j)
                new_cost = calculate_route_cost(new_route, distance_matrix)
                
                if new_cost < best_cost:
                    best_route = new_route
                    best_cost = new_cost
                    improved = True
                    break
            if improved:
                break
    
    return best_route


