# High-Level Architecture

Name : Eric Vaish  
Email : ericvaish@outlook.com


## Post-Surgery Home Care Scheduling System

This document describes the end-to-end solution architecture for optimizing provider scheduling and routing for multiple patient visits using advanced algorithms.

---

## Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────────────────────┐
│                                   CLIENT LAYER                                       │
├─────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                      │
│   ┌──────────────────┐    ┌──────────────────┐    ┌──────────────────┐              │
│   │   Web Dashboard  │    │  Provider Mobile │    │  Admin Console   │              │
│   │   (React + Vite) │    │       App        │    │                  │              │
│   └────────┬─────────┘    └────────┬─────────┘    └────────┬─────────┘              │
│            │                       │                       │                         │
│            └───────────────────────┼───────────────────────┘                         │
│                                    │                                                 │
│                            REST API / WebSocket                                      │
│                                    ▼                                                 │
└─────────────────────────────────────────────────────────────────────────────────────┘
                                     │
                                     │ HTTPS
                                     ▼
┌─────────────────────────────────────────────────────────────────────────────────────┐
│                                   API GATEWAY                                        │
├─────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                      │
│   ┌────────────────────────────────────────────────────────────────────────────┐    │
│   │                         FastAPI Application                                 │    │
│   │                              (Port 8000)                                    │    │
│   │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐        │    │
│   │  │  Patients   │  │  Providers  │  │  Scheduling │  │   Events    │        │    │
│   │  │  Endpoints  │  │  Endpoints  │  │  Endpoints  │  │  Endpoints  │        │    │
│   │  └─────────────┘  └─────────────┘  └─────────────┘  └─────────────┘        │    │
│   │  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────────────┐         │    │
│   │  │  Analytics  │  │ Predictions │  │       Health Checks         │         │    │
│   │  │  Endpoints  │  │  Endpoints  │  │                             │         │    │
│   │  └─────────────┘  └─────────────┘  └─────────────────────────────┘         │    │
│   └────────────────────────────────────────────────────────────────────────────┘    │
│                                                                                      │
└─────────────────────────────────────────────────────────────────────────────────────┘
                                     │
                    ┌────────────────┼────────────────┐
                    │                │                │
                    ▼                ▼                ▼
┌─────────────────────────────────────────────────────────────────────────────────────┐
│                              SERVICE LAYER                                           │
├─────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                      │
│   ┌──────────────────────────┐    ┌──────────────────────────┐                      │
│   │    VRPTW Optimizer       │    │    ML Prediction         │                      │
│   │    (OR-Tools)            │    │    Service               │                      │
│   │                          │    │                          │                      │
│   │  • Capacity Constraints  │    │  • Cancellation Pred.    │                      │
│   │  • Time Windows          │    │  • Duration Estimation   │                      │
│   │  • Skill Matching        │    │  • Demand Forecasting    │                      │
│   │  • Route Optimization    │    │                          │                      │
│   └──────────────────────────┘    └──────────────────────────┘                      │
│                                                                                      │
│   ┌──────────────────────────┐    ┌──────────────────────────┐                      │
│   │    Routing Service       │    │    Event Handler         │                      │
│   │    (OSRM)                │    │    (Real-time)           │                      │
│   │                          │    │                          │                      │
│   │  • Distance Matrix       │    │  • Cancellations         │                      │
│   │  • Travel Times          │    │  • New Requests          │                      │
│   │  • Route Geometry        │    │  • Provider Changes      │                      │
│   │  • Haversine Fallback    │    │  • Local Repair          │                      │
│   └──────────────────────────┘    └──────────────────────────┘                      │
│                                                                                      │
└─────────────────────────────────────────────────────────────────────────────────────┘
                                     │
                    ┌────────────────┼────────────────┐
                    │                │                │
                    ▼                ▼                ▼
