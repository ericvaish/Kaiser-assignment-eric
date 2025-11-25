# Key Modules and Their Responsibilities

Name : Eric Vaish  
Email : ericvaish@outlook.com

## System Overview

The Healthcare Scheduler is organized into distinct modules, each with specific responsibilities. This modular architecture ensures separation of concerns, testability, and maintainability.

---

## Module Architecture

```
healthcare-scheduler/
├── backend/
│   └── app/
│       ├── api/              # API Layer
│       ├── core/             # Core Configuration
│       ├── models/           # Data Models
│       ├── services/         # Business Logic
│       └── tasks/            # Async Processing
├── frontend/
│   └── src/
│       ├── components/       # UI Components
│       ├── pages/            # Page Views
│       ├── hooks/            # Custom Hooks
│       └── services/         # API Client
└── ml_models/                # Trained Models
```

---

## Backend Modules

### 1. API Module (`app/api/`)

**Responsibility**: HTTP request handling, input validation, response formatting

| Component | Purpose |
|-----------|---------|
| `routes.py` | RESTful endpoint definitions |

**Key Endpoints**:

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/patients` | GET/POST | Patient CRUD operations |
| `/providers` | GET/POST | Provider management |
| `/encounters` | GET/POST | Encounter scheduling |
| `/schedules/generate` | POST | Trigger schedule optimization |
| `/schedules/{date}` | GET | Retrieve daily schedule |
| `/events/cancellation` | POST | Handle cancellations |
| `/events/new-request` | POST | Same-day requests |
| `/events/provider-unavailable` | POST | Provider absence |
| `/analytics/utilization/{date}` | GET | Utilization metrics |
| `/predictions/cancellation/{id}` | GET | ML predictions |

**Request/Response Flow**:

```
Client Request
     │
     ▼
┌─────────────────┐
│  Pydantic       │  ◀── Input validation & serialization
│  Schemas        │
└─────────────────┘
     │
     ▼
┌─────────────────┐
│  Route Handler  │  ◀── Business logic coordination
└─────────────────┘
     │
     ▼
┌─────────────────┐
│  Service Layer  │  ◀── Domain operations
└─────────────────┘
     │
     ▼
┌─────────────────┐
│  Response       │  ◀── JSON serialization
└─────────────────┘
```

---

### 2. Core Module (`app/core/`)

**Responsibility**: Application configuration, database connections, shared utilities

| Component | Purpose |
|-----------|---------|
| `config.py` | Environment-based settings |
| `database.py` | SQLAlchemy engine & session management |

**Configuration Settings**:

```python
class Settings:
    APP_NAME: str                    # Application identifier
    DATABASE_URL: str                # PostgreSQL connection string
    REDIS_URL: str                   # Redis connection string
    OSRM_URL: str                    # Routing engine URL
    MLFLOW_TRACKING_URI: str         # MLflow server URL
    OPTIMIZATION_TIME_LIMIT: int     # OR-Tools solver timeout
    DEBUG: bool                      # Debug mode flag
```

**Database Session Pattern**:

```python
# Dependency injection for request-scoped sessions
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
```

---

### 3. Models Module (`app/models/`)

**Responsibility**: Data model definitions, database schema, relationships

| Model | Purpose | Key Fields |
|-------|---------|------------|
| `Patient` | Care recipients | name, address, coordinates, preferences |
| `Provider` | Healthcare professionals | name, skills, home_location, capacity |
| `EncounterType` | Visit type definitions | name, required_skill, base_duration |
| `ScheduledEncounter` | Individual visits | patient_id, provider_id, date, time, status |
| `TravelCache` | Cached route data | origin, destination, duration, distance |

**Entity Relationships**:

```
┌──────────────┐      ┌──────────────────┐      ┌──────────────┐
│   Patient    │      │ScheduledEncounter│      │   Provider   │
├──────────────┤      ├──────────────────┤      ├──────────────┤
│ id           │◀────▶│ patient_id       │◀────▶│ id           │
│ name         │      │ provider_id      │      │ name         │
│ address      │      │ encounter_type_id│      │ skills[]     │
│ latitude     │      │ scheduled_date   │      │ home_lat     │
│ longitude    │      │ scheduled_time   │      │ home_lng     │
│ preferences  │      │ route_order      │      │ max_daily    │
│ mobility     │      │ duration_mins    │      │ shift_hours  │
│ cancellations│      │ status           │      │ experience   │
└──────────────┘      └──────────────────┘      └──────────────┘
                              │
                              ▼
                      ┌──────────────┐
                      │EncounterType │
                      ├──────────────┤
                      │ id           │
                      │ name         │
                      │ required_skill│
                      │ base_duration │
                      └──────────────┘
