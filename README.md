# Multi-Modal AI Assistant - Phase 11 Production Frontend Experience

This project establishes the foundation and architecture for a scalable, production-ready Multi-Modal AI Assistant. **Phase 11** transforms the UI into a polished production-grade experience, exposing all AI subsystems built in previous phases. It features a responsive layout layout with light/dark/system themes, virtualized conversation history, a clipboard and drag-and-drop file attachment zone, evidence search drawers with visual OCR/objects inspect views, developer mode execution graphs, keyboard shortcuts, focus control accessibility, and a full Vitest test suite.

---

## System Architecture

The overall system architecture cleanly decouples presentation layers, REST endpoints, upload validators, vision engines, context memory managers, retrieval providers, multi-step reasoning engines, ambiguity analyzers, response validators, and workflow orchestrators.

```mermaid
graph TD
    Client[Next.js 15 Client\nPort 3000] -->|POST /decision/execute| API[FastAPI Backend\nPort 8000]
    API -->|Evaluate Workflow Pipeline| Engine[DecisionEngine]
    Engine -->|Plan Subsystem Steps| Planner[DecisionPlanner]
    Engine -->|Execute Sequential Steps| Orchestrator[WorkflowOrchestrator]
    Engine -->|Evaluate Decisions & Rules| DecProvider[RuleBasedDecisionProvider]
    Engine -->|Save Session Traces & Metrics| DB[(PostgreSQL Database\nexecution_sessions, steps, logs, metrics)]
    Client -->|Display Timeline Graph| Viewer[WorkflowViewer.tsx]
```

---

## Workflow Decision & Planning Sequence

```mermaid
sequenceDiagram
    autonumber
    actor Client as Client / Dashboard
    participant API as FastAPI Router (/decision/execute)
    participant Engine as DecisionEngine
    participant Planner as DecisionPlanner
    participant Orchestrator as WorkflowOrchestrator
    participant DB as PostgreSQL Database

    Client->>API: POST /api/v1/decision/execute (query, conversation_id, image_upload_ids)
    API->>Engine: Run workflow decision pipeline
    Engine->>Planner: Plan required subsystem steps (memory, vision, retrieval, etc.)
    Engine->>Orchestrator: Execute planned steps sequentially and record duration
    Engine->>DB: Save ExecutionSession, Steps, Audit Logs, and Timing Metrics
    API-->>Client: 200 OK (Structured DecisionResult JSON ONLY)
    Client->>Client: Render WorkflowViewer pipeline graph, steps timeline, and metrics breakdown
```

---

## Key Phase 10 Features & Components

- **Decision Engine (`DecisionEngine`):** Coordinates pipeline execution, intent planning, decision routing logic, and database persistence.
- **Decision Planner (`DecisionPlanner`):** Evaluates input parameters and query text to determine required pipeline subsystems.
- **Workflow Orchestrator (`WorkflowOrchestrator`):** Manages step-by-step sequential subsystem execution, recording latency metrics.
- **Decision Provider (`RuleBasedDecisionProvider`):** Assigns workflow decision categories based on context status and warnings flags.
- **Workflow Provider (`SequentialWorkflowProvider`):** Abstract provider implementation wrapping step execution and timing records.
- **Database Tables:** `execution_sessions`, `execution_steps`, `decision_logs`, `execution_metrics`.
- **Frontend Workflow Viewer (`WorkflowViewer.tsx`):** Timeline modal component showing pipeline timeline graph, performance timing metrics (total duration, db latency, model latency), execution steps, rule logs, and trace JSON.

---

## Folder Structure

