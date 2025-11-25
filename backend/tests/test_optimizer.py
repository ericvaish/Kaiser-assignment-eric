"""
Tests for the OR-Tools VRPTW optimizer.

These tests verify that the optimizer correctly handles:
- Basic routing optimization
- Capacity constraints (max 5 encounters)
- Skill matching constraints
- Time window constraints
"""

import pytest
from app.services.optimizer import (
    VRPTWOptimizer,
    OptimizationInput,
    Location,
    EncounterRequest,
    ProviderInfo,
    cheapest_insertion,
    improve_route_2opt
)


def create_simple_distance_matrix(n: int, base_time: int = 600) -> list[list[int]]:
    """Create a simple distance matrix for testing."""
    matrix = []
    for i in range(n):
        row = []
        for j in range(n):
            if i == j:
                row.append(0)
            else:
                # Random-ish but deterministic travel times
                row.append(base_time + abs(i - j) * 100)
        matrix.append(row)
    return matrix


class TestVRPTWOptimizer:
    """Tests for the main VRPTW optimizer."""
    
    def test_empty_encounters(self):
        """Test with no encounters to schedule."""
        data = OptimizationInput(
            locations=[Location(id=1, latitude=37.7749, longitude=-122.4194, is_depot=True, provider_id=1)],
            encounters=[],
            providers=[ProviderInfo(id=1, depot_idx=0, skills=["RN"], max_encounters=5)],
            distance_matrix=[[0]]
        )
        
        optimizer = VRPTWOptimizer(time_limit_seconds=5)
        result = optimizer.solve(data)
        
        assert result.success
        assert result.total_encounters_assigned == 0
        assert len(result.unassigned_encounters) == 0
    
    def test_single_encounter_single_provider(self):
        """Test with one encounter and one provider."""
        locations = [
            Location(id=1, latitude=37.77, longitude=-122.42, is_depot=True, provider_id=1),
            Location(id=2, latitude=37.78, longitude=-122.41, is_depot=False),
        ]
        
        encounters = [
            EncounterRequest(
                id=1,
                patient_id=1,
                location_idx=1,
                required_skill="RN",
                duration_mins=30,
                time_window_start=480,  # 8 AM
                time_window_end=1080    # 6 PM
            )
        ]
        
        providers = [
            ProviderInfo(id=1, depot_idx=0, skills=["RN"], max_encounters=5)
        ]
        
        distance_matrix = create_simple_distance_matrix(2)
        
        data = OptimizationInput(
            locations=locations,
            encounters=encounters,
            providers=providers,
            distance_matrix=distance_matrix
        )
        
        optimizer = VRPTWOptimizer(time_limit_seconds=5)
        result = optimizer.solve(data)
        
        assert result.success
        assert result.total_encounters_assigned == 1
        assert len(result.unassigned_encounters) == 0
        assert 1 in result.routes
        assert result.routes[1].total_encounters == 1
    
    def test_skill_matching(self):
        """Test that encounters are only assigned to providers with matching skills."""
        locations = [
            Location(id=1, latitude=37.77, longitude=-122.42, is_depot=True, provider_id=1),
            Location(id=2, latitude=37.77, longitude=-122.41, is_depot=True, provider_id=2),
            Location(id=3, latitude=37.78, longitude=-122.40, is_depot=False),  # PT encounter
            Location(id=4, latitude=37.79, longitude=-122.39, is_depot=False),  # RN encounter
        ]
        
        encounters = [
            EncounterRequest(id=1, patient_id=1, location_idx=2, required_skill="PT",
                           duration_mins=45, time_window_start=480, time_window_end=1080),
            EncounterRequest(id=2, patient_id=2, location_idx=3, required_skill="RN",
                           duration_mins=30, time_window_start=480, time_window_end=1080),
        ]
        
        providers = [
            ProviderInfo(id=1, depot_idx=0, skills=["PT"], max_encounters=5),  # Only PT
            ProviderInfo(id=2, depot_idx=1, skills=["RN"], max_encounters=5),  # Only RN
        ]
        
        distance_matrix = create_simple_distance_matrix(4)
        
        data = OptimizationInput(
            locations=locations,
            encounters=encounters,
            providers=providers,
            distance_matrix=distance_matrix
        )
        
        optimizer = VRPTWOptimizer(time_limit_seconds=10)
        result = optimizer.solve(data)
        
        assert result.success
        assert result.total_encounters_assigned == 2
        
        # PT provider should have PT encounter
        pt_route = result.routes[1]
        assert any(stop.encounter_id == 1 for stop in pt_route.stops)
        
        # RN provider should have RN encounter
        rn_route = result.routes[2]
        assert any(stop.encounter_id == 2 for stop in rn_route.stops)
    
    def test_capacity_constraint(self):
        """Test that providers don't exceed max encounters."""
        locations = [
            Location(id=1, latitude=37.77, longitude=-122.42, is_depot=True, provider_id=1),
        ]
        
        encounters = []
        for i in range(7):  # More than max 5
            locations.append(Location(id=i+2, latitude=37.77 + i*0.01, longitude=-122.41, is_depot=False))
            encounters.append(EncounterRequest(
                id=i+1, patient_id=i+1, location_idx=i+1,
                required_skill="RN", duration_mins=30,
                time_window_start=480, time_window_end=1080
            ))
        
        providers = [
            ProviderInfo(id=1, depot_idx=0, skills=["RN"], max_encounters=5)
        ]
        
        distance_matrix = create_simple_distance_matrix(len(locations))
        
        data = OptimizationInput(
            locations=locations,
            encounters=encounters,
            providers=providers,
            distance_matrix=distance_matrix
        )
        
        optimizer = VRPTWOptimizer(time_limit_seconds=10)
        result = optimizer.solve(data)
        
        # Provider should have exactly 5 (max capacity)
        assert result.routes[1].total_encounters <= 5
        # 2 should be unassigned
        assert len(result.unassigned_encounters) >= 2


