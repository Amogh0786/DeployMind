"""Hindsight persistent memory wrapper using hindsight-client + direct REST fallback."""

from __future__ import annotations

import logging
import time
import uuid
from datetime import datetime, timezone
from typing import Any

import httpx
from hindsight_client import Hindsight

from backend.config import Settings
from backend.schemas import (
    DemoStage,
    DeploymentRecord,
    RecalledMemory,
    ReflectSynthesis,
    RetainIncidentRequest,
    RetainStreamEntry,
)
from backend.seed_data import DEPLOYMENT_HISTORY

logger = logging.getLogger("deploymind.memory")

BANK_MISSION = (
    "You are the persistent SRE operational memory for DeployMind, a CI/CD Deployment Pipeline Guardian. "
    "Extract and organize microservice deployment incidents, infrastructure quirks, environment parity gaps, "
    "database/connection limits, IAM/KMS requirements, and exact rollback commands."
)

REFLECT_MISSION = (
    "Synthesize cross-deployment engineering rules, recurring failure triggers (e.g. Friday deployments, "
    "HikariCP vs RDS max_connections, Redis TLS parity, ECR immutable digests, Terraform state locks, "
    "KMS permissions, ArgoCD sync drift), and multi-service coupling risks."
)


class HindsightMemoryService:
    """Wrapper around Vectorize Hindsight (SDK primary + REST fallback)."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._client: Hindsight | None = None
        self.active_stage: DemoStage = DemoStage.DAY_1
        self.seeded_records: list[DeploymentRecord] = []
        self.retain_stream: list[RetainStreamEntry] = []
        self.cached_reflection: ReflectSynthesis = ReflectSynthesis(
            summary="Memory bank is empty (Day 1 Cold Start). No historical deployment patterns have been learned yet.",
            rules=[],
            source="empty",
        )
        self.last_hindsight_ok: bool = False

    def _get_client(self) -> Hindsight | None:
        if not self.settings.has_hindsight_credentials:
            return None
        if self._client is None:
            self._client = Hindsight(
                base_url=self.settings.hindsight_api_url.rstrip("/"),
                api_key=self.settings.hindsight_api_key.strip(),
                timeout=60.0,
            )
        return self._client

    async def close(self) -> None:
        if self._client is not None:
            try:
                await self._client.aclose()
            except Exception:
                pass
            self._client = None

    def _rest_headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.settings.hindsight_api_key.strip()}",
            "Content-Type": "application/json",
        }

    def _rest_base(self) -> str:
        base = self.settings.hindsight_api_url.rstrip("/")
        if base.endswith("/v1/default"):
            return base
        return f"{base}/v1/default"

    async def ping(self) -> tuple[bool, str]:
        """Verify Hindsight API reachability and authentication."""
        if not self.settings.has_hindsight_credentials:
            self.last_hindsight_ok = False
            return False, "HINDSIGHT_API_KEY is not configured in environment."

        client = self._get_client()
        assert client is not None
        try:
            await client.alist_memories(bank_id=self.settings.hindsight_bank_id, limit=1)
            self.last_hindsight_ok = True
            return True, f"Connected to Hindsight bank '{self.settings.hindsight_bank_id}'"
        except Exception as exc:
            # Try bank creation or GET /banks fallback
            try:
                async with httpx.AsyncClient(timeout=15.0) as http:
                    resp = await http.get(
                        f"{self._rest_base()}/banks",
                        headers=self._rest_headers(),
                    )
                    if resp.status_code < 400:
                        self.last_hindsight_ok = True
                        return True, f"Connected to Hindsight ({self.settings.hindsight_api_url})"
                    self.last_hindsight_ok = False
                    return False, f"Hindsight HTTP {resp.status_code}: {resp.text[:180]}"
            except Exception as rest_exc:
                self.last_hindsight_ok = False
                return False, f"Hindsight unreachable: {exc} | REST: {rest_exc}"

    async def ensure_bank(self) -> tuple[bool, str | None]:
        """Ensure the configured memory bank exists with SRE retention & reflection missions."""
        if not self.settings.has_hindsight_credentials:
            return False, "HINDSIGHT_API_KEY is missing."
        client = self._get_client()
        assert client is not None
        try:
            await client.acreate_bank(
                bank_id=self.settings.hindsight_bank_id,
                name="DeployMind CI/CD Guardian",
                mission=BANK_MISSION,
                retain_mission=BANK_MISSION,
                reflect_mission=REFLECT_MISSION,
                enable_observations=True,
                enable_text_search=True,
                enable_temporal_retrieval=True,
                enable_graph_retrieval=True,
            )
            self.last_hindsight_ok = True
            return True, None
        except Exception as exc:
            logger.warning("create_bank warning (may already exist): %s", exc)
            return True, None

    async def reset_bank(self) -> tuple[bool, list[str]]:
        """Wipe and recreate the Hindsight memory bank for Day 1 Cold Start."""
        warnings: list[str] = []
        self.active_stage = DemoStage.DAY_1
        self.seeded_records = []
        self.retain_stream = []
        self.cached_reflection = ReflectSynthesis(
            summary="Memory bank reset (Day 1 Cold Start). Zero historical incidents retained.",
            rules=[],
            source="empty",
        )

        if not self.settings.has_hindsight_credentials:
            warnings.append("HINDSIGHT_API_KEY not set — cannot wipe remote Hindsight bank.")
            return False, warnings

        client = self._get_client()
        assert client is not None
        try:
            try:
                await client.adelete_bank(bank_id=self.settings.hindsight_bank_id)
            except Exception as del_exc:
                # 404 is expected if bank didn't exist yet
                if "404" not in str(del_exc).lower() and "not found" not in str(del_exc).lower():
                    logger.info("adelete_bank returned: %s", del_exc)
            await self.ensure_bank()
            self.last_hindsight_ok = True
            return True, warnings
        except Exception as exc:
            self.last_hindsight_ok = False
            warnings.append(f"Failed to reset Hindsight bank via SDK: {exc}")
            return False, warnings

    async def retain_deployment_event(
        self,
        *,
        content: str,
        service: str,
        environment: str,
        commit_sha: str,
        pipeline_stage: str,
        outcome: str,
        timestamp: str | None = None,
        document_id: str | None = None,
        tags: list[str] | None = None,
        summary_label: str | None = None,
    ) -> RetainStreamEntry:
        """Persist a structured operational incident or override into Hindsight."""
        event_ts = timestamp or datetime.now(timezone.utc).isoformat()
        event_id = f"ret-{uuid.uuid4().hex[:8]}"
        metadata = {
            "service": str(service),
            "environment": str(environment),
            "commit_sha": str(commit_sha),
            "pipeline_stage": str(pipeline_stage),
            "outcome": str(outcome),
            "timestamp": str(event_ts),
        }
        all_tags = sorted(set((tags or []) + [service, environment, outcome]))
        context = f"CI/CD deployment event for {service} in {environment} ({pipeline_stage})"

        persisted = False
        if self.settings.has_hindsight_credentials:
            client = self._get_client()
            assert client is not None
            try:
                await self.ensure_bank()
                await client.aretain(
                    bank_id=self.settings.hindsight_bank_id,
                    content=content,
                    timestamp=event_ts,
                    context=context,
                    document_id=document_id or event_id,
                    metadata=metadata,
                    tags=all_tags,
                    retain_async=False,
                )
                persisted = True
                self.last_hindsight_ok = True
            except Exception as exc:
                logger.warning("SDK aretain failed, trying REST fallback: %s", exc)
                persisted = await self._rest_retain_items(
                    [
                        {
                            "content": content,
                            "timestamp": event_ts,
                            "context": context,
                            "document_id": document_id or event_id,
                            "metadata": metadata,
                            "tags": all_tags,
                        }
                    ]
                )

        entry = RetainStreamEntry(
            event_id=event_id,
            timestamp=event_ts,
            service=service,
            environment=environment,
            outcome=outcome,
            summary=summary_label or content[:160],
            persisted_to_hindsight=persisted,
            bank_id=self.settings.hindsight_bank_id,
        )
        self.retain_stream.insert(0, entry)
        self.retain_stream = self.retain_stream[:30]
        return entry

    async def retain_incident_request(self, req: RetainIncidentRequest) -> RetainStreamEntry:
        """Convert a user-confirmed resolution/override into structured operational memory."""
        files_str = ", ".join(req.changed_files) if req.changed_files else "unspecified"
        ts = datetime.now(timezone.utc).isoformat()
        structured_content = (
            f"[ENGINEER RESOLUTION / RULE | {ts}] "
            f"Service: {req.service} ({req.environment}) | Commit: {req.commit_sha} | "
            f"Stage: {req.pipeline_stage} | Changed Files: {files_str} | "
            f"Symptom: {req.symptom} | Root Cause: {req.root_cause} | "
            f"Resolution: {req.resolution} | Rollback/Fix Cmd: {req.rollback_command or 'N/A'} | "
            f"Outcome: {req.outcome}"
            + (f" | Engineer Note: {req.engineer_note}" if req.engineer_note else "")
        )
        return await self.retain_deployment_event(
            content=structured_content,
            service=req.service,
            environment=req.environment,
            commit_sha=req.commit_sha,
            pipeline_stage=req.pipeline_stage,
            outcome=req.outcome,
            timestamp=ts,
            tags=["engineer-feedback", req.pipeline_stage],
            summary_label=f"{req.service} ({req.outcome}): {req.resolution[:110]}",
        )

    async def _rest_retain_items(self, items: list[dict[str, Any]]) -> bool:
        """Direct REST fallback to POST /v1/default/banks/{bank_id}/memories."""
        if not self.settings.has_hindsight_credentials:
            return False
        url = f"{self._rest_base()}/banks/{self.settings.hindsight_bank_id}/memories"
        try:
            async with httpx.AsyncClient(timeout=60.0) as http:
                resp = await http.post(
                    url,
                    headers=self._rest_headers(),
                    json={"items": items, "async": False},
                )
                if resp.status_code < 400:
                    self.last_hindsight_ok = True
                    return True
                logger.error("REST retain failed %s: %s", resp.status_code, resp.text[:250])
                return False
        except Exception as exc:
            logger.error("REST retain exception: %s", exc)
            return False

    async def seed_stage(self, stage: DemoStage) -> tuple[bool, list[str]]:
        """Transition the Hindsight bank to Day 1 (0), Week 2 (5), or Week 6 (20 + reflect)."""
        warnings: list[str] = []
        reset_ok, reset_warnings = await self.reset_bank()
        warnings.extend(reset_warnings)
        self.active_stage = stage

        if stage == DemoStage.DAY_1:
            return reset_ok, warnings

        target_records = DEPLOYMENT_HISTORY[:5] if stage == DemoStage.WEEK_2 else DEPLOYMENT_HISTORY
        self.seeded_records = list(target_records)

        if not self.settings.has_hindsight_credentials:
            warnings.append("HINDSIGHT_API_KEY is missing — unable to retain seed history into Hindsight Cloud.")
            return False, warnings

        items = [
            {
                "content": rec.to_operational_memory_text(),
                "timestamp": rec.timestamp,
                "context": f"Historical CI/CD incident {rec.id} for {rec.service} ({rec.environment})",
                "document_id": rec.id,
                "metadata": {
                    "service": rec.service,
                    "environment": rec.environment,
                    "commit_sha": rec.commit_sha,
                    "pipeline_stage": rec.pipeline_stage,
                    "outcome": rec.outcome,
                    "timestamp": rec.timestamp,
                },
                "tags": sorted(set(rec.tags + [rec.service, rec.environment, rec.outcome])),
            }
            for rec in target_records
        ]

        batch_ok = False
        client = self._get_client()
        assert client is not None
        try:
            await self.ensure_bank()
            await client.aretain_batch(
                bank_id=self.settings.hindsight_bank_id,
                items=items,
                document_tags=["seed-history", stage.value],
                retain_async=False,
            )
            batch_ok = True
            self.last_hindsight_ok = True
        except Exception as exc:
            logger.warning("SDK aretain_batch failed, trying REST fallback: %s", exc)
            batch_ok = await self._rest_retain_items(items)
            if not batch_ok:
                warnings.append(f"Hindsight retain_batch error: {exc}")

        for rec in reversed(target_records):
            self.retain_stream.insert(
                0,
                RetainStreamEntry(
                    event_id=rec.id,
                    timestamp=rec.timestamp,
                    service=rec.service,
                    environment=rec.environment,
                    outcome=rec.outcome,
                    summary=f"{rec.id} {rec.service}: {rec.symptom[:95]}",
                    persisted_to_hindsight=batch_ok,
                    bank_id=self.settings.hindsight_bank_id,
                ),
            )
        self.retain_stream = self.retain_stream[:30]

        if stage == DemoStage.WEEK_6 and batch_ok:
            reflection, refl_warnings = await self.reflect_pipeline_patterns(
                query=(
                    "Synthesize the top cross-deployment SRE failure patterns, recurring triggers, "
                    "multi-service dependencies, and mandatory pre-deploy safety rules across all retained "
                    "deployments for payment-gateway, checkout-worker, auth-service, and inventory-api."
                )
            )
            self.cached_reflection = reflection
            warnings.extend(refl_warnings)
        elif stage == DemoStage.WEEK_2 and batch_ok:
            reflection, refl_warnings = await self.reflect_pipeline_patterns(
                query=(
                    "Summarize early operational lessons learned from the initial 5 deployment incidents "
                    "(RDS HikariCP limits, Redis TLS parity, ECR immutable digests, Terraform state locks, Friday DB locks)."
                )
            )
            self.cached_reflection = reflection
            warnings.extend(refl_warnings)

        return batch_ok, warnings

    async def recall_deployment_context(
        self,
        *,
        service: str,
        environment: str,
        changed_files: list[str],
        diff_or_log: str,
        limit: int = 8,
    ) -> tuple[list[RecalledMemory], bool, float, list[str]]:
        """Query Hindsight TEMPR recall for matching incidents, configs, and failure signatures."""
        warnings: list[str] = []
        if not self.settings.has_hindsight_credentials:
            return [], False, 0.0, ["HINDSIGHT_API_KEY is not configured; Hindsight recall skipped."]

        if self.active_stage == DemoStage.DAY_1 and not self.retain_stream and not self.seeded_records:
            # Still query Hindsight in case bank has user-retained items; if empty it naturally returns [].
            pass

        files_part = ", ".join(changed_files[:6]) if changed_files else "none"
        snippet = " ".join(diff_or_log.strip().splitlines()[:14])[:600]
        query = (
            f"CI/CD deployment analysis for service={service} environment={environment}. "
            f"Modified files: {files_part}. "
            f"Error or diff signature: {snippet}"
        )

        started = time.perf_counter()
        client = self._get_client()
        assert client is not None
        try:
            resp = await client.arecall(
                bank_id=self.settings.hindsight_bank_id,
                query=query,
                max_tokens=3072,
                budget="mid",
                include_entities=True,
            )
            elapsed_ms = round((time.perf_counter() - started) * 1000, 1)
            recalled: list[RecalledMemory] = []
            for r in (resp.results or [])[:limit]:
                score_val = 0.0
                if getattr(r, "scores", None) is not None:
                    raw_score = (
                        getattr(r.scores, "final", None)
                        or getattr(r.scores, "reranker", None)
                        or getattr(r.scores, "semantic", None)
                        or getattr(r.scores, "keyword", None)
                        or 0.0
                    )
                    score_val = max(0.0, min(1.0, float(raw_score)))
                ts = (
                    getattr(r, "occurred_start", None)
                    or getattr(r, "mentioned_at", None)
                    or (r.metadata or {}).get("timestamp")
                )
                recalled.append(
                    RecalledMemory(
                        memory_id=str(getattr(r, "id", "") or ""),
                        text=str(getattr(r, "text", "") or ""),
                        memory_type=str(getattr(r, "type", "experience") or "experience"),
                        relevance_score=round(score_val, 3),
                        timestamp=str(ts) if ts else None,
                        metadata=dict(getattr(r, "metadata", None) or {}),
                    )
                )
            self.last_hindsight_ok = True
            return recalled, True, elapsed_ms, warnings
        except Exception as exc:
            logger.warning("SDK arecall failed, trying REST fallback: %s", exc)
            return await self._rest_recall(query=query, limit=limit, started=started, sdk_error=str(exc))

    async def _rest_recall(
        self,
        *,
        query: str,
        limit: int,
        started: float,
        sdk_error: str,
    ) -> tuple[list[RecalledMemory], bool, float, list[str]]:
        url = f"{self._rest_base()}/banks/{self.settings.hindsight_bank_id}/memories/recall"
        try:
            async with httpx.AsyncClient(timeout=30.0) as http:
                resp = await http.post(
                    url,
                    headers=self._rest_headers(),
                    json={"query": query, "max_tokens": 3072, "budget": "mid"},
                )
                elapsed_ms = round((time.perf_counter() - started) * 1000, 1)
                if resp.status_code >= 400:
                    self.last_hindsight_ok = False
                    return [], False, elapsed_ms, [f"Hindsight recall failed (SDK: {sdk_error} | REST {resp.status_code})"]
                payload = resp.json()
                recalled: list[RecalledMemory] = []
                for item in (payload.get("results") or [])[:limit]:
                    scores = item.get("scores") or {}
                    raw_score = scores.get("final") or scores.get("reranker") or scores.get("semantic") or 0.0
                    recalled.append(
                        RecalledMemory(
                            memory_id=str(item.get("id", "")),
                            text=str(item.get("text", "")),
                            memory_type=str(item.get("type", "experience")),
                            relevance_score=round(max(0.0, min(1.0, float(raw_score))), 3),
                            timestamp=item.get("occurred_start") or item.get("mentioned_at"),
                            metadata=item.get("metadata") or {},
                        )
                    )
                self.last_hindsight_ok = True
                return recalled, True, elapsed_ms, []
        except Exception as rest_exc:
            elapsed_ms = round((time.perf_counter() - started) * 1000, 1)
            self.last_hindsight_ok = False
            return [], False, elapsed_ms, [f"Hindsight recall unreachable: {sdk_error} | {rest_exc}"]

    async def reflect_pipeline_patterns(
        self,
        *,
        query: str,
        context: str | None = None,
    ) -> tuple[ReflectSynthesis, list[str]]:
        """Synthesize cross-deployment SRE lessons using Hindsight reflect."""
        warnings: list[str] = []
        if not self.settings.has_hindsight_credentials:
            return (
                ReflectSynthesis(
                    summary="HINDSIGHT_API_KEY not configured — cannot run Hindsight reflect.",
                    rules=[],
                    source="empty",
                ),
                ["HINDSIGHT_API_KEY is not configured; Hindsight reflect skipped."],
            )

        started = time.perf_counter()
        client = self._get_client()
        assert client is not None
        try:
            resp = await client.areflect(
                bank_id=self.settings.hindsight_bank_id,
                query=query,
                budget="mid",
                context=context or "Provide concise numbered SRE rules grounded in retained deployment evidence.",
                include_facts=True,
            )
            elapsed_ms = round((time.perf_counter() - started) * 1000, 1)
            text = (getattr(resp, "text", None) or "").strip()
            rules = _extract_rules_from_text(text)
            self.last_hindsight_ok = True
            synthesis = ReflectSynthesis(
                summary=text or "No cross-deployment patterns synthesized yet (memory bank empty).",
                rules=rules,
                source="hindsight_reflect" if text else "empty",
                latency_ms=elapsed_ms,
            )
            self.cached_reflection = synthesis
            return synthesis, warnings
        except Exception as exc:
            logger.warning("SDK areflect failed, trying REST fallback: %s", exc)
            return await self._rest_reflect(query=query, context=context, started=started, sdk_error=str(exc))

    async def _rest_reflect(
        self,
        *,
        query: str,
        context: str | None,
        started: float,
        sdk_error: str,
    ) -> tuple[ReflectSynthesis, list[str]]:
        url = f"{self._rest_base()}/banks/{self.settings.hindsight_bank_id}/reflect"
        try:
            async with httpx.AsyncClient(timeout=45.0) as http:
                resp = await http.post(
                    url,
                    headers=self._rest_headers(),
                    json={
                        "query": query,
                        "budget": "mid",
                        "context": context or "Synthesize concise numbered SRE rules.",
                    },
                )
                elapsed_ms = round((time.perf_counter() - started) * 1000, 1)
                if resp.status_code >= 400:
                    self.last_hindsight_ok = False
                    return (
                        ReflectSynthesis(
                            summary=f"Hindsight reflect unavailable ({resp.status_code}).",
                            rules=[],
                            source="empty",
                            latency_ms=elapsed_ms,
                        ),
                        [f"Hindsight reflect failed (SDK: {sdk_error} | REST {resp.status_code})"],
                    )
                text = (resp.json().get("text") or "").strip()
                rules = _extract_rules_from_text(text)
                self.last_hindsight_ok = True
                synthesis = ReflectSynthesis(
                    summary=text or "No cross-deployment patterns synthesized yet.",
                    rules=rules,
                    source="hindsight_reflect" if text else "empty",
                    latency_ms=elapsed_ms,
                )
                self.cached_reflection = synthesis
                return synthesis, []
        except Exception as rest_exc:
            elapsed_ms = round((time.perf_counter() - started) * 1000, 1)
            self.last_hindsight_ok = False
            return (
                ReflectSynthesis(
                    summary="Hindsight reflect unreachable.",
                    rules=[],
                    source="empty",
                    latency_ms=elapsed_ms,
                ),
                [f"Hindsight reflect unreachable: {sdk_error} | {rest_exc}"],
            )

    async def get_bank_memory_count(self) -> int:
        """Fetch live memory unit count from Hindsight bank if reachable."""
        if not self.settings.has_hindsight_credentials:
            return len(self.seeded_records)
        client = self._get_client()
        assert client is not None
        try:
            res = await client.alist_memories(bank_id=self.settings.hindsight_bank_id, limit=1)
            total = getattr(res, "total", None)
            if total is not None:
                self.last_hindsight_ok = True
                return int(total)
        except Exception:
            pass
        return len(self.seeded_records) + sum(
            1 for r in self.retain_stream if r.persisted_to_hindsight and not r.event_id.startswith("DM-")
        )


def _extract_rules_from_text(text: str) -> list[str]:
    """Extract bulleted or numbered SRE rules from a reflect synthesis response."""
    if not text:
        return []
    rules: list[str] = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line[0] in ("-", "*", "•") or (len(line) > 2 and line[0].isdigit() and line[1] in (".", ")")):
            cleaned = line.lstrip("-*•0123456789.) ").strip()
            if len(cleaned) > 15:
                rules.append(cleaned)
    if not rules:
        sentences = [s.strip() for s in text.split(". ") if len(s.strip()) > 20]
        rules = [s.rstrip(".") + "." for s in sentences[:5]]
    return rules[:6]
