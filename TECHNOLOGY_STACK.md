# Technology Stack Recommendations

Name : Eric Vaish  
Email : ericvaish@outlook.com

## Overview

This document outlines the technology stack for each module of the Healthcare Scheduling System, with rationale for each choice and alternatives considered.

---

## Stack Summary

```
┌─────────────────────────────────────────────────────────────────────┐
│                         PRESENTATION LAYER                          │
├─────────────────────────────────────────────────────────────────────┤
│  React 18  │  Vite  │  TailwindCSS  │  React Query  │  Chart.js    │
└─────────────────────────────────────────────────────────────────────┘
                                  │
                                  ▼
┌─────────────────────────────────────────────────────────────────────┐
│                           API LAYER                                 │
├─────────────────────────────────────────────────────────────────────┤
│  FastAPI  │  Pydantic  │  Uvicorn  │  Python 3.11+                  │
└─────────────────────────────────────────────────────────────────────┘
                                  │
                                  ▼
┌─────────────────────────────────────────────────────────────────────┐
│                        SERVICE LAYER                                │
├─────────────────────────────────────────────────────────────────────┤
│  OR-Tools  │  Scikit-learn  │  XGBoost  │  Pandas  │  NumPy        │
└─────────────────────────────────────────────────────────────────────┘
                                  │
                                  ▼
┌─────────────────────────────────────────────────────────────────────┐
│                      ASYNC / MESSAGING                              │
├─────────────────────────────────────────────────────────────────────┤
│  Celery  │  Redis  │  Redis Pub/Sub                                 │
└─────────────────────────────────────────────────────────────────────┘
                                  │
                                  ▼
┌─────────────────────────────────────────────────────────────────────┐
│                         DATA LAYER                                  │
├─────────────────────────────────────────────────────────────────────┤
│  PostgreSQL  │  SQLAlchemy  │  Alembic  │  Redis Cache             │
└─────────────────────────────────────────────────────────────────────┘
                                  │
                                  ▼
┌─────────────────────────────────────────────────────────────────────┐
│                     ML / OPERATIONS                                 │
├─────────────────────────────────────────────────────────────────────┤
│  MLflow  │  OSRM  │  Docker  │  Docker Compose                     │
└─────────────────────────────────────────────────────────────────────┘
```

---

## Detailed Stack by Module

### 1. Frontend / Presentation Layer

| Technology | Version | Purpose | Rationale |
|------------|---------|---------|-----------|
| **React** | 18.x | UI Framework | Component-based, large ecosystem, team familiarity |
| **Vite** | 5.x | Build Tool | Fast HMR, modern ES modules, quick dev startup |
| **TailwindCSS** | 3.x | Styling | Utility-first, rapid prototyping, consistent design |
| **React Query** | 5.x | Server State | Caching, automatic refetching, optimistic updates |
| **Axios** | 1.x | HTTP Client | Interceptors, request cancellation, widespread use |
| **Chart.js** | 4.x | Visualization | Lightweight, responsive charts for analytics |
| **React Router** | 6.x | Routing | Declarative routing, nested routes |

**Alternatives Considered**:

| Alternative | Why Not Chosen |
|-------------|----------------|
| Vue.js | Less team experience, smaller job market |
| Next.js | SSR not required for internal dashboard |
| Webpack | Slower than Vite for development |
| Material UI | Heavier, less customizable than Tailwind |

---

### 2. API Layer

| Technology | Version | Purpose | Rationale |
|------------|---------|---------|-----------|
| **FastAPI** | 0.109+ | Web Framework | Async support, auto docs, Pydantic integration |
| **Pydantic** | 2.x | Validation | Type hints, JSON serialization, FastAPI native |
| **Uvicorn** | 0.27+ | ASGI Server | High performance, async native |
| **Python** | 3.11+ | Language | Type hints, async/await, scientific ecosystem |
| **python-multipart** | - | File Uploads | Form data handling |
| **httpx** | 0.26+ | HTTP Client | Async support, connection pooling |

