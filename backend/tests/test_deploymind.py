"""Automated unit and integration tests for DeployMind."""

from __future__ import annotations

import asyncio
import os
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from dotenv import load_dotenv
from fastapi.testclient import TestClient

load_dotenv()

from backend.agent_service import GroqAgentService, _parse_diagnosis_json, _validate_diagnosis
from backend.config import Settings
from backend.main import agent_service, app, memory_service
from backend.schemas import (
    AnalyzeRequest,
    DemoStage,
    PipelineEventType,
    RecalledMemory,
    ReflectSynthesis,
)
from backend.seed_data import DEPLOYMENT_HISTORY, SCENARIOS


def test_seed_dataset_integrity():
    assert len(DEPLOYMENT_HISTORY) == 20
    services = {r.service for r in DEPLOYMENT_HISTORY}
    assert services == {"payment-gateway", "checkout-worker", "auth-service", "inventory-api"}
    for rec in DEPLOYMENT_HISTORY:
        text = rec.to_operational_memory_text()
        assert rec.id in text
        assert rec.service in text
        assert rec.root_cause in text
        assert rec.rollback_command in text
    assert len(SCENARIOS) == 3


def test_parse_diagnosis_json_handles_think_and_fences():
    raw = """<think>Let me analyze HikariCP pool vs RDS max_connections.</think>
```json
{
  "risk_score": 94,
  "risk_level": "CRITICAL",
  "predicted_failure_mode": "RDS Connection Pool Exhaustion",
  "root_cause_hypothesis": "55 * 5 = 275 > 200 RDS connections",
  "evidence_citations": ["DM-001", "DM-018"],
  "recommended_fix": "Cap hikari.maximum-pool-size at 20",
  "rollback_command": "kubectl rollout undo deployment/payment-gateway -n prod",
  "rollout_checklist": ["Check RDS max_connections"],
  "confidence_reasoning": "Matches DM-001 and DM-018"
}
```"""
    parsed = _parse_diagnosis_json(raw)
    diag = _validate_diagnosis(
        parsed=parsed,
        model_used="qwen/qwen3-32b",
        fallback_triggered=True,
        default_citations=[],
    )
    assert diag.risk_score == 94
    assert diag.risk_level == "CRITICAL"
    assert diag.fallback_triggered is True
    assert "DM-001" in diag.evidence_citations


def test_groq_agent_fallback_primary_to_secondary(monkeypatch):
    settings = Settings(GROQ_API_KEY="test-key")
    svc = GroqAgentService(settings)

    calls: list[str] = []

    async def fake_create(**kwargs):
        calls.append(kwargs["model"])
        if kwargs["model"] == "openai/gpt-oss-120b":
            raise RuntimeError("Simulated primary model error")
        return SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(
                        content='{"risk_score": 88, "risk_level": "CRITICAL", "predicted_failure_mode": "Redis TLS Mismatch", "root_cause_hypothesis": "Missing REDIS_TLS_ENABLED", "evidence_citations": ["DM-002"], "recommended_fix": "Set REDIS_TLS_ENABLED=true", "rollback_command": "kubectl set env deployment/checkout-worker REDIS_TLS_ENABLED=true -n prod", "rollout_checklist": ["Verify TLS"], "confidence_reasoning": "Matched DM-002"}'
                    )
                )
            ]
        )

    fake_client = SimpleNamespace(
        chat=SimpleNamespace(completions=SimpleNamespace(create=AsyncMock(side_effect=fake_create)))
    )
    monkeypatch.setattr(svc, "_get_client", lambda: fake_client)

    req = AnalyzeRequest(
        event_type=PipelineEventType.BUILD_FAILURE_LOG,
        service="checkout-worker",
        environment="prod-ap-south-1",
        diff_or_log="ECONNRESET clustercfg.prod-redis.aps1.cache.amazonaws.com:6379",
    )
    diag = asyncio.run(
        svc.diagnose_with_hindsight(
            req=req,
            recalled_memories=[
                RecalledMemory(
                    memory_id="DM-002",
                    text="checkout-worker CrashLoopBackOff due to missing REDIS_TLS_ENABLED=true",
                    memory_type="experience",
                    relevance_score=0.92,
                )
            ],
            reflection=ReflectSynthesis(summary="Always enforce Redis TLS in prod.", rules=["Enforce REDIS_TLS_ENABLED=true"]),
        )
    )
    assert diag.model_used == "qwen/qwen3-32b"
    assert diag.fallback_triggered is True
    assert diag.risk_score == 88
    assert "openai/gpt-oss-120b" in calls and "qwen/qwen3-32b" in calls


