# Approach for Handling Real-Time Events

Name : Eric Vaish  
Email : ericvaish@outlook.com

## Overview

The Healthcare Scheduling System handles real-time events that require immediate schedule adjustments. This document describes the event types, processing strategies, and architectural patterns used.

---

## Event Types

```
┌─────────────────────────────────────────────────────────────────────┐
│                        EVENT TAXONOMY                               │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│  ┌─────────────────────────────────────────────────────────────┐   │
│  │  PATIENT EVENTS                                              │   │
│  ├─────────────────────────────────────────────────────────────┤   │
│  │  • Cancellation       - Patient cancels scheduled visit      │   │
│  │  • Reschedule Request - Patient requests different time      │   │
│  │  • New Request        - Same-day urgent visit needed         │   │
│  │  • No-Show            - Patient not available at arrival     │   │
│  └─────────────────────────────────────────────────────────────┘   │
│                                                                     │
│  ┌─────────────────────────────────────────────────────────────┐   │
│  │  PROVIDER EVENTS                                             │   │
│  ├─────────────────────────────────────────────────────────────┤   │
│  │  • Unavailable        - Provider calls in sick               │   │
│  │  • Running Late       - Provider behind schedule             │   │
│  │  • Emergency          - Provider needs to leave early        │   │
│  │  • Skill Update       - Provider gains/loses certification   │   │
│  └─────────────────────────────────────────────────────────────┘   │
│                                                                     │
│  ┌─────────────────────────────────────────────────────────────┐   │
│  │  SYSTEM EVENTS                                               │   │
│  ├─────────────────────────────────────────────────────────────┤   │
│  │  • Schedule Generated - Daily optimization complete          │   │
│  │  • Route Updated      - Route recalculated after change      │   │
│  │  • Conflict Detected  - Double-booking or constraint issue   │   │
│  └─────────────────────────────────────────────────────────────┘   │
│                                                                     │
└─────────────────────────────────────────────────────────────────────┘
```

---

## Event Processing Architecture

### Flow Diagram

```
     ┌──────────────┐
     │   External   │
     │   Source     │
     └──────┬───────┘
            │
            │ HTTP POST
            ▼
┌─────────────────────────────────────────────────────────────────────┐
│                         API GATEWAY                                 │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│   POST /api/v1/events/cancellation                                  │
│   POST /api/v1/events/new-request                                   │
│   POST /api/v1/events/provider-unavailable                          │
│                                                                     │
│   ┌─────────────────────────────────────────────────────────────┐  │
│   │  1. Validate Request                                         │  │
│   │  2. Authenticate/Authorize                                   │  │
│   │  3. Dispatch to Task Queue                                   │  │
│   │  4. Return Task ID immediately (async)                       │  │
│   └─────────────────────────────────────────────────────────────┘  │
│                                                                     │
└───────────────────────────────┬─────────────────────────────────────┘
                                │
                                │ Celery Task
                                ▼
┌─────────────────────────────────────────────────────────────────────┐
│                        REDIS TASK QUEUE                             │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│   Queue: events-queue                                               │
│   Priority: HIGH                                                    │
│   TTL: 1 hour                                                       │
│                                                                     │
│   ┌─────────────────────────────────────────────────────────────┐  │
│   │  Task Payload:                                               │  │
│   │  {                                                           │  │
│   │    "task": "handle_cancellation",                           │  │
│   │    "args": [encounter_id],                                   │  │
│   │    "kwargs": {"reason": "patient_request"},                  │  │
│   │    "eta": null,                                              │  │
│   │    "priority": 9                                             │  │
│   │  }                                                           │  │
│   └─────────────────────────────────────────────────────────────┘  │
│                                                                     │
└───────────────────────────────┬─────────────────────────────────────┘
                                │
                                │ Dequeue
                                ▼
┌─────────────────────────────────────────────────────────────────────┐
│                        CELERY WORKER                                │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│   Worker Pool: 2 concurrent                                         │
│   Prefetch: 1 task per worker                                       │
│                                                                     │
│   ┌─────────────────────────────────────────────────────────────┐  │
│   │  Processing Steps:                                           │  │
│   │                                                              │  │
│   │  1. Load affected encounter from database                    │  │
│   │  2. Apply business logic (status change, etc.)               │  │
│   │  3. Determine repair strategy:                               │  │
│   │     • LOCAL REPAIR: Minor adjustment (cheapest insertion)    │  │
│   │     • FULL RE-OPTIMIZATION: Major change (trigger optimizer) │  │
│   │  4. Execute repair                                           │  │
│   │  5. Update database                                          │  │
│   │  6. Publish notification                                     │  │
│   └─────────────────────────────────────────────────────────────┘  │
│                                                                     │
└───────────────────────────────┬─────────────────────────────────────┘
                                │
                                │ Publish
                                ▼
┌─────────────────────────────────────────────────────────────────────┐
│                      REDIS PUB/SUB                                  │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│   Channel: schedule_updates                                         │
│                                                                     │
│   ┌─────────────────────────────────────────────────────────────┐  │
│   │  Event Message:                                              │  │
│   │  {                                                           │  │
│   │    "event": "cancellation",                                  │  │
│   │    "encounter_id": 123,                                      │  │
│   │    "provider_id": 5,                                         │  │
│   │    "date": "2025-11-25",                                     │  │
│   │    "remaining_encounters": 4,                                │  │
│   │    "timestamp": "2025-11-25T10:30:00Z"                       │  │
│   │  }                                                           │  │
│   └─────────────────────────────────────────────────────────────┘  │
│                                                                     │
└───────────────────────────────┬─────────────────────────────────────┘
                                │
                                │ Subscribe
                                ▼
┌─────────────────────────────────────────────────────────────────────┐
│                        CLIENTS                                      │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐              │
│  │   Dashboard  │  │   Provider   │  │    Admin     │              │
│  │   (WebSocket)│  │     App      │  │   Console    │              │
│  └──────────────┘  └──────────────┘  └──────────────┘              │
│                                                                     │
│  • Real-time route updates                                          │
│  • Push notifications                                               │
│  • Schedule refresh triggers                                        │
│                                                                     │
└─────────────────────────────────────────────────────────────────────┘
```