**Why FastAPI over alternatives**:

```
┌─────────────────────────────────────────────────────────────────────┐
│                    FRAMEWORK COMPARISON                             │
├──────────────┬──────────────┬──────────────┬───────────────────────┤
│   Feature    │   FastAPI    │    Flask     │       Django          │
├──────────────┼──────────────┼──────────────┼───────────────────────┤
│ Async Native │      ✅      │      ❌      │   Partial (4.x)       │
│ Auto OpenAPI │      ✅      │  Manual/Ext  │   Manual/Ext          │
│ Type Hints   │   Required   │   Optional   │   Optional            │
│ Performance  │     High     │    Medium    │   Medium              │
│ Learning     │     Low      │     Low      │   Medium-High         │
│ Validation   │   Built-in   │   External   │   Built-in            │
│ ML Integration│    Easy     │    Easy      │   Moderate            │
└──────────────┴──────────────┴──────────────┴───────────────────────┘
```

---

### 3. Optimization Engine

| Technology | Version | Purpose | Rationale |
|------------|---------|---------|-----------|
| **Google OR-Tools** | 9.8+ | VRPTW Solver | Industry standard, constraint programming, free |
| **NumPy** | 1.26+ | Numerical Computing | Matrix operations, fast arrays |
| **SciPy** | 1.12+ | Scientific Computing | Optimization algorithms backup |

**OR-Tools VRPTW Features Used**:

```python
# Solver Configuration
from ortools.constraint_solver import routing_enums_pb2, pywrapcp

# Features utilized:
- RoutingIndexManager        # Multi-depot vehicle routing
- RoutingModel               # Constraint model builder
- AddDimension              # Time windows, capacity
- SetAllowedVehiclesForIndex # Skill matching
- AddDisjunction            # Optional visits (penalties)
- FirstSolutionStrategy      # PATH_CHEAPEST_ARC
- LocalSearchMetaheuristic   # GUIDED_LOCAL_SEARCH
```

**Alternatives Considered**:

| Alternative | Why Not Chosen |
|-------------|----------------|
| Gurobi | Commercial license required ($$$) |
| CPLEX | Commercial license, complex setup |
| OptaPlanner | Java-based, harder Python integration |
| Custom Heuristics | Less robust, more development time |

---

### 4. Machine Learning

| Technology | Version | Purpose | Rationale |
|------------|---------|---------|-----------|
| **Scikit-learn** | 1.4+ | ML Framework | Comprehensive, well-documented, production-ready |
| **XGBoost** | 2.0+ | Gradient Boosting | State-of-art for tabular data, interpretable |
| **Pandas** | 2.1+ | Data Manipulation | DataFrame operations, data preparation |
| **MLflow** | 2.10+ | Experiment Tracking | Model versioning, deployment, open source |
| **Joblib** | 1.3+ | Model Serialization | Efficient for sklearn models |

**Model Selection Rationale**:

```
┌─────────────────────────────────────────────────────────────────────┐
│                    MODEL COMPARISON                                 │
├──────────────────┬─────────────────┬────────────────────────────────┤
│    Task          │    Model        │    Why                         │
├──────────────────┼─────────────────┼────────────────────────────────┤
│ Cancellation     │ XGBoost         │ Best tabular performance,      │
│ Prediction       │ Classifier      │ handles imbalanced data        │
├──────────────────┼─────────────────┼────────────────────────────────┤
│ Duration         │ Random Forest   │ Robust to outliers,            │
│ Estimation       │ Regressor       │ feature importance             │
├──────────────────┼─────────────────┼────────────────────────────────┤
│ (Future)         │ Prophet/ARIMA   │ Time series forecasting        │
│ Demand Forecast  │                 │ for capacity planning          │
└──────────────────┴─────────────────┴────────────────────────────────┘
```

**Alternatives Considered**:

| Alternative | Why Not Chosen |
|-------------|----------------|
| TensorFlow/Keras | Overkill for tabular data, larger footprint |
| PyTorch | Same as above, unnecessary complexity |
| LightGBM | XGBoost more widely deployed, similar performance |
| AutoML (H2O) | Less control, harder to explain |

---

### 5. Routing / Geospatial

| Technology | Version | Purpose | Rationale |
|------------|---------|---------|-----------|
| **OSRM** | Latest | Route Calculation | Self-hosted, no API costs, OpenStreetMap |
| **Haversine** | Custom | Fallback Distance | Simple great-circle distance when OSRM unavailable |

**OSRM vs Alternatives**:

```
┌─────────────────────────────────────────────────────────────────────┐
│                   ROUTING SERVICE COMPARISON                        │
├──────────────┬──────────────┬──────────────┬───────────────────────┤
│   Service    │     Cost     │   Accuracy   │    Self-Hosted        │
├──────────────┼──────────────┼──────────────┼───────────────────────┤
│ OSRM         │    Free      │    High      │       ✅              │
│ Google Maps  │  $5/1000 req │   Highest    │       ❌              │
│ HERE         │  $4/1000 req │    High      │       ❌              │
│ OpenRouteS.  │    Free*     │    High      │       ✅              │
│ GraphHopper  │    Free*     │    High      │       ✅              │
└──────────────┴──────────────┴──────────────┴───────────────────────┘
* Free tier available, paid for production scale
```

---

### 6. Database Layer

| Technology | Version | Purpose | Rationale |
|------------|---------|---------|-----------|
| **PostgreSQL** | 15+ | Primary Database | ACID, JSON support, arrays, PostGIS ready |
| **SQLAlchemy** | 2.0+ | ORM | Mature, flexible, type hints support |
| **Alembic** | 1.13+ | Migrations | SQLAlchemy native, version control |
| **Redis** | 7.x | Cache / Queue | Fast, Pub/Sub, Celery broker |

**PostgreSQL Features Used**:

```sql
-- Array columns for provider skills
skills TEXT[] NOT NULL DEFAULT '{}'

-- Check if provider has skill
WHERE skills @> ARRAY['PT']

-- JSON for flexible metadata
metadata JSONB DEFAULT '{}'

-- Efficient date-based queries
INDEX idx_encounters_date ON scheduled_encounters(scheduled_date)
```

**Why PostgreSQL over alternatives**:

| Alternative | Why Not Chosen |
|-------------|----------------|
| MySQL | Less feature-rich (arrays, JSON), stricter typing |
| MongoDB | Not ideal for relational scheduling data |
| SQLite | Not suitable for concurrent production workloads |

---

### 7. Async Processing

| Technology | Version | Purpose | Rationale |
|------------|---------|---------|-----------|
| **Celery** | 5.3+ | Task Queue | Mature, reliable, Python native |
| **Redis** | 7.x | Message Broker | Fast, simple, also used for caching |
| **Celery Beat** | 5.3+ | Scheduler | Periodic task scheduling |

**Task Architecture**:

```
┌─────────────────────────────────────────────────────────────────────┐
│                      CELERY CONFIGURATION                           │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│  Broker:     redis://redis:6379/0                                   │
│  Backend:    redis://redis:6379/1                                   │
│  Concurrency: 2 workers (configurable)                              │
│                                                                     │
│  Task Routing:                                                      │
│  ┌────────────────────────────────────────────────────────────┐    │
│  │  optimization.*  →  optimization-queue (heavy, long)       │    │
│  │  events.*        →  events-queue (light, fast)             │    │
│  │  default         →  celery (catch-all)                     │    │
│  └────────────────────────────────────────────────────────────┘    │
│                                                                     │
│  Retry Policy:                                                      │
│  ┌────────────────────────────────────────────────────────────┐    │
│  │  max_retries: 3                                            │    │
│  │  retry_backoff: exponential                                │    │
│  │  retry_jitter: true                                        │    │
│  └────────────────────────────────────────────────────────────┘    │
│                                                                     │
└─────────────────────────────────────────────────────────────────────┘
```

