"""Synthetic 6-week CI/CD deployment history and interactive judge scenarios."""

from __future__ import annotations

from backend.schemas import DeploymentRecord, PipelineEventType, ScenarioTemplate

# 20 realistic deployment incidents & mitigations across 6 weeks and 4 microservices.
# First 5 records = Week 2 stage. All 20 records = Week 6 stage.
DEPLOYMENT_HISTORY: list[DeploymentRecord] = [
    DeploymentRecord(
        id="DM-001",
        timestamp="2026-11-05T14:22:00Z",
        service="payment-gateway",
        environment="prod-ap-south-1",
        commit_sha="a8f31c2",
        pr_number=312,
        pr_title="Scale HikariCP pool for Diwali traffic",
        author="r.mehta",
        pipeline_stage="post-deploy-canary",
        changed_files=[
            "services/payment-gateway/src/main/resources/application-prod.yml",
            "k8s/payment-gateway/deployment.yaml",
        ],
        symptom="502 Bad Gateway across /v2/charges; RDS PostgreSQLFATAL: remaining connection slots are reserved for superuser",
        root_cause=(
            "PR #312 raised hikari.maximum-pool-size from 18 to 60 across 4 EKS replicas (240 total connections), "
            "exceeding RDS db.r6g.large max_connections=200 shared with checkout-worker."
        ),
        resolution="Reverted hikari.maximum-pool-size to 20 per pod (80 max) and routed read queries via RDS Proxy / PgBouncer.",
        rollback_command="kubectl rollout undo deployment/payment-gateway -n prod && helm rollback payment-gateway 47 -n prod",
        outcome="rolled_back",
        severity="critical",
        tags=["rds", "hikari", "connection-pool", "502", "payment-gateway"],
        raw_log_snippet="org.postgresql.util.PSQLException: FATAL: sorry, too many clients already (max_connections=200)",
    ),
    DeploymentRecord(
        id="DM-002",
        timestamp="2026-11-07T09:40:00Z",
        service="checkout-worker",
        environment="prod-ap-south-1",
        commit_sha="c41d90e",
        pr_number=319,
        pr_title="Migrate checkout queue client to ioredis cluster mode",
        author="s.kulkarni",
        pipeline_stage="k8s-rollout",
        changed_files=[
            "services/checkout-worker/src/queue/redis.ts",
            "k8s/checkout-worker/prod-values.yaml",
        ],
        symptom="Pod CrashLoopBackOff (exit code 1) within 8s of startup on prod-ap-south-1 while staging passed",
        root_cause=(
            "Production ElastiCache enforces in-transit TLS on port 6379 while staging Redis does not. "
            "k8s/checkout-worker/prod-values.yaml omitted REDIS_TLS_ENABLED=true, causing ECONNRESET during handshake."
        ),
        resolution="Added REDIS_TLS_ENABLED='true' and REDIS_TLS_REJECT_UNAUTHORIZED='true' to prod SealedSecret and Helm values.",
        rollback_command="kubectl set env deployment/checkout-worker REDIS_TLS_ENABLED=true -n prod && kubectl rollout status deployment/checkout-worker -n prod",
        outcome="mitigated",
        severity="critical",
        tags=["redis", "tls", "crashloopbackoff", "elasticache", "env-parity"],
        raw_log_snippet="Error: Connection is closed. ECONNRESET at TLSSocket.onStreamRead clustercfg.prod-redis.aps1.cache.amazonaws.com:6379",
    ),
    DeploymentRecord(
        id="DM-003",
        timestamp="2026-11-10T11:15:00Z",
        service="auth-service",
        environment="prod-us-east-1",
        commit_sha="7e22b4a",
        pr_number=325,
        pr_title="Patch OAuth2 token refresh jitter",
        author="a.nair",
        pipeline_stage="eks-image-pull",
        changed_files=[
            "services/auth-service/Dockerfile",
            "services/auth-service/src/oauth/refresh.go",
        ],
        symptom="ImagePullBackOff: manifest for 918273645012.dkr.ecr.us-east-1.amazonaws.com/base/node20-alpine:3.18 not found",
        root_cause=(
            "ECR lifecycle policy auto-expired untagged/older mutable base images after 14 days, and auth-service Dockerfile "
            "referenced mutable tag :3.18 instead of an immutable sha256 digest."
        ),
        resolution="Pinned Dockerfile FROM image to immutable sha256 digest and added prod-base-* exemption to terraform/ecr.tf.",
        rollback_command="kubectl rollout undo deployment/auth-service -n prod && aws ecr batch-get-image --repository-name auth-service --image-ids imageTag=stable",
        outcome="rolled_back",
        severity="high",
        tags=["ecr", "imagepullbackoff", "dockerfile", "alpine", "immutable-digest"],
        raw_log_snippet="Failed to pull image ... rpc error: code = NotFound desc = failed to pull and unpack image: manifest unknown",
    ),
    DeploymentRecord(
        id="DM-004",
        timestamp="2026-11-12T16:05:00Z",
        service="inventory-api",
        environment="staging-ap-south-1",
        commit_sha="9b01f77",
        pr_number=331,
        pr_title="Add DynamoDB GSI for SKU warehouse lookup",
        author="v.sharma",
        pipeline_stage="terraform-apply",
        changed_files=[
            ".github/workflows/inventory-infra.yml",
            "terraform/inventory-api/dynamodb.tf",
        ],
        symptom="GitHub Actions job failed with Terraform: Error acquiring the state lock (ConditionalCheckFailedException)",
        root_cause=(
            "Two commits pushed within 40 seconds triggered overlapping GitHub Actions terraform apply runs because "
            "inventory-infra.yml lacked a concurrency group on the tfstate key."
        ),
        resolution="Added concurrency: group: tf-inventory-${{ github.ref }} cancel-in-progress: false and released stale lock after run verification.",
        rollback_command="terraform force-unlock -force 8f4b21c0-7a1d-4e92-9c31-0a9b8c7d6e5f",
        outcome="mitigated",
        severity="medium",
        tags=["terraform", "state-lock", "github-actions", "concurrency", "dynamodb"],
        raw_log_snippet="Error: Error locking state: Error acquiring the state lock: ConditionalCheckFailedException: Lock Info ID: 8f4b21c0",
    ),
    DeploymentRecord(
        id="DM-005",
        timestamp="2026-11-14T18:45:00Z",
        service="payment-gateway",
        environment="prod-ap-south-1",
        commit_sha="d19c88a",
        pr_number=338,
        pr_title="Add composite index on ledger_entries(merchant_id, created_at)",
        author="r.mehta",
        pipeline_stage="db-migration",
        changed_files=[
            "services/payment-gateway/migrations/V42__ledger_idx.sql",
            ".github/workflows/payment-deploy.yml",
        ],
        symptom="Friday evening deployment timed out at db-migration stage; 14% checkout-worker requests returned 504",
        root_cause=(
            "Friday 18:30 IST deploy ran CREATE INDEX without CONCURRENTLY, taking an ACCESS EXCLUSIVE lock on ledger_entries "
            "while checkout-worker batch settlement held long-running SELECT transactions."
        ),
        resolution="Switched to CREATE INDEX CONCURRENTLY with SET lock_timeout = '3s' and instituted Friday pre-deploy DB lock check.",
        rollback_command="SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE query LIKE '%V42__ledger_idx%';",
        outcome="failed",
        severity="critical",
        tags=["friday-deploy", "postgres", "lock-timeout", "migration", "payment-gateway"],
        raw_log_snippet="ERROR: canceling statement due to lock timeout while waiting for AccessExclusiveLock on relation ledger_entries",
    ),
    DeploymentRecord(
        id="DM-006",
        timestamp="2026-11-17T10:12:00Z",
        service="payment-gateway",
        environment="prod-ap-south-1",
        commit_sha="e55a103",
        pr_number=344,
        pr_title="Tune JVM heap flags for payment-gateway container",
        author="r.mehta",
        pipeline_stage="k8s-rollout",
        changed_files=[
            "k8s/payment-gateway/deployment.yaml",
            "services/payment-gateway/Dockerfile",
        ],
        symptom="Pods OOMKilled (Exit Code 137) under Kafka consumer rebalance despite 512Mi memory limit",
        root_cause=(
            "JVM -XX:MaxRAMPercentage=85.0 inside a 512Mi container left only 76Mi for Metaspace, Netty direct buffers, and native threads."
        ),
        resolution="Raised k8s limits.memory to 1024Mi (requests 768Mi) and lowered MaxRAMPercentage to 70.0.",
        rollback_command="kubectl set resources deployment/payment-gateway -n prod --limits=memory=1024Mi --requests=memory=768Mi",
        outcome="mitigated",
        severity="high",
        tags=["oomkilled", "jvm", "k8s", "memory-limits", "payment-gateway"],
        raw_log_snippet="Last State: Terminated Reason: OOMKilled Exit Code: 137",
    ),
    DeploymentRecord(
        id="DM-007",
        timestamp="2026-11-19T13:30:00Z",
        service="inventory-api",
        environment="prod-ap-south-1",
        commit_sha="44ab71f",
        pr_number=350,
        pr_title="Add SQS dead-letter queue with CMK encryption",
        author="v.sharma",
        pipeline_stage="post-deploy-smoke",
        changed_files=[
            "terraform/inventory-api/sqs.tf",
            "terraform/inventory-api/iam.tf",
        ],
        symptom="AWS SDK AccessDeniedException on sqs:SendMessage after enabling KMS CMK on inventory-dlq",
        root_cause=(
            "terraform/iam.tf granted sqs:SendMessage on the DLQ ARN but omitted kms:Decrypt and kms:GenerateDataKey* "
            "on the new customer-managed KMS key."
        ),
        resolution="Added kms:Decrypt and kms:GenerateDataKey* statement in terraform/inventory-api/iam.tf scoped to inventory KMS key ARN.",
        rollback_command="terraform apply -target=aws_iam_role_policy.inventory_sqs -auto-approve",
        outcome="mitigated",
        severity="high",
        tags=["iam", "accessdenied", "kms", "sqs", "terraform"],
        raw_log_snippet="botocore.exceptions.ClientError: An error occurred (AccessDenied) when calling SendMessage: KMS access denied",
    ),
    DeploymentRecord(
        id="DM-008",
        timestamp="2026-11-21T17:55:00Z",
        service="checkout-worker",
        environment="prod-ap-south-1",
        commit_sha="b83e902",
        pr_number=358,
        pr_title="Increase payment webhook HTTP timeout to 15s",
        author="s.kulkarni",
        pipeline_stage="canary-metrics",
        changed_files=[
            "services/checkout-worker/src/clients/paymentClient.ts",
            "services/payment-gateway/src/main/resources/application-prod.yml",
        ],
        symptom="Friday evening canary triggered checkout-worker thread/event-loop saturation and Redis socket exhaustion",
        root_cause=(
            "Raising payment-gateway webhook timeout to 15s while checkout-worker retried 3x held open upstream connections "
            "and DB sessions concurrently, exhausting both checkout-worker concurrency and payment-gateway Hikari pool."
        ),
        resolution="Capped webhook timeout at 4s with circuit breaker (50% error threshold) and exponential backoff with jitter.",
        rollback_command="kubectl rollout undo deployment/checkout-worker -n prod && kubectl rollout undo deployment/payment-gateway -n prod",
        outcome="rolled_back",
        severity="critical",
        tags=["multi-service", "timeout", "retry-storm", "friday-deploy", "payment-gateway", "checkout-worker"],
        raw_log_snippet="WARN paymentClient timeout after 15000ms; active Hikari connections=20/20 pending=84",
    ),
    DeploymentRecord(
        id="DM-009",
        timestamp="2026-11-24T08:50:00Z",
        service="auth-service",
        environment="prod-ap-south-1",
        commit_sha="19cd3f1",
        pr_number=364,
        pr_title="Rotate RSA signing keys and tune HPA",
        author="a.nair",
        pipeline_stage="argocd-sync",
        changed_files=[
            "argocd/apps/auth-service-prod.yaml",
            "k8s/auth-service/hpa.yaml",
        ],
        symptom="ArgoCD reported OutOfSync and reverted emergency scale-up from 12 pods back to 3 pods during peak login wave",
        root_cause=(
            "During a traffic spike an on-call ran manual `kubectl scale --replicas=12`, creating ArgoCD sync drift. "
            "Next PR merge triggered ArgoCD self-heal which snapped replicas back to Git's spec.replicas=3."
        ),
        resolution="Removed static spec.replicas from Deployment manifest and configured ignoreDifferences on /spec/replicas with HPA minReplicas=6.",
        rollback_command="argocd app patch auth-service-prod --patch '{\"spec\":{\"syncPolicy\":{\"automated\":{\"selfHeal\":false}}}}' --type merge",
        outcome="mitigated",
        severity="high",
        tags=["argocd", "sync-drift", "hpa", "kubectl-scale", "auth-service"],
        raw_log_snippet="ArgoCD SyncStatus: OutOfSync -> Synced (reverted Deployment/auth-service spec.replicas 12 -> 3)",
    ),
    DeploymentRecord(
        id="DM-010",
        timestamp="2026-11-26T12:18:00Z",
        service="checkout-worker",
        environment="prod-ap-south-1",
        commit_sha="f02a44c",
        pr_number=371,
        pr_title="Process idempotency keys inside job handler",
        author="s.kulkarni",
        pipeline_stage="soak-test",
        changed_files=[
            "services/checkout-worker/src/handlers/orderCreated.ts",
        ],
        symptom="ElastiCache CurrConnections climbed linearly from 120 to 65,000 over 4 hours causing ERR max number of clients reached",
        root_cause=(
            "orderCreated.ts instantiated `new Redis(process.env.REDIS_URL)` inside the per-message handler instead of reusing "
            "the singleton pool, leaking TCP sockets on every processed checkout event."
        ),
        resolution="Imported shared singleton `getRedisClient()` from src/queue/redis.ts and added maxConnections=500 alarm.",
        rollback_command="kubectl rollout undo deployment/checkout-worker -n prod",
        outcome="rolled_back",
        severity="critical",
        tags=["redis", "connection-leak", "ioredis", "checkout-worker"],
        raw_log_snippet="ReplyError: ERR max number of clients reached at parseError (ioredis/built/DataHandler.js)",
    ),
    DeploymentRecord(
        id="DM-011",
        timestamp="2026-11-28T19:10:00Z",
        service="payment-gateway",
        environment="prod-ap-south-1",
        commit_sha="33b7e09",
        pr_number=376,
        pr_title="Add settlement reconciliation batch column",
        author="r.mehta",
        pipeline_stage="db-migration",
        changed_files=[
            "services/payment-gateway/migrations/V46__settlement_batch_id.sql",
        ],
        symptom="Friday evening Flyway migration blocked checkout-worker settlement writes for 45s before failing lock check",
        root_cause=(
            "Second Friday deployment incident: ALTER TABLE ADD COLUMN with non-null DEFAULT rewrote table metadata while "
            "checkout-worker ran evening reconciliation."
        ),
        resolution="Enforced CI gate checking migration lock_timeout <= 2s and blocked Friday >16:00 IST prod deploys for payment-gateway.",
        rollback_command="kubectl scale deployment/payment-gateway --replicas=4 -n prod && flyway repair",
        outcome="failed",
        severity="high",
        tags=["friday-deploy", "flyway", "lock-timeout", "payment-gateway", "checkout-worker"],
        raw_log_snippet="FlywayException: Migration V46__settlement_batch_id.sql failed: canceling statement due to lock timeout",
    ),
    DeploymentRecord(
        id="DM-012",
        timestamp="2026-12-01T09:05:00Z",
        service="auth-service",
        environment="prod-ap-south-1",
        commit_sha="67c19e4",
        pr_number=382,
        pr_title="Switch JWKS public key fetch to lazy background refresh",
        author="a.nair",
        pipeline_stage="canary-rollout",
        changed_files=[
            "services/auth-service/src/jwt/jwks.go",
            "k8s/auth-service/deployment.yaml",
        ],
        symptom="3.8% 401 Unauthorized errors during rolling restart of auth-service pods",
        root_cause=(
            "readinessProbe hit /healthz (always 200) before the asynchronous JWKS cache warm-up completed, sending live JWT verification "
            "traffic to cold pods that timed out against Cognito/IdP."
        ),
        resolution="Pointed readinessProbe to /healthz/ready which blocks until initial JWKS keyset is cached in memory.",
        rollback_command="kubectl rollout undo deployment/auth-service -n prod",
        outcome="mitigated",
        severity="high",
        tags=["readinessprobe", "jwks", "401", "k8s", "auth-service"],
        raw_log_snippet="ERROR jwt_verify: jwks cache cold on pod auth-service-7b9d4-x2k9m, returning 401",
    ),
    DeploymentRecord(
        id="DM-013",
        timestamp="2026-12-03T15:20:00Z",
        service="inventory-api",
        environment="prod-ap-south-1",
        commit_sha="81d02a1",
        pr_number=388,
        pr_title="Enable Envoy gRPC connection pooling between checkout and inventory",
        author="v.sharma",
        pipeline_stage="post-deploy-smoke",
        changed_files=[
            "k8s/inventory-api/envoy-config.yaml",
            "terraform/inventory-api/nlb.tf",
        ],
        symptom="Intermittent gRPC DEADLINE_EXCEEDED and RST_STREAM errors every 6 minutes on idle channels",
        root_cause=(
            "AWS Network Load Balancer silently drops idle TCP flows after 350s, while Envoy upstream idle_timeout was set to 600s."
        ),
        resolution="Set Envoy cluster common_http_protocol_options.idle_timeout to 240s (< 350s NLB timeout) and enabled TCP keepalive.",
        rollback_command="kubectl apply -f k8s/inventory-api/envoy-config-prev.yaml -n prod",
        outcome="mitigated",
        severity="medium",
        tags=["grpc", "nlb", "envoy", "idle-timeout", "inventory-api"],
        raw_log_snippet="rpc error: code = DeadlineExceeded desc = upstream reset before response started (NLB 350s idle drop)",
    ),
    DeploymentRecord(
        id="DM-014",
        timestamp="2026-12-05T14:40:00Z",
        service="payment-gateway",
        environment="prod-ap-south-1",
        commit_sha="94f20b8",
        pr_number=392,
        pr_title="Update Stripe/Razorpay webhook signature verifier",
        author="r.mehta",
        pipeline_stage="pre-deploy-check",
        changed_files=[
            "services/payment-gateway/src/main/java/com/pay/WebhookFilter.java",
            "services/payment-gateway/src/main/resources/application-prod.yml",
        ],
        symptom="Deployment succeeded cleanly with zero downtime after enforcing pool cap=20 and 70% JVM heap ratio",
        root_cause="Pre-deploy checklist verified Hikari max_pool_size=20, RDS Proxy endpoint, and non-Friday rollout window.",
        resolution="Rolled out via ArgoCD progressive canary (10% -> 50% -> 100%) with 0% 5xx.",
        rollback_command="kubectl rollout undo deployment/payment-gateway -n prod",
        outcome="succeeded",
        severity="low",
        tags=["payment-gateway", "canary", "healthy-pattern", "hikari"],
        raw_log_snippet="Canary 100% promoted: p99=42ms, 5xx=0.00%, Hikari active=11/20",
    ),
    DeploymentRecord(
        id="DM-015",
        timestamp="2026-12-07T11:00:00Z",
        service="checkout-worker",
        environment="prod-ap-south-1",
        commit_sha="22e48d5",
        pr_number=397,
        pr_title="Add Redis TLS & connection singleton guard in CI lint",
        author="s.kulkarni",
        pipeline_stage="ci-unit-test",
        changed_files=[
            ".github/workflows/checkout-ci.yml",
            "k8s/checkout-worker/prod-values.yaml",
        ],
        symptom="Staging deployment caught missing REDIS_TLS_ENABLED override in new worker-priority deployment manifest",
        root_cause="New Kubernetes Deployment manifest copied staging values without prod-values.yaml TLS keys.",
        resolution="Added Helm template assertion failing `helm template` whenever prod environment lacks REDIS_TLS_ENABLED=true.",
        rollback_command="helm rollback checkout-worker -n prod",
        outcome="mitigated",
        severity="medium",
        tags=["redis", "tls", "helm", "ci-guard", "checkout-worker"],
        raw_log_snippet="Helm template assertion failed: REDIS_TLS_ENABLED must be 'true' for env=prod-*",
    ),
    DeploymentRecord(
        id="DM-016",
        timestamp="2026-12-09T16:25:00Z",
        service="inventory-api",
        environment="prod-ap-south-1",
        commit_sha="5c81e3b",
        pr_number=401,
        pr_title="Provision S3 export bucket IAM policy for inventory-api",
        author="v.sharma",
        pipeline_stage="terraform-plan",
        changed_files=[
            "terraform/inventory-api/iam.tf",
            "terraform/inventory-api/s3.tf",
        ],
        symptom="Integration test failed with AccessDenied on s3:PutObject when KMS SSE-KMS default encryption was enabled on bucket",
        root_cause="Same IAM pattern as DM-007: S3 policy had s3:PutObject without kms:GenerateDataKey* on the bucket KMS CMK.",
        resolution="Added reusable Terraform module `kms_access_policy` required whenever S3 or SQS uses SSE-KMS.",
        rollback_command="terraform apply -target=module.inventory_iam -auto-approve",
        outcome="mitigated",
        severity="medium",
        tags=["iam", "kms", "s3", "accessdenied", "terraform"],
        raw_log_snippet="An error occurred (AccessDenied) when calling the PutObject operation: User is not authorized to perform kms:GenerateDataKey",
    ),
    DeploymentRecord(
        id="DM-017",
        timestamp="2026-12-10T10:30:00Z",
        service="auth-service",
        environment="prod-ap-south-1",
        commit_sha="0a7f61d",
        pr_number=405,
        pr_title="Bump Go toolchain to 1.23 and update Alpine base digest",
        author="a.nair",
        pipeline_stage="docker-build",
        changed_files=[
            "services/auth-service/Dockerfile",
            "terraform/shared/ecr-lifecycle.tf",
        ],
        symptom="Docker build passed Trivy scan and ECR push with immutable digest pinning",
        root_cause="Following DM-003 post-mortem, Dockerfile pinned sha256 digest and ECR lifecycle policy kept tagged prod images.",
        resolution="Zero-issue rollout across prod-us-east-1 and prod-ap-south-1.",
        rollback_command="kubectl rollout undo deployment/auth-service -n prod",
        outcome="succeeded",
        severity="low",
        tags=["ecr", "dockerfile", "immutable-digest", "auth-service", "healthy-pattern"],
        raw_log_snippet="Image pushed with immutable digest sha256:9f8e7d6c...; rollout complete 6/6 pods ready",
    ),
    DeploymentRecord(
        id="DM-018",
        timestamp="2026-12-12T18:15:00Z",
        service="payment-gateway",
        environment="prod-ap-south-1",
        commit_sha="71b3c90",
        pr_number=409,
        pr_title="Increase idempotency lock TTL and adjust Hikari leakDetectionThreshold",
        author="r.mehta",
        pipeline_stage="post-deploy-canary",
        changed_files=[
            "services/payment-gateway/src/main/resources/application-prod.yml",
            "services/payment-gateway/migrations/V49__idempotency_ttl_idx.sql",
        ],
        symptom="Third Friday evening incident: HikariPool-1 Thread starvation / connection leak triggered 502s & checkout-worker DLQ backlog",
        root_cause=(
            "PR deployed at 18:15 IST Friday introduced a slow migration lock + raised Hikari pool size to 35 per pod (4 pods = 140) "
            "plus checkout-worker batch job consuming 85 RDS connections concurrently -> 225 > 200 RDS limit."
        ),
        resolution="Emergency rollback of PR #409; enforced automated DeployMind block on Friday migrations and Hikari > 20.",
        rollback_command="kubectl rollout undo deployment/payment-gateway -n prod && kubectl rollout restart deployment/checkout-worker -n prod",
        outcome="rolled_back",
        severity="critical",
        tags=["friday-deploy", "hikari", "rds", "multi-service", "payment-gateway", "checkout-worker"],
        raw_log_snippet="HikariPool-1 - Connection is not available, request timed out after 30000ms (total=35, active=35, waiting=62)",
    ),
    DeploymentRecord(
        id="DM-019",
        timestamp="2026-12-14T13:10:00Z",
        service="checkout-worker",
        environment="prod-ap-south-1",
        commit_sha="c9e0412",
        pr_number=412,
        pr_title="Add graceful SIGTERM drain before pod eviction",
        author="s.kulkarni",
        pipeline_stage="k8s-rollout",
        changed_files=[
            "k8s/checkout-worker/deployment.yaml",
            "services/checkout-worker/src/index.ts",
        ],
        symptom="Zero dropped orders during spot-instance node drain",
        root_cause="Added terminationGracePeriodSeconds: 60 and preStop sleep 10s so in-flight payment webhooks complete cleanly.",
        resolution="Verified under chaos pod-kill test; Redis connections closed cleanly via singleton shutdown hook.",
        rollback_command="kubectl rollout undo deployment/checkout-worker -n prod",
        outcome="succeeded",
        severity="low",
        tags=["k8s", "sigterm", "redis", "checkout-worker", "healthy-pattern"],
        raw_log_snippet="SIGTERM received: drained 14 in-flight jobs, closed singleton Redis pool cleanly",
    ),
    DeploymentRecord(
        id="DM-020",
        timestamp="2026-12-15T11:45:00Z",
        service="inventory-api",
        environment="prod-ap-south-1",
        commit_sha="4d6a81c",
        pr_number=415,
        pr_title="Sync ArgoCD application manifests with HPA autoscaling",
        author="v.sharma",
        pipeline_stage="argocd-sync",
        changed_files=[
            "argocd/apps/inventory-api-prod.yaml",
            "k8s/inventory-api/deployment.yaml",
        ],
        symptom="Clean ArgoCD sync without overwriting live HPA replica count",
        root_cause="Applied ignoreDifferences on /spec/replicas + GitHub Actions concurrency group for terraform/argocd syncs.",
        resolution="Deployment completed with 0 OutOfSync alerts and intact HPA scaling.",
        rollback_command="argocd app rollback inventory-api-prod",
        outcome="succeeded",
        severity="low",
        tags=["argocd", "hpa", "terraform", "inventory-api", "healthy-pattern"],
        raw_log_snippet="ArgoCD app inventory-api-prod Synced & Healthy (HPA replicas preserved: 8)",
    ),
]


