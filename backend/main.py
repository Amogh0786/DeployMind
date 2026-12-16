"""FastAPI entrypoint for DeployMind — CI/CD Deployment Pipeline Guardian."""

from __future__ import annotations

import asyncio
import logging
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from backend.agent_service import GroqAgentService
from backend.config import get_settings
from backend.memory_service import HindsightMemoryService
from backend.schemas import (
    AnalyzeRequest,
    AnalyzeResponse,
    DemoStage,
    HealthResponse,
    ReflectSynthesis,
    RetainIncidentRequest,
    RetainStreamEntry,
    ScenarioTemplate,
    StageStatusResponse,
    StageTransitionRequest,
)
from backend.seed_data import SCENARIOS

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("deploymind.api")

settings = get_settings()
memory_service = HindsightMemoryService(settings)
agent_service = GroqAgentService(settings)


@asynccontextmanager
async def lifespan(_: FastAPI):
    ok, msg = await memory_service.ping()
    logger.info("Startup Hindsight status: ok=%s (%s)", ok, msg)
    yield
    await memory_service.close()


app = FastAPI(
    title="DeployMind API",
    description="CI/CD Deployment Pipeline Guardian powered by Vectorize Hindsight & Groq",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list or ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

STAGE_META: dict[DemoStage, tuple[str, str]] = {
    DemoStage.DAY_1: (
        "Day 1 — Cold Start (0 Runs)",
        "Empty Hindsight memory bank. Agent lacks historical incident awareness and behaves like a generic stateless LLM.",
    ),
    DemoStage.WEEK_2: (
        "Week 2 — Early Telemetry (5 Runs)",
        "5 core CI/CD incidents retained (RDS HikariCP exhaustion, Redis TLS parity, ECR tag pruning, Terraform state locks, Friday DB locks).",
    ),
    DemoStage.WEEK_6: (
        "Week 6 — Principal SRE (20 Runs + Reflect)",
        "Full 6-week deployment corpus retained with Hindsight Reflect cross-service rules and rollout checklists.",
    ),
}


async def _build_stage_status(warnings: list[str] | None = None) -> StageStatusResponse:
    stage = memory_service.active_stage
    label, desc = STAGE_META[stage]
    retained_count = await memory_service.get_bank_memory_count()
    ping_ok, ping_msg = await memory_service.ping()
    all_warnings = list(warnings or [])
    if not ping_ok and ping_msg not in all_warnings:
        all_warnings.append(ping_msg)

    mode = "cloud_live" if ping_ok else "unconfigured_error"
    return StageStatusResponse(
        stage=stage,
        stage_label=label,
        description=desc,
        retained_count=retained_count,
        hindsight_connected=ping_ok,
        hindsight_mode=mode,
        bank_id=settings.hindsight_bank_id,
        reflection=memory_service.cached_reflection,
        recent_retain_stream=memory_service.retain_stream,
        seeded_records=memory_service.seeded_records,
        warnings=all_warnings,
    )


@app.get("/api/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    reachable, details = await memory_service.ping()
    count = await memory_service.get_bank_memory_count()
    status = "ok" if (reachable and settings.has_groq_credentials) else "degraded"
    return HealthResponse(
        status=status,
        hindsight_configured=settings.has_hindsight_credentials,
        hindsight_reachable=reachable,
        hindsight_url=settings.hindsight_api_url,
        bank_id=settings.hindsight_bank_id,
        groq_configured=settings.has_groq_credentials,
        primary_model=settings.groq_primary_model,
        fallback_model=settings.groq_fallback_model,
        active_stage=memory_service.active_stage,
        retained_count=count,
        details=details,
    )


@app.get("/api/scenarios", response_model=list[ScenarioTemplate])
async def list_scenarios() -> list[ScenarioTemplate]:
    return SCENARIOS


@app.get("/api/stage", response_model=StageStatusResponse)
async def get_stage() -> StageStatusResponse:
    return await _build_stage_status()


@app.post("/api/stage", response_model=StageStatusResponse)
async def set_stage(req: StageTransitionRequest) -> StageStatusResponse:
    _, warnings = await memory_service.seed_stage(req.stage)
    return await _build_stage_status(warnings=warnings)


@app.post("/api/reset", response_model=StageStatusResponse)
async def reset_memory() -> StageStatusResponse:
    _, warnings = await memory_service.reset_bank()
    return await _build_stage_status(warnings=warnings)


@app.post("/api/reflect", response_model=ReflectSynthesis)
async def run_reflect() -> ReflectSynthesis:
    synthesis, warnings = await memory_service.reflect_pipeline_patterns(
        query=(
            "Synthesize the most critical cross-deployment SRE failure patterns, "
            "environment parity pitfalls, and multi-service dependencies in this bank."
        )
    )
    if warnings and synthesis.source == "empty":
        raise HTTPException(status_code=503, detail="; ".join(warnings))
    return synthesis


@app.post("/api/analyze", response_model=AnalyzeResponse)
async def analyze_pipeline(req: AnalyzeRequest) -> AnalyzeResponse:
    if not settings.has_groq_credentials:
        raise HTTPException(
            status_code=400,
            detail="GROQ_API_KEY is missing. Add it to .env to run live Groq reasoning.",
        )

    # Mandatory constraint: every deployment analysis passes through BOTH Hindsight recall & reflect.
    reflect_query = (
        f"What historical rules, recurring failure triggers, and multi-service risks apply to "
        f"service '{req.service}' in '{req.environment}' changing files {req.changed_files}?"
    )
    (recalled, hindsight_live, recall_ms, recall_warnings), (reflection, reflect_warnings) = await asyncio.gather(
        memory_service.recall_deployment_context(
            service=req.service,
            environment=req.environment,
            changed_files=req.changed_files,
            diff_or_log=req.diff_or_log,
        ),
        memory_service.reflect_pipeline_patterns(
            query=reflect_query,
            context=f"Analyzing {req.event_type.value} for {req.service} ({req.environment}).",
        ),
    )

    warnings = recall_warnings + reflect_warnings

    try:
        if req.include_stateless_comparison:
            hindsight_diag, stateless_diag = await asyncio.gather(
                agent_service.diagnose_with_hindsight(
                    req=req,
                    recalled_memories=recalled,
                    reflection=reflection,
                ),
                agent_service.diagnose_stateless(req=req),
            )
        else:
            hindsight_diag = await agent_service.diagnose_with_hindsight(
                req=req,
                recalled_memories=recalled,
                reflection=reflection,
            )
            stateless_diag = None
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Groq analysis failed: {exc}") from exc

    mem_count = await memory_service.get_bank_memory_count()

    return AnalyzeResponse(
        analysis_id=f"anl-{uuid.uuid4().hex[:8]}",
        service=req.service,
        environment=req.environment,
        event_type=req.event_type,
        current_stage=memory_service.active_stage,
        memory_count_in_bank=mem_count,
        hindsight_diagnosis=hindsight_diag,
        stateless_diagnosis=stateless_diag,
        recalled_memories=recalled,
        reflection=reflection,
        hindsight_live=hindsight_live,
        recall_latency_ms=recall_ms,
        warnings=warnings,
    )


@app.post("/api/retain", response_model=RetainStreamEntry)
async def retain_incident(req: RetainIncidentRequest) -> RetainStreamEntry:
    entry = await memory_service.retain_incident_request(req)
    if entry.persisted_to_hindsight:
        # Refresh cross-deployment reflection so newly learned rules surface immediately
        await memory_service.reflect_pipeline_patterns(
            query=(
                f"Incorporate newly retained resolution for {req.service} ({req.outcome}) "
                "into our top cross-deployment SRE safety rules."
            )
        )
    return entry
