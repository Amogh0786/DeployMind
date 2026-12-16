"""Typed Pydantic schemas for DeployMind API, Hindsight memories, and Groq outputs."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field


class PipelineEventType(str, Enum):
    PRE_DEPLOY_DIFF = "pre_deploy_diff"
    BUILD_FAILURE_LOG = "build_failure_log"
    CUSTOM_INPUT = "custom_input"


class DemoStage(str, Enum):
    DAY_1 = "day_1"
    WEEK_2 = "week_2"
    WEEK_6 = "week_6"


class MemoryType(str, Enum):
    WORLD_FACT = "world_fact"
    EXPERIENCE = "experience"
    OBSERVATION = "observation"
    OPINION = "opinion"


class DeploymentRecord(BaseModel):
    """Structured historical CI/CD deployment incident or healthy release."""

    id: str
    timestamp: str
    service: str
    environment: str
    commit_sha: str
    pr_number: int
    pr_title: str
    author: str
    pipeline_stage: str
    changed_files: list[str]
    symptom: str
    root_cause: str
    resolution: str
    rollback_command: str
    outcome: Literal["failed", "rolled_back", "mitigated", "succeeded"]
    severity: Literal["critical", "high", "medium", "low"]
    tags: list[str] = Field(default_factory=list)
    raw_log_snippet: str = ""

    def to_operational_memory_text(self) -> str:
        """Format as structured operational memory instead of noisy raw logs."""
        files_str = ", ".join(self.changed_files) if self.changed_files else "unspecified"
        return (
            f"[INCIDENT {self.id} | {self.timestamp}] "
            f"Service: {self.service} ({self.environment}) | "
            f"Commit: {self.commit_sha} (PR #{self.pr_number}: {self.pr_title}) | "
            f"Stage: {self.pipeline_stage} | Changed Files: {files_str} | "
            f"Symptom: {self.symptom} | Root Cause: {self.root_cause} | "
            f"Resolution: {self.resolution} | Rollback/Fix Cmd: {self.rollback_command} | "
            f"Outcome: {self.outcome} (Severity: {self.severity})"
        )


class AnalyzeRequest(BaseModel):
    """Incoming PR diff, CI/CD failure log, or custom input to analyze."""

    scenario_id: str | None = None
    event_type: PipelineEventType = PipelineEventType.PRE_DEPLOY_DIFF
    service: str = Field(..., min_length=1)
    environment: str = Field(default="prod-ap-south-1")
    pr_title: str = Field(default="")
    commit_sha: str = Field(default="HEAD")
    changed_files: list[str] = Field(default_factory=list)
    diff_or_log: str = Field(..., min_length=5)
    include_stateless_comparison: bool = True


class RecalledMemory(BaseModel):
    """A single memory retrieved from Hindsight TEMPR recall."""

    memory_id: str = ""
    text: str
    memory_type: str = "experience"
    relevance_score: float = Field(default=0.0, ge=0.0, le=1.0)
    timestamp: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class ReflectSynthesis(BaseModel):
    """High-level SRE pattern synthesized by Hindsight reflect."""

    summary: str
    rules: list[str] = Field(default_factory=list)
    source: Literal["hindsight_reflect", "local_fallback", "empty"] = "hindsight_reflect"
    latency_ms: float = 0.0


class AgentDiagnosis(BaseModel):
    """Structured risk & root-cause report produced by Groq LLM."""

    risk_score: int = Field(..., ge=0, le=100)
    risk_level: Literal["CRITICAL", "HIGH", "MEDIUM", "LOW"]
    predicted_failure_mode: str
    root_cause_hypothesis: str
    evidence_citations: list[str] = Field(default_factory=list)
    recommended_fix: str
    rollback_command: str
    rollout_checklist: list[str] = Field(default_factory=list)
    confidence_reasoning: str
    model_used: str = "openai/gpt-oss-120b"
    fallback_triggered: bool = False


class AnalyzeResponse(BaseModel):
    """Full response returned to the Mission Control dashboard."""

    analysis_id: str
    analyzed_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    service: str
    environment: str
    event_type: PipelineEventType
    current_stage: DemoStage
    memory_count_in_bank: int

    hindsight_diagnosis: AgentDiagnosis
    stateless_diagnosis: AgentDiagnosis | None = None

    recalled_memories: list[RecalledMemory] = Field(default_factory=list)
    reflection: ReflectSynthesis
    hindsight_live: bool = False
    recall_latency_ms: float = 0.0
    warnings: list[str] = Field(default_factory=list)


class RetainIncidentRequest(BaseModel):
    """Request to persist a resolved incident, override, or new SRE rule to Hindsight."""

    service: str = Field(..., min_length=1)
    environment: str = Field(default="prod-ap-south-1")
    commit_sha: str = Field(default="manual-override")
    pipeline_stage: str = Field(default="post-mortem")
    symptom: str = Field(..., min_length=3)
    root_cause: str = Field(..., min_length=3)
    resolution: str = Field(..., min_length=3)
    rollback_command: str = Field(default="")
    outcome: Literal["failed", "rolled_back", "mitigated", "override_approved", "rule_learned"] = "mitigated"
    engineer_note: str = Field(default="")
    changed_files: list[str] = Field(default_factory=list)


class RetainStreamEntry(BaseModel):
    """Confirmation entry displayed in the UI Retain Stream."""

    event_id: str
    timestamp: str
    service: str
    environment: str
    outcome: str
    summary: str
    persisted_to_hindsight: bool
    bank_id: str


class StageTransitionRequest(BaseModel):
    stage: DemoStage


class StageStatusResponse(BaseModel):
    stage: DemoStage
    stage_label: str
    description: str
    retained_count: int
    hindsight_connected: bool
    hindsight_mode: Literal["cloud_live", "unconfigured_error", "degraded_local_cache"]
    bank_id: str
    reflection: ReflectSynthesis
    recent_retain_stream: list[RetainStreamEntry] = Field(default_factory=list)
    seeded_records: list[DeploymentRecord] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    hindsight_configured: bool
    hindsight_reachable: bool
    hindsight_url: str
    bank_id: str
    groq_configured: bool
    primary_model: str
    fallback_model: str
    active_stage: DemoStage
    retained_count: int
    details: str = ""


class ScenarioTemplate(BaseModel):
    id: str
    title: str
    subtitle: str
    badge: str
    event_type: PipelineEventType
    service: str
    environment: str
    pr_title: str
    commit_sha: str
    changed_files: list[str]
    diff_or_log: str