SCENARIOS: list[ScenarioTemplate] = [
    ScenarioTemplate(
        id="scenario-a",
        title="Scenario A: Pre-Deploy Risk Check (PR #418)",
        subtitle="Increase payment-gateway DB pool & update k8s memory limits (Friday 17:45 IST)",
        badge="PRE-DEPLOY DIFF",
        event_type=PipelineEventType.PRE_DEPLOY_DIFF,
        service="payment-gateway",
        environment="prod-ap-south-1",
        pr_title="PR #418: Increase payment-gateway DB pool & update k8s memory limits",
        commit_sha="f418d9c",
        changed_files=[
            "services/payment-gateway/src/main/resources/application-prod.yml",
            "k8s/payment-gateway/deployment.yaml",
            "services/payment-gateway/migrations/V51__add_payout_status_idx.sql",
        ],
        diff_or_log="""--- a/services/payment-gateway/src/main/resources/application-prod.yml
+++ b/services/payment-gateway/src/main/resources/application-prod.yml
@@ -14,7 +14,7 @@ spring:
   datasource:
     hikari:
-      maximum-pool-size: 20
+      maximum-pool-size: 55
       connection-timeout: 30000
+      leak-detection-threshold: 15000

--- a/k8s/payment-gateway/deployment.yaml
+++ b/k8s/payment-gateway/deployment.yaml
@@ -22,12 +22,12 @@ spec:
-  replicas: 4
+  replicas: 5
   template:
     spec:
       containers:
         - name: payment-gateway
           env:
             - name: JAVA_TOOL_OPTIONS
-              value: "-XX:MaxRAMPercentage=70.0"
+              value: "-XX:MaxRAMPercentage=85.0"
           resources:
             limits:
-              memory: "1024Mi"
+              memory: "512Mi"

--- /dev/null
+++ b/services/payment-gateway/migrations/V51__add_payout_status_idx.sql
@@ -0,0 +1,2 @@
+-- Scheduled deploy window: Friday 2026-12-16 17:45 IST
+CREATE INDEX idx_payout_status ON ledger_entries (payout_status, updated_at);
""",
    ),
    ScenarioTemplate(
        id="scenario-b",
        title="Scenario B: Live Build Failure Triage (Build #892)",
        subtitle="checkout-worker CrashLoopBackOff on prod-ap-south-1",
        badge="LIVE BUILD FAILURE",
        event_type=PipelineEventType.BUILD_FAILURE_LOG,
        service="checkout-worker",
        environment="prod-ap-south-1",
        pr_title="Build #892: Deploy checkout-worker priority consumer v2.14.0",
        commit_sha="892ae1b",
        changed_files=[
            "k8s/checkout-worker/prod-priority-values.yaml",
            "services/checkout-worker/src/handlers/priorityOrder.ts",
        ],
        diff_or_log="""[github-actions] step: kubectl rollout status deployment/checkout-worker-priority -n prod --timeout=120s
Waiting for deployment "checkout-worker-priority" rollout to finish: 1 old replicas are pending termination...
error: deployment "checkout-worker-priority" exceeded its progress deadline

[kubectl describe pod checkout-worker-priority-6d8f9c7b4-xk29p -n prod]
State:          Waiting
  Reason:       CrashLoopBackOff
Last State:     Terminated
  Reason:       Error
  Exit Code:    1
Events:
  Warning  BackOff  18s (x4 over 71s)  kubelet  Back-off restarting failed container

[kubectl logs checkout-worker-priority-6d8f9c7b4-xk29p -n prod --previous]
2026-12-16T14:11:02.118Z INFO  Starting checkout-worker-priority v2.14.0 (env=prod-ap-south-1)
2026-12-16T14:11:02.204Z WARN  REDIS_TLS_ENABLED is undefined, defaulting to plaintext TCP
2026-12-16T14:11:02.490Z ERROR [ioredis] Unhandled error event: Error: read ECONNRESET
    at TCP.onStreamRead (node:internal/stream_base_commons:217:20)
2026-12-16T14:11:02.492Z ERROR Fatal: Unable to connect to clustercfg.prod-redis.aps1.cache.amazonaws.com:6379
2026-12-16T14:11:02.493Z FATAL Exiting with code 1
""",
    ),
    ScenarioTemplate(
        id="scenario-c",
        title="Scenario C: Terraform & IAM Drift Check (PR #425)",
        subtitle="inventory-api SQS + KMS policy + GHA workflow",
        badge="INFRA / TERRAFORM",
        event_type=PipelineEventType.PRE_DEPLOY_DIFF,
        service="inventory-api",
        environment="prod-ap-south-1",
        pr_title="PR #425: Provision stock-reconciliation SQS queue and IAM role",
        commit_sha="425c09d",
        changed_files=[
            "terraform/inventory-api/iam.tf",
            "terraform/inventory-api/sqs.tf",
            ".github/workflows/inventory-infra.yml",
        ],
        diff_or_log="""--- a/terraform/inventory-api/sqs.tf
+++ b/terraform/inventory-api/sqs.tf
@@ -10,0 +11,6 @@ resource "aws_sqs_queue" "stock_reconciliation" {
+  name                              = "prod-inventory-stock-reconciliation"
+  kms_master_key_id                 = aws_kms_key.inventory_cmk.arn
+  kms_data_key_reuse_period_seconds = 300
+}

--- a/terraform/inventory-api/iam.tf
+++ b/terraform/inventory-api/iam.tf
@@ -28,6 +28,11 @@ data "aws_iam_policy_document" "inventory_worker" {
   statement {
     actions   = ["sqs:SendMessage", "sqs:ReceiveMessage", "sqs:DeleteMessage"]
     resources = [aws_sqs_queue.stock_reconciliation.arn]
   }
+  # Note: No kms:* statement added for aws_kms_key.inventory_cmk
 }

--- a/.github/workflows/inventory-infra.yml
+++ b/.github/workflows/inventory-infra.yml
@@ -4,6 +4,5 @@ on:
   push:
     branches: [main]
-# Removed concurrency group to speed up stacked PR merges
 jobs:
   terraform-apply:
     runs-on: ubuntu-latest
""",
    ),
]
