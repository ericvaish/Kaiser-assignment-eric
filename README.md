# Healthcare Scheduler - Technical Documentation

Name : Eric Vaish  
Email : ericvaish@outlook.com

## Post-Surgery Home Care Scheduling Solution

A comprehensive system for optimizing provider scheduling and routing for home healthcare visits using advanced algorithms and machine learning.

### Demo

![Healthcare Scheduler Demo](./demo.png)

---

## Table of Contents

| Document | Description |
|----------|-------------|
| [**ARCHITECTURE.md**](./ARCHITECTURE.md) | High-level architecture diagram, components, data flow, and integration points |
| [**MODULES.md**](./MODULES.md) | Key modules and their responsibilities |
| [**TECHNOLOGY_STACK.md**](./TECHNOLOGY_STACK.md) | Technology stack recommendations for each module |
| [**REAL_TIME_EVENTS.md**](./REAL_TIME_EVENTS.md) | Approach for handling real-time events |

---

## Executive Summary

### Problem Statement

A U.S.-based healthcare provider offers post-surgery care at home services. Current challenges include:
- Inefficient scheduling leading to high travel time for providers
- Unpredictable cancellations affecting daily operations
- Ad-hoc rescheduling causing suboptimal resource utilization
- Lack of standardized care protocols

### Solution Overview

This solution provides an **end-to-end architecture** that optimizes provider scheduling and routing using:

```
┌─────────────────────────────────────────────────────────────────────┐
│                    OPTIMIZATION ENGINE                              │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│   ┌─────────────────┐    ┌─────────────────┐    ┌────────────────┐ │
│   │   OR-Tools      │    │   ML Models     │    │    OSRM        │ │
│   │   VRPTW Solver  │ +  │   Predictions   │ +  │   Routing      │ │
│   └─────────────────┘    └─────────────────┘    └────────────────┘ │
│                                                                     │
│   ═══════════════════════════════════════════════════════════════  │
│                                                                     │
│   CONSTRAINTS HANDLED:                                              │
│   ✓ Max 5 encounters per provider per day                          │
│   ✓ Skill-based matching (PT, RN, ST, OT)                          │
│   ✓ Variable encounter durations                                    │
│   ✓ Patient time window preferences                                 │
│   ✓ Provider working hours                                          │
│                                                                     │
│   OBJECTIVE: Minimize total travel time                             │
│                                                                     │
└─────────────────────────────────────────────────────────────────────┘
```

---

## Key Entities

| Entity | Description | Key Attributes |
|--------|-------------|----------------|
| **Patient** | Individual receiving post-surgery care at home | Location, preferences, medical history |
| **Provider** | Healthcare professional visiting patients | Skills (PT, RN, ST, OT), capacity, location |
| **Encounter** | Each interaction between patient and provider | Type, duration, scheduled time |

---

## Architecture Highlights

### Component Overview

```
┌──────────────────────────────────────────────────────────────────┐
│                                                                   │
│   FRONTEND          API              SERVICES         DATA       │
│   ─────────────────────────────────────────────────────────────  │
│                                                                   │
│   ┌─────────┐      ┌─────────┐      ┌─────────┐    ┌─────────┐  │
│   │ React   │─────▶│ FastAPI │─────▶│Optimizer│───▶│Postgres │  │
│   │ Dashboard│     │         │      │(OR-Tools)│    │         │  │
│   └─────────┘      │         │      └─────────┘    └─────────┘  │
│                    │         │      ┌─────────┐    ┌─────────┐  │
│   ┌─────────┐      │         │─────▶│   ML    │───▶│ MLflow  │  │
│   │Provider │─────▶│         │      │Predictor│    │         │  │
│   │  App    │      │         │      └─────────┘    └─────────┘  │
│   └─────────┘      │         │      ┌─────────┐    ┌─────────┐  │
│                    │         │─────▶│ Routing │───▶│  OSRM   │  │
│                    │         │      │ (OSRM)  │    │         │  │
│                    └─────────┘      └─────────┘    └─────────┘  │
│                         │                                        │
│                         ▼                                        │
│                    ┌─────────┐      ┌─────────┐                  │
│                    │ Celery  │◀────▶│  Redis  │                  │
│                    │ Workers │      │         │                  │
│                    └─────────┘      └─────────┘                  │
│                                                                   │
└──────────────────────────────────────────────────────────────────┘
```

### Key Design Decisions

1. **OR-Tools VRPTW**: Industry-standard solver for vehicle routing problems
2. **Self-hosted OSRM**: No paid API dependencies, uses OpenStreetMap
3. **Celery + Redis**: Async processing for long-running optimizations
4. **MLflow**: Open-source model tracking and versioning
5. **FastAPI**: Modern async Python framework with auto-documentation

---

## Real-Time Event Handling

The system handles dynamic events through a combination of:

| Strategy | Use Case | Response Time |
|----------|----------|---------------|
| **Local Repair** | Single cancellation, new request | < 5 seconds |
| **Full Re-optimization** | Provider unavailable, major changes | < 30 seconds |

```
EVENT FLOW:
                                                        
  Event Source  ──▶  API Gateway  ──▶  Task Queue  ──▶  Worker  ──▶  Notification
       │                                                    │              │
       │                                                    ▼              ▼
       │                                              ┌──────────┐   ┌──────────┐
       │                                              │ Database │   │  Redis   │
       │                                              │  Update  │   │  Pub/Sub │
       │                                              └──────────┘   └──────────┘
       │                                                                   │
       └───────────────────────────────────────────────────────────────────┘
                                    Real-time Update
```

---

## Technology Stack Summary

| Layer | Technology | Purpose |
|-------|------------|---------|
| Frontend | React + Vite | Modern SPA dashboard |
| API | FastAPI | Async REST API |
| Optimization | Google OR-Tools | VRPTW constraint solver |
| ML | Scikit-learn + XGBoost | Predictions |
| Routing | OSRM (self-hosted) | Travel time calculation |
| Database | PostgreSQL | Persistent storage |
| Cache/Queue | Redis | Task queue, pub/sub |
| ML Tracking | MLflow | Model versioning |
| Containers | Docker Compose | Local orchestration |

---

## Getting Started

```bash
# Clone and start
cd healthcare-scheduler
docker-compose up -d

# Access points
# - Frontend: http://localhost:3000
# - API Docs: http://localhost:8000/docs
# - MLflow:   http://localhost:5001
```

---

## Documentation Index

### For Architects
- [ARCHITECTURE.md](./ARCHITECTURE.md) - System design, integration points

### For Developers
- [MODULES.md](./MODULES.md) - Code structure, responsibilities
- [TECHNOLOGY_STACK.md](./TECHNOLOGY_STACK.md) - Libraries, frameworks

### For Operations
- [REAL_TIME_EVENTS.md](./REAL_TIME_EVENTS.md) - Event handling, monitoring