---

## Event Handling Strategies

### 1. Patient Cancellation

**Trigger**: Patient cancels a scheduled encounter

**Processing**:

```
┌──────────────────────────────────────────────────────────────┐
│                 CANCELLATION WORKFLOW                         │
├──────────────────────────────────────────────────────────────┤
│                                                               │
│  Step 1: MARK CANCELLED                                       │
│  ┌────────────────────────────────────────────────────────┐  │
│  │  encounter.status = CANCELLED                          │  │
│  │  patient.previous_cancellations += 1                   │  │
│  └────────────────────────────────────────────────────────┘  │
│                         │                                     │
│                         ▼                                     │
│  Step 2: ADJUST ROUTE                                         │
│  ┌────────────────────────────────────────────────────────┐  │
│  │  remaining = get_provider_encounters(date)             │  │
│  │  for i, enc in enumerate(remaining):                   │  │
│  │      enc.route_order = i + 1                           │  │
│  └────────────────────────────────────────────────────────┘  │
│                         │                                     │
│                         ▼                                     │
│  Step 3: CHECK FILL OPPORTUNITY                               │
│  ┌────────────────────────────────────────────────────────┐  │
│  │  waitlist = get_waitlist_patients(skill, date)         │  │
│  │  if waitlist:                                          │  │
│  │      suggest_fill_slot(waitlist[0])                    │  │
│  └────────────────────────────────────────────────────────┘  │
│                         │                                     │
│                         ▼                                     │
│  Step 4: NOTIFY                                               │
│  ┌────────────────────────────────────────────────────────┐  │
│  │  redis.publish("schedule_updates", event_data)         │  │
│  └────────────────────────────────────────────────────────┘  │
│                                                               │
└──────────────────────────────────────────────────────────────┘
```

**Code Implementation**:

```python
@celery_app.task(bind=True)
def handle_cancellation(self, encounter_id: int) -> dict:
    """Handle patient cancellation event."""
    db = get_db()
    try:
        # Step 1: Mark as cancelled
        encounter = db.query(ScheduledEncounter).get(encounter_id)
        encounter.status = EncounterStatus.CANCELLED
        
        # Update patient's cancellation history
        patient = db.query(Patient).get(encounter.patient_id)
        patient.previous_cancellations += 1
        
        # Step 2: Reorder remaining route
        remaining = db.query(ScheduledEncounter).filter(
            ScheduledEncounter.provider_id == encounter.provider_id,
            ScheduledEncounter.scheduled_date == encounter.scheduled_date,
            ScheduledEncounter.status == EncounterStatus.SCHEDULED
        ).order_by(ScheduledEncounter.route_order).all()
        
        for i, enc in enumerate(remaining):
            enc.route_order = i + 1
        
        db.commit()
        
        # Step 3: Publish notification
        redis_client.publish("schedule_updates", json.dumps({
            "event": "cancellation",
            "encounter_id": encounter_id,
            "provider_id": encounter.provider_id,
            "date": str(encounter.scheduled_date)
        }))
        
        return {"success": True}
    finally:
        db.close()
```

---

### 2. Same-Day New Request

**Trigger**: Urgent patient needs same-day visit

**Strategy**: Cheapest Insertion Heuristic

```
┌──────────────────────────────────────────────────────────────┐
│             CHEAPEST INSERTION ALGORITHM                      │
├──────────────────────────────────────────────────────────────┤
│                                                               │
│  Given: Current route [Depot → P1 → P2 → P3 → Depot]          │
│  Insert: New patient P_new                                    │
│                                                               │
│  Evaluate each insertion position:                            │
│                                                               │
│  Position 1: [Depot → P_new → P1 → P2 → P3 → Depot]           │
│  Cost: d(Depot,P_new) + d(P_new,P1) - d(Depot,P1)             │
│       = 5 + 8 - 10 = 3 ✓ BEST                                 │
│                                                               │
│  Position 2: [Depot → P1 → P_new → P2 → P3 → Depot]           │
│  Cost: d(P1,P_new) + d(P_new,P2) - d(P1,P2)                   │
│       = 12 + 7 - 8 = 11                                       │
│                                                               │
│  Position 3: [Depot → P1 → P2 → P_new → P3 → Depot]           │
│  Cost: d(P2,P_new) + d(P_new,P3) - d(P2,P3)                   │
│       = 6 + 9 - 5 = 10                                        │
│                                                               │
│  Position 4: [Depot → P1 → P2 → P3 → P_new → Depot]           │
│  Cost: d(P3,P_new) + d(P_new,Depot) - d(P3,Depot)             │
│       = 11 + 7 - 9 = 9                                        │
│                                                               │
│  RESULT: Insert at Position 1 (cost = 3)                      │
│                                                               │
└──────────────────────────────────────────────────────────────┘
```

**Processing Flow**:

```
┌──────────────────────────────────────────────────────────────┐
│               NEW REQUEST WORKFLOW                            │
├──────────────────────────────────────────────────────────────┤
│                                                               │
│  Step 1: FIND ELIGIBLE PROVIDERS                              │
│  ┌────────────────────────────────────────────────────────┐  │
│  │  providers = filter by:                                │  │
│  │    • Has required skill                                │  │
│  │    • Current load < max_daily_encounters               │  │
│  │    • Working on requested date                         │  │
│  └────────────────────────────────────────────────────────┘  │
│                         │                                     │
│                         ▼                                     │
│  Step 2: EVALUATE INSERTION COST                              │
│  ┌────────────────────────────────────────────────────────┐  │
│  │  for each provider:                                    │  │
│  │    route = get_current_route(provider)                 │  │
│  │    best_pos, cost = cheapest_insertion(route, new_loc) │  │
│  │    candidates.append((provider, best_pos, cost))       │  │
│  └────────────────────────────────────────────────────────┘  │
│                         │                                     │
│                         ▼                                     │
│  Step 3: SELECT BEST PROVIDER                                 │
│  ┌────────────────────────────────────────────────────────┐  │
│  │  best = min(candidates, key=lambda x: x[2])            │  │
│  │  # Provider with lowest insertion cost                 │  │
│  └────────────────────────────────────────────────────────┘  │
│                         │                                     │
│                         ▼                                     │
│  Step 4: INSERT & REORDER                                     │
│  ┌────────────────────────────────────────────────────────┐  │
│  │  create_encounter(patient, provider, position)         │  │
│  │  reorder_subsequent_encounters()                       │  │
│  └────────────────────────────────────────────────────────┘  │
│                                                               │
└──────────────────────────────────────────────────────────────┘
```