┌─────────────────────────────────────────────────────────────────────────────────────┐
│                         ASYNC PROCESSING LAYER                                       │
├─────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                      │
│   ┌───────────────────┐  ┌───────────────────┐  ┌───────────────────┐               │
│   │   Celery Worker   │  │   Celery Beat     │  │   Redis           │               │
│   │                   │  │   (Scheduler)     │  │   (Message Broker)│               │
│   │ • Schedule Optim. │  │                   │  │                   │               │
│   │ • Cancellation    │  │ • Daily Schedule  │  │ • Task Queue      │               │
│   │ • New Requests    │  │ • Cache Refresh   │  │ • Pub/Sub Events  │               │
│   │ • Re-optimization │  │ • Model Retrain   │  │ • Session Cache   │               │
│   └───────────────────┘  └───────────────────┘  └───────────────────┘               │
│                                                                                      │
└─────────────────────────────────────────────────────────────────────────────────────┘
                                     │
                    ┌────────────────┼────────────────┐
                    │                │                │
                    ▼                ▼                ▼
┌─────────────────────────────────────────────────────────────────────────────────────┐
│                              DATA LAYER                                              │
├─────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                      │
│   ┌───────────────────┐  ┌───────────────────┐  ┌───────────────────┐               │
│   │   PostgreSQL      │  │   MLflow          │  │   OSRM Engine     │               │
│   │                   │  │   (Model Registry)│  │                   │               │
│   │ • Patients        │  │                   │  │ • OSM Data        │               │
│   │ • Providers       │  │ • Experiments     │  │ • Route Index     │               │
│   │ • Encounters      │  │ • Model Versions  │  │ • Distance Matrix │               │
│   │ • Encounter Types │  │ • Artifacts       │  │                   │               │
│   │ • Travel Cache    │  │ • Metrics         │  │                   │               │
│   └───────────────────┘  └───────────────────┘  └───────────────────┘               │
│                                                                                      │
└─────────────────────────────────────────────────────────────────────────────────────┘
```

---

## Data Flow Diagrams

### 1. Schedule Generation Flow

```
┌──────────┐      ┌──────────┐      ┌──────────┐      ┌──────────┐      ┌──────────┐
│  Client  │─────▶│   API    │─────▶│  Celery  │─────▶│ Optimizer│─────▶│ Database │
│          │      │          │      │  Task    │      │ (OR-Tools)│     │          │
└──────────┘      └──────────┘      └──────────┘      └──────────┘      └──────────┘
     │                 │                  │                 │                 │
     │ POST /generate  │                  │                 │                 │
     │────────────────▶│                  │                 │                 │
     │                 │ Queue Task       │                 │                 │
     │                 │─────────────────▶│                 │                 │
     │  Task ID        │                  │                 │                 │
     │◀────────────────│                  │                 │                 │
     │                 │                  │ Fetch Data      │                 │
     │                 │                  │────────────────────────────────▶│
     │                 │                  │                 │   Patients,    │
     │                 │                  │◀────────────────────────────────│
     │                 │                  │                 │   Providers    │
     │                 │                  │ Get Matrix      │                 │
     │                 │                  │────────────────▶│                 │
     │                 │                  │◀────────────────│                 │
     │                 │                  │    Distances    │                 │
     │                 │                  │                 │                 │
     │                 │                  │    Optimize     │                 │
     │                 │                  │────────────────▶│                 │
     │                 │                  │◀────────────────│                 │
     │                 │                  │     Routes      │                 │
     │                 │                  │                 │                 │
     │                 │                  │ Save Assignments│                 │
     │                 │                  │────────────────────────────────▶│
     │                 │                  │                 │                 │
     │                 │  Redis Pub/Sub   │                 │                 │
     │◀═══════════════════════════════════│                 │                 │
     │     Schedule Ready Event           │                 │                 │
```

### 2. Real-Time Event Flow (Cancellation)

```
┌──────────┐      ┌──────────┐      ┌──────────┐      ┌──────────┐      ┌──────────┐
│  Client  │─────▶│   API    │─────▶│  Celery  │─────▶│  Redis   │─────▶│ Affected │
│          │      │  Events  │      │  Worker  │      │  Pub/Sub │      │ Clients  │
└──────────┘      └──────────┘      └──────────┘      └──────────┘      └──────────┘
     │                 │                  │                 │                 │
     │ POST /cancel    │                  │                 │                 │
     │────────────────▶│                  │                 │                 │
     │                 │ handle_cancel    │                 │                 │
     │                 │─────────────────▶│                 │                 │
     │                 │                  │                 │                 │
     │                 │                  │ Update Status   │                 │
     │                 │                  │───────┐         │                 │
     │                 │                  │       │         │                 │
     │                 │                  │◀──────┘         │                 │
     │                 │                  │                 │                 │
     │                 │                  │ Reorder Route   │                 │
     │                 │                  │───────┐         │                 │
     │                 │                  │       │         │                 │
     │                 │                  │◀──────┘         │                 │
     │                 │                  │                 │                 │
     │                 │                  │ Publish Event   │                 │
     │                 │                  │────────────────▶│                 │
     │                 │                  │                 │ Broadcast       │
     │                 │                  │                 │────────────────▶│
     │                 │                  │                 │ Route Updated   │
