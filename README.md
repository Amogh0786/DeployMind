# DeployMind — CI/CD Deployment Pipeline Guardian

> **HackwithHyderabad 4.0 Submission** • Persistent-memory DevOps Guardian powered by **Vectorize Hindsight** & **Groq**

DeployMind is an autonomous DevOps & SRE guardian that monitors CI/CD pipelines (GitHub Actions, Docker, Kubernetes, Terraform, AWS), remembers historical build failures, infrastructure quirks, and rollback resolutions, and predicts deployment failures **before** a risky release hits production.

---

## Architecture

```mermaid
flowchart LR
    UI["DevOps Mission Control UI<br/>(React + Vite + Tailwind)"] -->|POST /api/analyze| API["FastAPI Backend<br/>(backend/main.py)"]
    UI -->|Stage / Reset / Retain| API

    subgraph MemoryLayer["Vectorize Hindsight Persistent Memory"]
        RETAIN["retain()<br/>Structured Operational Facts"]
        RECALL["recall()<br/>TEMPR: Semantic + Keyword + Graph + Temporal"]
        REFLECT["reflect()<br/>Cross-Deployment SRE Wisdom"]
    end

    subgraph ReasoningLayer["Groq LLM Orchestration"]
        PRIMARY["Primary: openai/gpt-oss-120b"]
        FALLBACK["Fallback: qwen/qwen3-32b"]
    end

    API -->|1. Query past incidents & files| RECALL
    API -->|2. Synthesize cross-run rules| REFLECT
    RECALL -->|Recalled Incidents + Scores| API
    REFLECT -->|SRE Rules| API
    API -->|3. Grounded Risk Scoring + Stateless Baseline| PRIMARY
    PRIMARY -.->|Auto-failover on error| FALLBACK
    API -->|4. Engineer Confirm / Override| RETAIN
```

---

## How Hindsight Memory Powers DeployMind

Unlike stateless chatbots or naive vector-RAG log dumpers, **Hindsight** (`https://hindsight.vectorize.io/`) is the central cognitive engine of DeployMind:

1. **Structured Operational Retention (`retain`):**
   Every failed rollout, rollback, or engineer override is stored in Hindsight via `retain_deployment_event()` using structured operational context (`symptom -> service/environment -> root_cause -> resolution -> rollback_command -> outcome`) alongside metadata (`service`, `environment`, `commit_sha`, `pipeline_stage`, `timestamp`) and entity tags—never raw noisy log dumps.
2. **TEMPR Multi-Strategy Retrieval (`recall`):**
   Before any PR diff or CI/CD failure is diagnosed, `recall_deployment_context()` queries Hindsight across semantic similarity, keyword matching (e.g., `hikari.maximum-pool-size`, `REDIS_TLS_ENABLED`, `kms:Decrypt`), entity graphs (`payment-gateway` ↔ `checkout-worker` ↔ RDS), and temporal windows, surfacing exact relevance scores and memory types (`world_fact`, `experience`, `observation`).
3. **Cross-Deployment Pattern Synthesis (`reflect`):**
   Every analysis and stage progression invokes `reflect_pipeline_patterns()` via Hindsight `reflect`, transforming isolated incident logs into Principal-SRE rules (for example: *Friday evening `payment-gateway` migrations combined with `hikari.maximum-pool-size > 20` exhaust the shared 200-connection RDS pool used by `checkout-worker`*).
4. **Visible Cold-Start vs. Learned-Memory Delta:**
   Judges can click **`Day 1: Cold Start`** → **`Week 2: 5 Runs`** → **`Week 6: 20 Runs + Reflect`** in the top bar and immediately compare **Stateless Generic LLM** vs. **Hindsight-Powered Guardian** side by side.

---

## Repository Structure

```text
Deploymind/
├── .env.example
├── README.md
├── DEMO_SCRIPT.md
├── backend/
│   ├── requirements.txt
│   ├── config.py              # Environment settings (Hindsight, Groq, CORS)
│   ├── schemas.py             # Typed Pydantic models for pipelines & Hindsight responses
│   ├── memory_service.py      # Hindsight SDK + direct REST fallback wrapper
│   ├── agent_service.py       # Groq orchestrator (gpt-oss-120b -> qwen3-32b fallback)
│   ├── seed_data.py           # 20 realistic 6-week CI/CD records + 3 judge scenarios
│   ├── main.py                # FastAPI endpoints (/health, /stage, /analyze, /retain, /reflect)
│   └── tests/
│       └── test_deploymind.py # Unit, API contract, and live integration tests
└── frontend/
    ├── package.json
    ├── vite.config.js
    ├── tailwind.config.js
    └── src/
        ├── api.js
        ├── App.jsx
        └── components/
            ├── TopControlBar.jsx
            ├── PipelineSimulatorPane.jsx
            ├── AnalysisCenterPane.jsx
            ├── MemoryInspectorPane.jsx
            └── RiskGauge.jsx
```

---

## Quickstart Setup

### 1. Configure Environment Variables

Copy `.env.example` to `.env` in the repository root and add your keys:

```bash
cp .env.example .env
```

Required keys in `.env`:
- `HINDSIGHT_API_URL=https://api.hindsight.vectorize.io`
- `HINDSIGHT_API_KEY=<your-hindsight-api-key>`
- `HINDSIGHT_BANK_ID=deploymind-prod-bank`
- `GROQ_API_KEY=<your-groq-api-key>`

### 2. Run the FastAPI Backend

```bash
cd backend
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
cd ..
uvicorn backend.main:app --reload --port 8000
```

### 3. Run the React Mission Control Frontend

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` in your browser.

---

## Verification & Tests

Run the automated test suite:

```bash
backend\.venv\Scripts\python.exe -m pytest -v backend\tests\test_deploymind.py
```

When `HINDSIGHT_API_KEY` and `GROQ_API_KEY` are exported in your environment, `test_live_hindsight_and_groq_roundtrip` automatically executes a full live cloud verification against Hindsight and Groq.