---

### 8. DevOps / Infrastructure

| Technology | Version | Purpose | Rationale |
|------------|---------|---------|-----------|
| **Docker** | 24+ | Containerization | Consistent environments, easy deployment |
| **Docker Compose** | 2.x | Local Orchestration | Multi-container dev setup |
| **GitHub Actions** | - | CI/CD | Native GitHub integration |
| **Pytest** | 8.x | Testing | Fixtures, parametrize, coverage |

**Container Configuration**:

```yaml
# Production-ready container setup
services:
  backend:
    build: ./backend
    replicas: 2  # Horizontal scaling
    resources:
      limits:
        cpus: '1'
        memory: 1G
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
      interval: 30s
      timeout: 10s
      retries: 3

  celery-worker:
    build: ./backend
    command: celery -A app.tasks.celery_app worker
    replicas: 2
    resources:
      limits:
        cpus: '2'  # Optimization is CPU-intensive
        memory: 2G
```

---

## Production Deployment Recommendations

### Cloud Platform Options

```
┌─────────────────────────────────────────────────────────────────────┐
│                    DEPLOYMENT OPTIONS                               │
├──────────────┬─────────────────────────────────────────────────────┤
│   Option     │   Components                                        │
├──────────────┼─────────────────────────────────────────────────────┤
│              │   • Azure App Service (API)                         │
│   Azure      │   • Azure Database for PostgreSQL                   │
│   (Preferred)│   • Azure Cache for Redis                           │
│              │   • Azure Container Instances (Workers)              │
│              │   • Azure Blob Storage (ML models)                  │
├──────────────┼─────────────────────────────────────────────────────┤
│              │   • AWS ECS/Fargate (Containers)                    │
│   AWS        │   • Amazon RDS (PostgreSQL)                         │
│              │   • ElastiCache (Redis)                             │
│              │   • S3 (ML models)                                  │
├──────────────┼─────────────────────────────────────────────────────┤
│              │   • Cloud Run (API)                                 │
│   GCP        │   • Cloud SQL (PostgreSQL)                          │
│              │   • Memorystore (Redis)                             │
│              │   • GCS (ML models)                                 │
├──────────────┼─────────────────────────────────────────────────────┤
│              │   • Kubernetes cluster                              │
│   On-Prem    │   • Self-managed PostgreSQL                         │
│              │   • Self-managed Redis                              │
│              │   • MLflow server                                   │
└──────────────┴─────────────────────────────────────────────────────┘
```

---

## Version Compatibility Matrix

```
┌─────────────────────────────────────────────────────────────────────┐
│                    VERSION MATRIX                                   │
├──────────────┬──────────────┬───────────────────────────────────────┤
│   Package    │   Version    │   Python Compatibility                │
├──────────────┼──────────────┼───────────────────────────────────────┤
│ Python       │ 3.11+        │ -                                     │
│ FastAPI      │ 0.109+       │ 3.8+                                  │
│ SQLAlchemy   │ 2.0+         │ 3.7+                                  │
│ OR-Tools     │ 9.8+         │ 3.8+                                  │
│ XGBoost      │ 2.0+         │ 3.8+                                  │
│ Scikit-learn │ 1.4+         │ 3.9+                                  │
│ Celery       │ 5.3+         │ 3.8+                                  │
│ Redis        │ 7.x          │ N/A (server)                          │
│ PostgreSQL   │ 15+          │ N/A (server)                          │
└──────────────┴──────────────┴───────────────────────────────────────┘
```

---

## Security Considerations

| Layer | Technology | Security Measure |
|-------|------------|------------------|
| Transport | TLS 1.3 | All API traffic encrypted |
| API | FastAPI + JWT | Token-based authentication |
| Database | PostgreSQL | Connection pooling, prepared statements |
| Secrets | Environment Variables | No hardcoded credentials |
| Containers | Docker | Non-root user, minimal base images |
| PHI | Encryption | At-rest encryption for patient data |