```

**Encounter Status Lifecycle**:

```
SCHEDULED ──┬──▶ IN_PROGRESS ──▶ COMPLETED
            │
            ├──▶ CANCELLED
            │
            └──▶ RESCHEDULED ──▶ SCHEDULED
```

---

### 4. Services Module (`app/services/`)

**Responsibility**: Core business logic, external service integration, algorithms

#### 4.1 Optimizer Service (`optimizer.py`)

**Purpose**: Vehicle Routing Problem with Time Windows (VRPTW) solver

**Key Classes**:

| Class | Responsibility |
|-------|----------------|
| `VRPTWOptimizer` | Main optimization engine using OR-Tools |
| `OptimizationInput` | Input data container |
| `OptimizationResult` | Solution container |
| `ProviderRoute` | Single provider's route |

**Optimization Constraints**:

```
┌─────────────────────────────────────────────────────────────┐
│                    VRPTW CONSTRAINTS                         │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  1. CAPACITY: Max 5 encounters per provider per day         │
│     ┌─────────────────────────────────────────────┐         │
│     │  Σ(encounters) ≤ max_daily_encounters       │         │
│     └─────────────────────────────────────────────┘         │
│                                                              │
│  2. SKILL MATCHING: Provider must have required skill       │
│     ┌─────────────────────────────────────────────┐         │
│     │  encounter.required_skill ∈ provider.skills │         │
│     └─────────────────────────────────────────────┘         │
│                                                              │
│  3. TIME WINDOWS: Respect patient preferences               │
│     ┌─────────────────────────────────────────────┐         │
│     │  arrival_time ∈ [tw_start, tw_end]          │         │
│     └─────────────────────────────────────────────┘         │
│                                                              │
│  4. SHIFT HOURS: Provider working hours                     │
│     ┌─────────────────────────────────────────────┐         │
│     │  route_time ∈ [shift_start, shift_end]      │         │
│     └─────────────────────────────────────────────┘         │
│                                                              │
│  OBJECTIVE: Minimize total travel time                      │
│     ┌─────────────────────────────────────────────┐         │
│     │  min Σ(travel_time[i][j])  ∀ routes         │         │
│     └─────────────────────────────────────────────┘         │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

**Local Repair Heuristics**:

- `cheapest_insertion()` - Find optimal position for new encounter
- `two_opt_swap()` - Route improvement via segment reversal
- `improve_route_2opt()` - Iterative local search

---

#### 4.2 Routing Service (`routing.py`)

**Purpose**: Geographic distance and travel time calculations

**Key Class**: `OSRMRoutingService`

| Method | Purpose | Fallback |
|--------|---------|----------|
| `get_route()` | Single origin-destination route | Haversine |
| `get_distance_matrix()` | All-pairs travel times | Haversine matrix |
| `get_route_sync()` | Synchronous route calculation | Haversine |

**Distance Matrix Generation**:

```
        P1    P2    P3    P4    Depot
  ┌─────┬─────┬─────┬─────┬─────┬─────┐
P1│  0  │ 12  │  8  │ 15  │ 20  │  5  │  (minutes)
  ├─────┼─────┼─────┼─────┼─────┼─────┤
P2│ 12  │  0  │ 10  │  7  │ 18  │  8  │
  ├─────┼─────┼─────┼─────┼─────┼─────┤
P3│  8  │ 10  │  0  │ 12  │ 14  │  6  │
  ├─────┼─────┼─────┼─────┼─────┼─────┤
P4│ 15  │  7  │ 12  │  0  │  9  │ 11  │
  ├─────┼─────┼─────┼─────┼─────┼─────┤
D │  5  │  8  │  6  │ 11  │  9  │  0  │
  └─────┴─────┴─────┴─────┴─────┴─────┘
```

---

#### 4.3 ML Predictor Service (`ml_predictor.py`)

**Purpose**: Machine learning predictions for scheduling optimization

**Prediction Models**:

| Model | Algorithm | Target | Features |
|-------|-----------|--------|----------|
| `CancellationPredictor` | XGBoost/RandomForest | Binary: will cancel? | age, history, mobility, day, time |
| `DurationEstimator` | RandomForest | Minutes | encounter_type, mobility, experience |

**Cancellation Prediction Features**:

```python
features = [
    'patient_age',           # Higher age → slightly higher risk
    'days_since_surgery',    # Recent surgery → higher risk
    'previous_cancellations',# History predicts behavior
    'day_of_week',           # Monday/Friday higher risk
    'hour_of_day',           # Early morning higher risk
    'encounter_type_id',     # Some types cancelled more
    'visit_number',          # First visits higher risk
    'mobility_score'         # Low mobility → higher risk
]
```

**Risk Level Classification**:

```
Probability    Risk Level    Action
───────────────────────────────────────
< 0.2          LOW           Normal scheduling
0.2 - 0.5      MEDIUM        Consider overbooking
> 0.5          HIGH          Confirm day before
```

---

### 5. Tasks Module (`app/tasks/`)

**Responsibility**: Asynchronous background processing

| Component | Purpose |
|-----------|---------|
| `celery_app.py` | Celery configuration |
| `scheduling_tasks.py` | Async task definitions |

**Task Definitions**:

| Task | Trigger | Description |
|------|---------|-------------|
| `optimize_daily_schedule` | API call / Scheduled | Full VRPTW optimization |
| `handle_cancellation` | Event webhook | Process cancellation, reorder routes |
| `handle_new_request` | Event webhook | Cheapest insertion for same-day requests |
| `handle_provider_unavailable` | Event webhook | Reassign encounters, re-optimize |

**Task Flow**:

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│   FastAPI   │────▶│    Redis    │────▶│   Celery    │
│   Handler   │     │   Queue     │     │   Worker    │
└─────────────┘     └─────────────┘     └─────────────┘
       │                                       │
       │  task_id                             │
       │◀──────────────────────────────────────│
       │                                       │
       │                                       ▼
       │                              ┌─────────────┐
       │                              │  Database   │
       │                              │  Updates    │
       │                              └─────────────┘
       │                                       │
       │  Redis Pub/Sub                        │
       │◀══════════════════════════════════════│
       │     Completion Event                  │
```

---

## Frontend Modules

### 1. Pages (`src/pages/`)

| Page | Purpose |
|------|---------|
| `PatientsPage.jsx` | Patient list and management |
| `ProvidersPage.jsx` | Provider list and management |

### 2. Services (`src/services/`)

| Service | Purpose |
|---------|---------|
| `api.js` | Axios-based API client |

**API Client Methods**:

```javascript
// Patient operations
getPatients()
createPatient(data)
getPatient(id)

// Provider operations
getProviders()
createProvider(data)
getProviderRoute(id, date)

// Scheduling operations
generateSchedule(date, providerIds)
getSchedule(date)

// Event handling
reportCancellation(encounterId)
submitNewRequest(patientId, typeId, date)
reportProviderUnavailable(providerId, date)

// Analytics
getUtilization(date)
getCancellationPrediction(encounterId)
```

---

## Module Dependencies

```
┌────────────────────────────────────────────────────────────────┐
│                                                                │
│    ┌──────────┐                                                │
│    │   API    │                                                │
│    │  Routes  │                                                │
│    └────┬─────┘                                                │
│         │                                                      │
│    ┌────┴────┬────────────┬────────────┐                       │
│    │         │            │            │                       │
│    ▼         ▼            ▼            ▼                       │
│ ┌──────┐ ┌──────┐    ┌─────────┐  ┌─────────┐                  │
│ │Models│ │ Core │    │ Services│  │  Tasks  │                  │
│ └──┬───┘ └──┬───┘    └────┬────┘  └────┬────┘                  │
│    │        │             │            │                       │
│    │        │        ┌────┴────┐       │                       │
│    │        │        │         │       │                       │
│    │        │        ▼         ▼       │                       │
│    │        │    ┌───────┐ ┌───────┐   │                       │
│    │        │    │Optimizer│ML Pred│   │                       │
│    │        │    └───────┘ └───────┘   │                       │
│    │        │        │         │       │                       │
│    └────────┴────────┴─────────┴───────┘                       │
│                      │                                         │
│              ┌───────┴───────┐                                 │
│              │               │                                 │
│              ▼               ▼                                 │
│         ┌─────────┐    ┌─────────┐                             │
│         │PostgreSQL│   │  Redis  │                             │
│         └─────────┘    └─────────┘                             │
│                                                                │
└────────────────────────────────────────────────────────────────┘
```

---

## Testing Strategy

| Module | Test Type | Focus Areas |
|--------|-----------|-------------|
| API | Integration | Request/response, validation |
| Models | Unit | Relationships, constraints |
| Optimizer | Unit + Benchmark | Constraint satisfaction, performance |
| ML Predictor | Unit + Validation | Accuracy, feature importance |
| Tasks | Integration | Queue processing, event handling |

