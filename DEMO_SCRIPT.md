# DeployMind — 60-Second Live Hackathon Demo Script

> **Goal:** Show judges the unmistakable leap from a **stateless generic LLM** to a **Hindsight-powered Principal SRE agent** in under 60 seconds.

---

## Pre-Demo Checklist (Before Judges Arrive)
1. Backend running at `http://localhost:8000` (`GET /api/health` shows Hindsight `LIVE` and Groq configured).
2. Frontend Mission Control open at `http://localhost:5173`.
3. Click **`Reset Memory`** / **`Day 1: Cold Start`** so the bank starts completely empty (`0` memories).
4. Ensure **Scenario A (`PR #418: Increase payment-gateway DB pool & update k8s memory limits`)** is selected in the left pane with **"Compare vs. Stateless Generic LLM"** checked.

---

## 0:00 – 0:15 | The Cold-Start Baseline (Day 1)
- **Say:** *"Every DevOps team suffers repeat outages because CI/CD agents are stateless. Watch what happens on Day 1 with an empty Hindsight bank when PR #418 bumps `payment-gateway` HikariCP pool to 55, drops Kubernetes memory to 512Mi with 85% JVM heap, and schedules a Friday index migration."*
- **Action:** Click **Run Pipeline Guardian** (with `Day 1: Cold Start` active).
- **Point out:**
  - Right Pane shows **0 Recalled Memories** and **0 Reflect Rules**.
  - Center Pane gives generic textbook advice (*"Monitor staging / check metrics"*)—it has no idea our RDS instance caps at `max_connections=200` or that Fridays cause lock timeouts.

---

## 0:15 – 0:35 | Time-Travel to Week 6 (20 Deployments + `Reflect`)
- **Say:** *"Now let's fast-forward 6 weeks of real CI/CD telemetry—20 incidents across Kubernetes, RDS, Redis TLS, ECR, and Terraform—and run Hindsight `reflect`."*
- **Action:**
  1. Click **`Week 6: 20 Runs + Reflect`** in the top bar (wait for `LIVE (20)` badge).
  2. Click **Run Pipeline Guardian** on the exact same PR #418.
- **Point out:**
  - **Center Split View:** Stateless LLM stays generic (~35–50 risk), while **With Hindsight Memory** jumps to **CRITICAL (90+)**!
  - It cites exact historical incidents (`DM-001` RDS `max_connections=200` shared with `checkout-worker`, `DM-006` OOMKilled 512Mi/85% heap, `DM-005`/`DM-011`/`DM-018` Friday lock timeouts) and outputs the exact `kubectl rollout undo` command and rollout checklist.
  - **Right Pane (`Recalled` + `Reflect` tabs):** Show live TEMPR similarity scores and Hindsight's synthesized SRE rules.

---

## 0:35 – 0:50 | Live Failure Triage (Scenario B)
- **Say:** *"DeployMind also triages live build failures in seconds."*
- **Action:** Click **Scenario B (`Build #892: checkout-worker CrashLoopBackOff`)** -> **Run Pipeline Guardian**.
- **Point out:** It immediately recalls `DM-002` (staging Redis lacks TLS while prod ElastiCache requires `REDIS_TLS_ENABLED=true`) and provides the exact `kubectl set env deployment/checkout-worker REDIS_TLS_ENABLED=true -n prod` fix.

---

## 0:50 – 1:00 | Closed-Loop Learning (`Retain`)
- **Say:** *"And every time an engineer resolves an incident or adds a new rule, DeployMind retains it into Hindsight so the entire org never hits that outage twice."*
- **Action:** Click **Resolve & Retain to Memory** -> enter note *"Verified ElastiCache TLS policy in prod-ap-south-1"* -> click **Save to Hindsight** -> switch right pane to **Retain** tab to show live `RETAINED` confirmation.