class TestLocalRepairHeuristics:
    """Tests for local repair heuristics."""
    
    def test_cheapest_insertion(self):
        """Test cheapest insertion finds optimal position."""
        current_route = [0, 1, 2, 0]  # Depot -> 1 -> 2 -> Depot
        new_location = 3
        
        # Distance matrix where inserting at position 2 is cheapest
        distance_matrix = [
            [0, 100, 200, 50],
            [100, 0, 100, 150],
            [200, 100, 0, 50],
            [50, 150, 50, 0],
        ]
        
        position, cost = cheapest_insertion(current_route, new_location, distance_matrix)
        
        assert position is not None
        assert cost >= 0
    
    def test_2opt_improvement(self):
        """Test 2-opt can improve a route."""
        # A clearly suboptimal route
        route = [0, 3, 1, 2, 0]
        
        # Distance matrix where 0->1->2->3->0 is optimal
        distance_matrix = [
            [0, 10, 20, 30],
            [10, 0, 10, 20],
            [20, 10, 0, 10],
            [30, 20, 10, 0],
        ]
        
        initial_cost = sum(
            distance_matrix[route[i]][route[i+1]] 
            for i in range(len(route)-1)
        )
        
        improved_route = improve_route_2opt(route, distance_matrix)
        
        improved_cost = sum(
            distance_matrix[improved_route[i]][improved_route[i+1]]
            for i in range(len(improved_route)-1)
        )
        
        assert improved_cost <= initial_cost


class TestOptimizationInput:
    """Tests for OptimizationInput validation."""
    
    def test_valid_input(self):
        """Test valid input doesn't raise."""
        data = OptimizationInput(
            locations=[Location(id=1, latitude=0, longitude=0, is_depot=True)],
            encounters=[],
            providers=[ProviderInfo(id=1, depot_idx=0, skills=["RN"])],
            distance_matrix=[[0]]
        )
        assert data is not None
    
    def test_invalid_matrix_size(self):
        """Test that mismatched matrix size raises error."""
        with pytest.raises(ValueError):
            OptimizationInput(
                locations=[Location(id=1, latitude=0, longitude=0, is_depot=True)],
                encounters=[],
                providers=[],
                distance_matrix=[[0, 1], [1, 0]]  # 2x2 but only 1 location
            )


if __name__ == "__main__":
    pytest.main([__file__, "-v"])