def test_api_end_to_end_pipeline_with_mocked_external_services(monkeypatch):
    """Verify full API contract: reset -> stage -> recall+reflect -> analyze -> retain."""
    mock_bank: list[dict] = []

    async def fake_ping():
        return True, "Mocked Hindsight connected"

    async def fake_reset_bank():
        mock_bank.clear()
        memory_service.active_stage = DemoStage.DAY_1
        memory_service.seeded_records = []
        memory_service.retain_stream = []
        memory_service.cached_reflection = ReflectSynthesis(summary="Empty bank", rules=[], source="empty")
        return True, []

    async def fake_seed_stage(stage: DemoStage):
        await fake_reset_bank()
        memory_service.active_stage = stage
        if stage == DemoStage.WEEK_2:
            memory_service.seeded_records = DEPLOYMENT_HISTORY[:5]
        elif stage == DemoStage.WEEK_6:
            memory_service.seeded_records = DEPLOYMENT_HISTORY
            memory_service.cached_reflection = ReflectSynthesis(
                summary="Synthesized 20 runs.",
                rules=["Cap HikariCP pool <= 20 on payment-gateway", "Avoid Friday evening DB migrations"],
                source="hindsight_reflect",
            )
        for rec in memory_service.seeded_records:
            mock_bank.append({"id": rec.id, "text": rec.to_operational_memory_text(), "service": rec.service})
        return True, []

    async def fake_recall(*, service, environment, changed_files, diff_or_log, limit=8):
        hits = [
            RecalledMemory(
                memory_id=item["id"],
                text=item["text"],
                memory_type="experience",
                relevance_score=0.94,
            )
            for item in mock_bank
            if item["service"] == service
        ]
        return hits[:limit], True, 18.4, []

    async def fake_reflect(*, query, context=None):
        if not mock_bank:
            return ReflectSynthesis(summary="Empty bank", rules=[], source="empty"), []
        return (
            ReflectSynthesis(
                summary="Recurring pattern detected across deployments.",
                rules=["Cap HikariCP pool <= 20", "Block Friday evening migrations"],
                source="hindsight_reflect",
                latency_ms=42.0,
            ),
            [],
        )

    async def fake_retain_req(req):
        mock_bank.append({"id": "ret-live", "text": req.resolution, "service": req.service})
        from backend.schemas import RetainStreamEntry
        entry = RetainStreamEntry(
            event_id="ret-live",
            timestamp="2026-12-16T14:30:00Z",
            service=req.service,
            environment=req.environment,
            outcome=req.outcome,
            summary=req.resolution,
            persisted_to_hindsight=True,
            bank_id="deploymind-prod-bank",
        )
        memory_service.retain_stream.insert(0, entry)
        return entry

    async def fake_bank_count():
        return len(mock_bank)

    monkeypatch.setattr(memory_service, "ping", fake_ping)
    monkeypatch.setattr(memory_service, "reset_bank", fake_reset_bank)
    monkeypatch.setattr(memory_service, "seed_stage", fake_seed_stage)
    monkeypatch.setattr(memory_service, "recall_deployment_context", fake_recall)
    monkeypatch.setattr(memory_service, "reflect_pipeline_patterns", fake_reflect)
    monkeypatch.setattr(memory_service, "retain_incident_request", fake_retain_req)
    monkeypatch.setattr(memory_service, "get_bank_memory_count", fake_bank_count)

    # Mock Groq availability & diagnoses
    monkeypatch.setattr(agent_service.settings, "groq_api_key", "mock-groq-key")

    async def fake_hindsight_diag(*, req, recalled_memories, reflection):
        from backend.schemas import AgentDiagnosis
        if not recalled_memories:
            return AgentDiagnosis(
                risk_score=45,
                risk_level="MEDIUM",
                predicted_failure_mode="Possible config tuning needed",
                root_cause_hypothesis="Generic textbook advice without historical context.",
                evidence_citations=["No historical context"],
                recommended_fix="Monitor staging.",
                rollback_command="kubectl rollout undo deployment/payment-gateway -n prod",
                rollout_checklist=["Check metrics"],
                confidence_reasoning="Cold start bank.",
                model_used="openai/gpt-oss-120b",
            )
        return AgentDiagnosis(
            risk_score=95,
            risk_level="CRITICAL",
            predicted_failure_mode="RDS Connection Exhaustion + OOMKilled + Friday Lock Timeout",
            root_cause_hypothesis="Matches DM-001, DM-005, DM-006, DM-018.",
            evidence_citations=["DM-001", "DM-005", "DM-006", "DM-018"],
            recommended_fix="Cap hikari.maximum-pool-size=20, memory=1024Mi, MaxRAMPercentage=70.0.",
            rollback_command="kubectl rollout undo deployment/payment-gateway -n prod",
            rollout_checklist=["Verify Hikari <= 20", "Run CREATE INDEX CONCURRENTLY"],
            confidence_reasoning="4 matching Hindsight incidents.",
            model_used="openai/gpt-oss-120b",
        )

    async def fake_stateless_diag(*, req):
        from backend.schemas import AgentDiagnosis
        return AgentDiagnosis(
            risk_score=40,
            risk_level="MEDIUM",
            predicted_failure_mode="Memory/Pool Change Review",
            root_cause_hypothesis="Increasing pool size may use more DB connections.",
            evidence_citations=["No historical context (Stateless LLM)"],
            recommended_fix="Load test in staging.",
            rollback_command="kubectl rollout undo deployment/payment-gateway -n prod",
            rollout_checklist=["Check CPU/RAM"],
            confidence_reasoning="No internal telemetry.",
            model_used="openai/gpt-oss-120b",
        )

    monkeypatch.setattr(agent_service, "diagnose_with_hindsight", fake_hindsight_diag)
    monkeypatch.setattr(agent_service, "diagnose_stateless", fake_stateless_diag)

    with TestClient(app) as client:
        assert client.get("/api/health").status_code == 200
        scenarios = client.get("/api/scenarios").json()
        assert len(scenarios) == 3

        # 1. Reset -> Day 1 Cold Start
        st1 = client.post("/api/reset").json()
        assert st1["stage"] == "day_1"
        assert st1["retained_count"] == 0

        res_day1 = client.post(
            "/api/analyze",
            json={
                "event_type": "pre_deploy_diff",
                "service": "payment-gateway",
                "environment": "prod-ap-south-1",
                "changed_files": ["application-prod.yml"],
                "diff_or_log": SCENARIOS[0].diff_or_log,
            },
        ).json()
        assert res_day1["recalled_memories"] == []
        assert res_day1["hindsight_diagnosis"]["risk_score"] == 45

        # 2. Week 6 + Reflect
        st6 = client.post("/api/stage", json={"stage": "week_6"}).json()
        assert st6["stage"] == "week_6"
        assert st6["retained_count"] == 20

        res_week6 = client.post(
            "/api/analyze",
            json={
                "event_type": "pre_deploy_diff",
                "service": "payment-gateway",
                "environment": "prod-ap-south-1",
                "changed_files": ["application-prod.yml"],
                "diff_or_log": SCENARIOS[0].diff_or_log,
            },
        ).json()
        assert len(res_week6["recalled_memories"]) > 0
        assert res_week6["hindsight_diagnosis"]["risk_score"] == 95
        assert res_week6["stateless_diagnosis"]["risk_score"] == 40

        # 3. Retain loop
        ret = client.post(
            "/api/retain",
            json={
                "service": "payment-gateway",
                "environment": "prod-ap-south-1",
                "symptom": "PR #418 blocked pre-deploy",
                "root_cause": "Hikari=55 exceeds RDS 200 limit",
                "resolution": "Enforced Hikari <= 20 CI policy",
                "outcome": "mitigated",
            },
        ).json()
        assert ret["persisted_to_hindsight"] is True


@pytest.mark.skipif(
    not (os.getenv("GROQ_API_KEY") and os.getenv("HINDSIGHT_API_KEY")),
    reason="Live integration test requires GROQ_API_KEY and HINDSIGHT_API_KEY",
)
def test_live_hindsight_and_groq_roundtrip():
    """Optional live smoke test executed when real API keys are present in environment."""
    with TestClient(app) as client:
        h = client.get("/api/health").json()
        assert h["hindsight_reachable"] is True
        assert h["groq_configured"] is True

        st = client.post("/api/stage", json={"stage": "week_2"}).json()
        assert st["retained_count"] >= 5

        res = client.post(
            "/api/analyze",
            json={
                "event_type": "pre_deploy_diff",
                "service": "payment-gateway",
                "environment": "prod-ap-south-1",
                "changed_files": SCENARIOS[0].changed_files,
                "diff_or_log": SCENARIOS[0].diff_or_log,
            },
        )
        assert res.status_code == 200
        data = res.json()
        assert len(data["recalled_memories"]) > 0
        assert data["hindsight_diagnosis"]["risk_score"] >= 70