---

### 3. Provider Unavailable

**Trigger**: Provider calls in sick or has emergency

**Strategy**: Full Re-optimization

```
┌──────────────────────────────────────────────────────────────┐
│            PROVIDER UNAVAILABLE WORKFLOW                      │
├──────────────────────────────────────────────────────────────┤
│                                                               │
│  Step 1: IDENTIFY AFFECTED ENCOUNTERS                         │
│  ┌────────────────────────────────────────────────────────┐  │
│  │  affected = SELECT * FROM encounters                   │  │
│  │             WHERE provider_id = :unavailable_provider  │  │
│  │             AND date = :date                           │  │
│  │             AND status = 'scheduled'                   │  │
│  └────────────────────────────────────────────────────────┘  │
│                         │                                     │
│                         ▼                                     │
│  Step 2: UNASSIGN ENCOUNTERS                                  │
│  ┌────────────────────────────────────────────────────────┐  │
│  │  for encounter in affected:                            │  │
│  │      encounter.provider_id = NULL                      │  │
│  │      encounter.route_order = NULL                      │  │
│  │      encounter.scheduled_time = NULL                   │  │
│  └────────────────────────────────────────────────────────┘  │
│                         │                                     │
│                         ▼                                     │
│  Step 3: TRIGGER FULL RE-OPTIMIZATION                         │
│  ┌────────────────────────────────────────────────────────┐  │
│  │  optimize_daily_schedule.delay(                        │  │
│  │      target_date=date,                                 │  │
│  │      exclude_providers=[unavailable_provider]          │  │
│  │  )                                                     │  │
│  └────────────────────────────────────────────────────────┘  │
│                         │                                     │
│                         ▼                                     │
│  Step 4: NOTIFY AFFECTED PATIENTS                             │
│  ┌────────────────────────────────────────────────────────┐  │
│  │  for patient in affected_patients:                     │  │
│  │      send_notification(patient, "schedule_change")     │  │
│  └────────────────────────────────────────────────────────┘  │
│                                                               │
└──────────────────────────────────────────────────────────────┘
```

---

## Decision Matrix: Local Repair vs Full Re-optimization