```
multimodal-ai-assistant/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   └── endpoints/
│   │   │       ├── health.py
│   │   │       ├── auth.py
│   │   │       ├── uploads.py
│   │   │       ├── images.py
│   │   │       ├── conversations.py
│   │   │       ├── retrieval.py
│   │   │       ├── reasoning.py
│   │   │       ├── ambiguity.py
│   │   │       ├── validation.py
│   │   │       └── decision.py        # [NEW] Decision Engine API endpoints
│   │   ├── models/
│   │   │   └── models.py              # [UPDATED] ExecutionSession, ExecutionStep, DecisionLog, ExecutionMetrics
│   │   ├── repositories/
│   │   │   ├── upload_repository.py
│   │   │   ├── analysis_repository.py
│   │   │   ├── conversation_repository.py
│   │   │   ├── retrieval_repository.py
│   │   │   ├── reasoning_repository.py
│   │   │   ├── ambiguity_repository.py
│   │   │   ├── validation_repository.py
│   │   │   └── decision_repository.py  # [NEW] Decision DB repository
│   │   ├── services/
│   │   │   ├── storage_service.py
│   │   │   ├── upload_service.py
│   │   │   ├── vision/                # Phase 4 Vision Engine
│   │   │   ├── memory/                # Phase 5 Context Memory
│   │   │   ├── retrieval/             # Phase 6 Knowledge Retrieval
│   │   │   ├── reasoning/             # Phase 7 Multi-Step Reasoning
│   │   │   ├── ambiguity/             # Phase 8 Ambiguity Engine
│   │   │   ├── validation/            # Phase 9 Response Validation
│   │   │   └── decision/              # [NEW] Intelligent Decision Engine
│   │   │       ├── decision_engine.py
│   │   │       ├── decision_planner.py
│   │   │       ├── workflow_orchestrator.py
│   │   │       ├── execution_context.py
│   │   │       └── providers/
│   │   │           ├── base.py
│   │   │           ├── decision_provider.py
│   │   │           └── workflow_provider.py
│   │   └── schemas/
│   │       └── schemas.py             # [UPDATED] DecisionExecuteRequest, DecisionResultResponse
│   ├── alembic/versions/             # Migration scripts (create_decision_tables)
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── app/
│   │   │   └── dashboard/page.tsx     # [UPDATED] Run Decision Engine navbar button & WorkflowViewer
│   │   ├── components/
│   │   │   └── WorkflowViewer.tsx     # [NEW] Workflow timeline and metrics viewer modal
│   │   └── services/
│   │       └── decision.ts            # [NEW] Decision Axios API client
├── tests/                             # Test suite (68 tests across all phases)
└── README.md
```

---

## API Specifications (`/api/v1/decision/*`)

| Method | Endpoint | Description | Auth Required | Payloads / Parameters | Response |
|---|---|---|---|---|---|
| `POST` | `/decision/execute` | Runs workflow decision pipeline | Yes | `query`, `conversation_id`, `image_upload_ids` | `DecisionResultResponse` (Structured JSON) |
| `GET` | `/decision/{trace_id}` | Retrieves workflow trace session | Yes | `trace_id`: Session UUID | `DecisionResultResponse` |

---

## Sample Structured JSON Output (`POST /api/v1/decision/execute`)

```json
{
  "decision": "DIRECT_RESPONSE",
  "pipeline": [
    "memory",
    "retrieval",
    "reasoning",
    "validation"
  ],
  "trace_id": "c8d9e0f1-a2b3-4c5d-6e7f-8a9b0c1d2e3f",
  "status": "completed",
  "timing": {
    "total_duration_ms": 34.2,
    "db_latency_ms": 12.5,
    "model_latency_ms": 15.8
  },
  "steps": [
    {
      "step_name": "memory",
      "status": "completed",
      "duration_ms": 2.1
    }
  ],
  "logs": [
    {
      "rule_triggered": "rule_direct_response",
      "log_message": "High confidence query with verified context. Decision: DIRECT_RESPONSE."
    }
  ]
}
```

---

## Executing Tests

To run the complete automated test suite (**68 / 68 tests passing**):

```bash
backend\.venv\Scripts\pytest tests/
```

All test cases verify:
1. **Workflow Routing:** Intent evaluation and conditional execution of vision/retrieval/reasoning.
2. **ExecutionContext:** Metric tracking and step durations.
3. **Decision Categories:** Rule evaluation for direct response, clarification, and validation blocks.
4. **Trace Persistence:** Verification of db persistence into execution sessions, steps, metrics, and logs.
5. **API Endpoints:** Execution trace POST and GET routing.
6. **Authorization Security:** Trace access barriers ensuring owner-only access.

