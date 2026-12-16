"""Resilient Groq LLM orchestration for DeployMind with model fallback and strict JSON parsing."""

from __future__ import annotations

import asyncio
import json
import logging
import re
from typing import Any

from groq import AsyncGroq

from backend.config import Settings
from backend.schemas import (
    AgentDiagnosis,
    AnalyzeRequest,
    RecalledMemory,
    ReflectSynthesis,
)

logger = logging.getLogger("deploymind.agent")

JSON_SCHEMA_INSTRUCTIONS = """Return ONLY valid JSON matching this exact schema (no markdown, no extra keys):
{
  "risk_score": <integer 0-100>,
  "risk_level": "<CRITICAL | HIGH | MEDIUM | LOW>",
  "predicted_failure_mode": "<short specific failure mode title>",
  "root_cause_hypothesis": "<concise technical analysis>",
  "evidence_citations": ["<specific incident ID, commit SHA, or pattern cited>"],
  "recommended_fix": "<exact code/config/infra fix>",
  "rollback_command": "<exact kubectl/helm/terraform/aws rollback or mitigation CLI command>",
  "rollout_checklist": ["<concrete pre-deploy verification step>"],
  "confidence_reasoning": "<why this risk score and confidence level apply>"
}"""


class GroqAgentService:
    """Orchestrates deployment risk prediction & root-cause triage via Groq API."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._client: AsyncGroq | None = None

    def _get_client(self) -> AsyncGroq:
        if not self.settings.has_groq_credentials:
            raise ValueError("GROQ_API_KEY is not configured in environment.")
        if self._client is None:
            self._client = AsyncGroq(
                api_key=self.settings.groq_api_key.strip(),
                base_url="https://api.groq.com",
                timeout=45.0,
            )
        return self._client

    async def diagnose_with_hindsight(
        self,
        *,
        req: AnalyzeRequest,
        recalled_memories: list[RecalledMemory],
        reflection: ReflectSynthesis,
    ) -> AgentDiagnosis:
        """Analyze deployment diff/log grounded in Hindsight recall + reflect wisdom."""
        memories_block = self._format_recalled_memories(recalled_memories)
        reflect_block = self._format_reflection(reflection)
        has_memory = len(recalled_memories) > 0 or bool(reflection.rules)

        system_prompt = (
            "You are DeployMind, a Principal SRE & CI/CD Deployment Pipeline Guardian powered by Hindsight persistent memory.\n"
            "Your job is to predict deployment failures BEFORE production release or diagnose live CI/CD failures.\n"
            "CRITICAL GROUNDING RULES:\n"
            "1. If Hindsight memories or synthesized SRE rules are provided below, you MUST inspect them carefully, "
            "cite exact incident IDs (e.g., DM-001), commit SHAs, environment parity quirks, multi-service coupling, "
            "and past exact fixes/rollback commands in `evidence_citations`, `recommended_fix`, and `rollback_command`.\n"
            "2. If Hindsight memory is EMPTY (Cold Start), do NOT invent fake past incidents or incident IDs—state clearly "
            "in `confidence_reasoning` and `evidence_citations` that no historical telemetry was available in Hindsight yet, "
            "and provide general best-practice guidance.\n"
            f"\n{JSON_SCHEMA_INSTRUCTIONS}"
        )

        user_prompt = (
            f"=== INCOMING CI/CD EVENT ===\n"
            f"Event Type: {req.event_type.value}\n"
            f"Service: {req.service}\n"
            f"Environment: {req.environment}\n"
            f"PR / Build Title: {req.pr_title or 'N/A'}\n"
            f"Commit SHA: {req.commit_sha}\n"
            f"Changed Files: {', '.join(req.changed_files) if req.changed_files else 'unspecified'}\n\n"
            f"--- DIFF OR LOG PAYLOAD ---\n{req.diff_or_log}\n\n"
            f"=== HINDSIGHT RECALLED MEMORIES ({len(recalled_memories)} hits) ===\n{memories_block}\n\n"
            f"=== HINDSIGHT REFLECT SYNTHESIS (CROSS-DEPLOYMENT WISDOM) ===\n{reflect_block}\n\n"
            f"Memory Available: {'YES' if has_memory else 'NO (EMPTY COLD-START BANK)'}."
        )

        return await self._call_groq_with_fallback(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            default_citations=[] if not has_memory else ["Hindsight Operational Memory"],
        )

    async def diagnose_stateless(self, *, req: AnalyzeRequest) -> AgentDiagnosis:
        """Baseline stateless LLM analysis with zero Hindsight memory (for side-by-side comparison)."""
        system_prompt = (
            "You are a stateless DevOps assistant with NO access to historical deployment records, "
            "RDS capacity limits, environment parity quirks, or past post-mortems for this company.\n"
            "Analyze ONLY the raw diff or log below using general textbook knowledge. "
            "Do NOT claim to know internal RDS max_connections, specific past incident IDs, or company policies.\n"
            f"\n{JSON_SCHEMA_INSTRUCTIONS}"
        )
        user_prompt = (
            f"Event Type: {req.event_type.value}\n"
            f"Service: {req.service}\n"
            f"Environment: {req.environment}\n"
            f"PR / Build Title: {req.pr_title or 'N/A'}\n"
            f"Changed Files: {', '.join(req.changed_files) if req.changed_files else 'unspecified'}\n\n"
            f"--- DIFF OR LOG PAYLOAD ---\n{req.diff_or_log}"
        )
        return await self._call_groq_with_fallback(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            default_citations=["No historical context (Stateless LLM)"],
        )

    async def _call_groq_with_fallback(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        default_citations: list[str],
    ) -> AgentDiagnosis:
        """Execute Groq completion with exponential backoff and primary -> fallback model failover."""
        client = self._get_client()
        models = [self.settings.groq_primary_model, self.settings.groq_fallback_model]
        last_error: Exception | None = None

        for idx, model_name in enumerate(models):
            fallback_triggered = idx > 0
            for attempt in range(3):
                try:
                    kwargs: dict[str, Any] = {
                        "model": model_name,
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_prompt},
                        ],
                        "temperature": 0.15,
                        "max_tokens": 1600,
                    }
                    # Use json_object response_format on primary attempt; omit if model rejects it
                    if attempt == 0:
                        kwargs["response_format"] = {"type": "json_object"}

                    completion = await client.chat.completions.create(**kwargs)
                    raw_content = completion.choices[0].message.content or ""
                    parsed = _parse_diagnosis_json(raw_content)
                    return _validate_diagnosis(
                        parsed=parsed,
                        model_used=model_name,
                        fallback_triggered=fallback_triggered,
                        default_citations=default_citations,
                    )
                except Exception as exc:
                    last_error = exc
                    logger.warning(
                        "Groq call failed (model=%s attempt=%d/3): %s",
                        model_name,
                        attempt + 1,
                        exc,
                    )
                    if attempt < 2:
                        await asyncio.sleep(0.8 * (2**attempt))

        raise RuntimeError(f"All Groq models failed ({models}): {last_error}")

    @staticmethod
    def _format_recalled_memories(memories: list[RecalledMemory]) -> str:
        if not memories:
            return "(No memories retrieved — Hindsight bank is empty for this query.)"
        lines = []
        for i, m in enumerate(memories, start=1):
            lines.append(
                f"{i}. [type={m.memory_type} | score={m.relevance_score:.3f} | ts={m.timestamp or 'n/a'}] {m.text}"
            )
        return "\n".join(lines)

    @staticmethod
    def _format_reflection(reflection: ReflectSynthesis) -> str:
        if reflection.source == "empty" and not reflection.rules:
            return "(No cross-deployment reflection rules synthesized yet.)"
        rules_str = "\n".join(f"- {r}" for r in reflection.rules) if reflection.rules else "(No explicit rule bullets)"
        return f"Summary: {reflection.summary}\nSynthesized Rules:\n{rules_str}"


def _parse_diagnosis_json(raw_text: str) -> dict[str, Any]:
    """Strip <think> blocks / markdown fences and parse structured JSON safely."""
    cleaned = re.sub(r"<think>.*?</think>", "", raw_text, flags=re.DOTALL).strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)

    try:
        data = json.loads(cleaned)
        if isinstance(data, dict):
            return data
    except json.JSONDecodeError:
        pass

    # Extract outermost JSON object if extra prose surrounds it
    match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
    if match:
        data = json.loads(match.group(0))
        if isinstance(data, dict):
            return data

    raise ValueError(f"Could not parse JSON from Groq response: {raw_text[:240]}")


def _validate_diagnosis(
    *,
    parsed: dict[str, Any],
    model_used: str,
    fallback_triggered: bool,
    default_citations: list[str],
) -> AgentDiagnosis:
    """Coerce and validate parsed LLM JSON into strict AgentDiagnosis schema."""
    raw_score = parsed.get("risk_score", 50)
    try:
        score = max(0, min(100, int(round(float(raw_score)))))
    except (TypeError, ValueError):
        score = 50

    level = str(parsed.get("risk_level", "")).upper().strip()
    if level not in ("CRITICAL", "HIGH", "MEDIUM", "LOW"):
        if score >= 80:
            level = "CRITICAL"
        elif score >= 60:
            level = "HIGH"
        elif score >= 30:
            level = "MEDIUM"
        else:
            level = "LOW"

    citations = parsed.get("evidence_citations")
    if not isinstance(citations, list):
        citations = [str(citations)] if citations else default_citations
    citations = [str(c).strip() for c in citations if str(c).strip()] or default_citations

    checklist = parsed.get("rollout_checklist")
    if not isinstance(checklist, list):
        checklist = [str(checklist)] if checklist else []
    checklist = [str(item).strip() for item in checklist if str(item).strip()]

    return AgentDiagnosis(
        risk_score=score,
        risk_level=level,  # type: ignore[arg-type]
        predicted_failure_mode=str(parsed.get("predicted_failure_mode") or "Unspecified pipeline risk").strip(),
        root_cause_hypothesis=str(parsed.get("root_cause_hypothesis") or "No hypothesis returned.").strip(),
        evidence_citations=citations,
        recommended_fix=str(parsed.get("recommended_fix") or "Review diff and staging metrics before deploying.").strip(),
        rollback_command=str(parsed.get("rollback_command") or "kubectl rollout undo deployment/<service> -n prod").strip(),
        rollout_checklist=checklist,
        confidence_reasoning=str(parsed.get("confidence_reasoning") or "Evaluated from available context.").strip(),
        model_used=model_used,
        fallback_triggered=fallback_triggered,
    )