```
┌─────────────────────────────────────────────────────────────────────┐
│                    REPAIR STRATEGY SELECTION                        │
├──────────────────────────────────┬──────────────────────────────────┤
│         LOCAL REPAIR             │       FULL RE-OPTIMIZATION       │
│     (Cheap, Fast ~2 seconds)     │    (Expensive, Slow ~15-30s)     │
├──────────────────────────────────┼──────────────────────────────────┤
│                                  │                                   │
│  ✅ Single cancellation          │  ✅ Provider becomes unavailable  │
│  ✅ Single new request           │  ✅ Multiple cancellations (>3)   │
│  ✅ Time window adjustment       │  ✅ Significant demand change     │
│  ✅ Duration update              │  ✅ New provider added mid-day    │
│                                  │  ✅ Major constraint violation    │
│                                  │                                   │
├──────────────────────────────────┴──────────────────────────────────┤
│                                                                      │
│  DECISION LOGIC:                                                     │
│                                                                      │
│  def select_repair_strategy(event):                                  │
│      if event.type == "provider_unavailable":                        │
│          return FULL_REOPTIMIZATION                                  │
│                                                                      │
│      if event.type == "cancellation":                                │
│          if count_cancellations_today() > 3:                         │
│              return FULL_REOPTIMIZATION                              │
│          return LOCAL_REPAIR                                         │
│                                                                      │
│      if event.type == "new_request":                                 │
│          if any_provider_has_capacity():                             │
│              return LOCAL_REPAIR  # Cheapest insertion               │
│          return FULL_REOPTIMIZATION                                  │
│                                                                      │
│      return LOCAL_REPAIR  # Default                                  │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## Real-Time Notification System

### WebSocket Integration (Future Enhancement)

```
┌─────────────────────────────────────────────────────────────────────┐
│                   WEBSOCKET ARCHITECTURE                            │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│  ┌─────────────┐         ┌─────────────┐         ┌─────────────┐   │
│  │   Client    │◀───────▶│   FastAPI   │◀───────▶│    Redis    │   │
│  │  (Browser)  │WebSocket│  WebSocket  │ Pub/Sub │             │   │
│  └─────────────┘         │   Handler   │         └─────────────┘   │
│                          └─────────────┘                │           │
│                                                         │           │
│                                                         ▼           │
│                                                 ┌─────────────┐     │
│                                                 │   Celery    │     │
│                                                 │   Worker    │     │
│                                                 └─────────────┘     │
│                                                                     │
│  Connection Flow:                                                   │
│  1. Client connects: ws://api/ws/schedule/{provider_id}             │
│  2. Server subscribes to Redis channel: schedule_updates            │
│  3. Worker publishes event to Redis                                 │
│  4. Server receives and forwards to relevant WebSocket clients      │
│                                                                     │
└─────────────────────────────────────────────────────────────────────┘
```

### Current Polling Implementation

```javascript
// Frontend polling implementation
const useScheduleUpdates = (date) => {
  const { data, refetch } = useQuery({
    queryKey: ['schedule', date],
    queryFn: () => api.getSchedule(date),
    refetchInterval: 30000,  // Poll every 30 seconds
    refetchOnWindowFocus: true,
  });
  
  return { schedule: data, refresh: refetch };
};
```

---

## Event Processing SLAs

| Event Type | Target Response Time | Max Acceptable |
|------------|---------------------|----------------|
| Cancellation | < 2 seconds | 5 seconds |
| New Request | < 5 seconds | 15 seconds |
| Provider Unavailable | < 30 seconds | 60 seconds |
| Schedule Generation | < 30 seconds | 120 seconds |

---

## Error Handling & Recovery

```
┌─────────────────────────────────────────────────────────────────────┐
│                    ERROR RECOVERY STRATEGIES                        │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│  RETRY POLICY:                                                      │
│  ┌────────────────────────────────────────────────────────────┐    │
│  │  @celery_app.task(                                         │    │
│  │      bind=True,                                            │    │
│  │      max_retries=3,                                        │    │
│  │      default_retry_delay=60,                               │    │
│  │      retry_backoff=True,                                   │    │
│  │      retry_jitter=True                                     │    │
│  │  )                                                         │    │
│  │  def handle_event(self, event_data):                       │    │
│  │      try:                                                  │    │
│  │          process(event_data)                               │    │
│  │      except TransientError as e:                           │    │
│  │          raise self.retry(exc=e)                           │    │
│  │      except PermanentError as e:                           │    │
│  │          log_and_alert(e)                                  │    │
│  │          raise                                             │    │
│  └────────────────────────────────────────────────────────────┘    │
│                                                                     │
│  DEAD LETTER QUEUE:                                                 │
│  ┌────────────────────────────────────────────────────────────┐    │
│  │  Failed tasks after max retries → Dead Letter Queue        │    │
│  │  Manual review required                                    │    │
│  │  Alert sent to operations team                             │    │
│  └────────────────────────────────────────────────────────────┘    │
│                                                                     │
│  CIRCUIT BREAKER:                                                   │
│  ┌────────────────────────────────────────────────────────────┐    │
│  │  If OSRM fails repeatedly:                                 │    │
│  │    → Switch to Haversine fallback                          │    │
│  │    → Alert infrastructure team                             │    │
│  │    → Continue processing with degraded accuracy            │    │
│  └────────────────────────────────────────────────────────────┘    │
│                                                                     │
└─────────────────────────────────────────────────────────────────────┘
```

---

## Monitoring & Observability

### Key Metrics

| Metric | Description | Alert Threshold |
|--------|-------------|-----------------|
| `event_processing_time` | Time to process event | > 10s |
| `event_queue_depth` | Pending events in queue | > 100 |
| `event_failure_rate` | % of failed events | > 5% |
| `optimization_duration` | Time for full optimization | > 60s |
| `websocket_connections` | Active WS connections | < 10 (if expected 50+) |

### Logging Strategy

```python
# Structured logging for event processing
logger.info(
    "Event processed",
    extra={
        "event_type": "cancellation",
        "encounter_id": 123,
        "processing_time_ms": 245,
        "repair_strategy": "local",
        "success": True
    }
)
```