```

---

## Integration Points

### External Systems

| System | Integration Method | Purpose |
|--------|-------------------|---------|
| **EHR/EMR** | REST API / HL7 FHIR | Patient demographics, care plans |
| **GPS/Mapping** | OSRM (Self-hosted) | Route calculation, travel times |
| **Notification** | Email/SMS Gateway | Provider alerts, patient reminders |
| **Analytics** | MLflow + Dashboard | Model tracking, KPI monitoring |

### Internal Integration

| Component | Protocol | Description |
|-----------|----------|-------------|
| API ↔ Database | SQLAlchemy | ORM-based data access |
| API ↔ Celery | Redis Queue | Async task dispatch |
| Celery ↔ Clients | Redis Pub/Sub | Real-time notifications |
| API ↔ OSRM | HTTP REST | Distance matrix queries |
| ML ↔ MLflow | HTTP REST | Model versioning |

---

## Deployment Architecture

### Container Orchestration

```
┌─────────────────────────────────────────────────────────────────┐
│                     Docker Compose / Kubernetes                  │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐              │
│  │  Frontend   │  │   Backend   │  │   Worker    │              │
│  │  Container  │  │  Container  │  │  Container  │              │
│  │  (React)    │  │  (FastAPI)  │  │  (Celery)   │              │
│  │  Port 3000  │  │  Port 8000  │  │             │              │
│  └─────────────┘  └─────────────┘  └─────────────┘              │
│                                                                  │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐              │
│  │  PostgreSQL │  │    Redis    │  │   MLflow    │              │
│  │  Container  │  │  Container  │  │  Container  │              │
│  │  Port 5432  │  │  Port 6379  │  │  Port 5001  │              │
│  └─────────────┘  └─────────────┘  └─────────────┘              │
│                                                                  │
│  ┌─────────────┐                                                 │
│  │    OSRM     │  (Optional - for production routing)           │
│  │  Container  │                                                 │
│  │  Port 5000  │                                                 │
│  └─────────────┘                                                 │
│                                                                  │
│  ───────────────────── Volumes ─────────────────────            │
│  │ postgres_data │ redis_data │ mlflow_data │ osrm_data │       │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

---

## Security Architecture

### Authentication & Authorization

```
┌──────────────┐      ┌──────────────┐      ┌──────────────┐
│   Client     │      │   API        │      │   Database   │
│              │      │   Gateway    │      │              │
└──────────────┘      └──────────────┘      └──────────────┘
       │                     │                     │
       │  JWT Token          │                     │
       │────────────────────▶│                     │
       │                     │  Validate Token     │
       │                     │───────┐             │
       │                     │       │             │
       │                     │◀──────┘             │
       │                     │                     │
       │                     │  Check Permissions  │
       │                     │───────┐             │
       │                     │       │             │
       │                     │◀──────┘             │
       │                     │                     │
       │                     │  Query (RLS)        │
       │                     │────────────────────▶│
```

### Data Protection Layers

1. **Transport**: TLS 1.3 for all API communications
2. **Application**: JWT tokens with role-based access
3. **Database**: Row-Level Security (RLS) policies
4. **PHI Handling**: Encryption at rest, audit logging

---

## Scalability Considerations

### Horizontal Scaling Points

| Component | Scaling Strategy | Trigger |
|-----------|-----------------|---------|
| API Server | Load balancer + replicas | Request throughput |
| Celery Workers | Add worker instances | Task queue depth |
| PostgreSQL | Read replicas | Query load |
| Redis | Redis Cluster | Cache size |
| OSRM | Regional instances | Geographic coverage |

### Performance Targets

| Metric | Target | Current |
|--------|--------|---------|
| API Response Time (p95) | < 200ms | ~150ms |
| Schedule Generation | < 30s | ~15s |
| Real-time Event Processing | < 5s | ~2s |
| Concurrent Users | 1000+ | Tested 500 |

