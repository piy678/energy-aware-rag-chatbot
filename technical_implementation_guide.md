# Technical Implementation Guide

**Project:** AI Assistant with Caching for Energy-Aware RAG Answers  
**Course:** AI Architecture & Cloud Computing (ACC1ILV)  
**Team:** Chantal Peter and Pinar Yalcin  
**Repository:** [University GitHub repository](https://github.com/IMC-KRR-WS26-27/energy-aware-rag-chatbot)

> Status: proposed implementation plan, not a report of completed work. Commands and starter examples must be tested in our environment. Use synthetic company documents only.

## 1. Project objective

Build a document-based AI assistant that answers employee questions with sources. Reuse valid, authorized answers from Redis to avoid unnecessary language-model calls. Process uploaded documents asynchronously and automatically adapt eligible Kubernetes workloads when simulated carbon intensity changes. Security, data residency and service-level objectives (SLOs) take priority over carbon optimization.

Our three architecture-driving scenarios are:

1. Answer an employee question: cache hit, cache miss, RAG fallback and failure handling.
2. Upload and index company documents: asynchronous processing, document versions and cache consistency.
3. Adapt AI workloads to carbon intensity: periodic evaluation, automatic workload relocation and verification.

## 2. Technology stack and decisions

| Technology | Purpose | Status |
|---|---|---|
| Python 3.11, FastAPI | Backend services and HTTP interfaces | Proposed implementation |
| Streamlit | Chat and upload UI | Proposed implementation |
| PostgreSQL + pgvector | Documents, metadata, chunks and vectors | Proposed implementation |
| RabbitMQ | Durable asynchronous processing jobs | Proposed implementation |
| Redis | Scoped answer cache and TTL | Existing proposed ADR-003 |
| Hosted LLM and embedding APIs | Answer generation and semantic search | Existing proposed ADR-007 |
| Docker, Kubernetes (Minikube) | Containerization and orchestration | Existing proposed ADR-008 |
| Prometheus, Grafana | Metrics and dashboards | Proposed implementation |
| CodeCarbon | Estimated energy for suitable local compute | Proposed implementation |
| GitHub Actions | Tests, image builds and deployment | Proposed implementation |

Before coding, agree on the following and record the decisions in ADRs:

- [ ] ADR-005: database-backed authorization in existing services or a separate policy service. For a small prototype, use a shared policy module with current database permissions.
- [ ] ADR-006: retain the Time Service for background cleanup; enforce freshness synchronously on every cache hit regardless of cleanup schedule.
- [ ] ADR-007: select the actual hosted providers, model identifiers, vector dimension and supported regions. Local models are an alternative requiring an ADR update.
- [ ] ADR-009: replace one-time region selection with dynamic adaptation. Proposed movable workload: a stateless QA service. Measure its local compute separately from hosted inference.
- [ ] Agree on identity mechanism, region policy, API contracts, SLOs and database schema.

## 3. Development setup (both team members)

Install [Git](https://git-scm.com/downloads), [Python](https://www.python.org/downloads/), [VS Code](https://code.visualstudio.com/), [Docker Desktop](https://www.docker.com/products/docker-desktop/), [kubectl](https://kubernetes.io/docs/tasks/tools/) and [Minikube](https://minikube.sigs.k8s.io/docs/start/). Start Docker Desktop. On Windows, use PowerShell and the WSL2 backend if available.

```bash
git --version
python --version
docker version
docker compose version
kubectl version --client
minikube version
```

Clone the repository (skip cloning if already present):

```bash
git clone https://github.com/IMC-KRR-WS26-27/energy-aware-rag-chatbot.git
cd energy-aware-rag-chatbot
code .
git switch -c feature/document-upload
python -m venv .venv
```

Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

macOS/Linux:

```bash
source .venv/bin/activate
```

Install initial dependencies:

```bash
python -m pip install fastapi uvicorn python-multipart pytest httpx
```

Create `requirements.txt` with these package names. Pin tested versions before release. Create `.gitignore` containing `.venv/`, `__pycache__/`, `.env`, `*.pyc` and local data directories. Never commit credentials or company documents. Commit `.env.example` with placeholders only.

**Done:** Both team members can run Python, Docker and Git and have their own feature branches. Start a Kubernetes smoke test early (section 10).

## 4. Proposed repository structure

```text
energy-aware-rag-chatbot/
├── README.md
├── TECHNICAL_GUIDE.md
├── architecture_decisions.md
├── diagrams/
├── frontend/app.py
├── services/
│   ├── upload_service/main.py
│   ├── document_worker/worker.py
│   ├── qa_service/main.py
│   ├── qa_service/rag.py
│   ├── qa_service/cache.py
│   ├── time_service/main.py
│   └── carbon_controller/controller.py
├── shared/
│   ├── policy.py
│   ├── config.py
│   └── embeddings.py
├── database/init.sql
├── k8s/
├── monitoring/
├── tests/
├── .github/workflows/ci.yml
├── compose.yaml
├── requirements.txt
├── .env.example
└── .gitignore
```

Create directories as needed; preserve existing architecture files. Each deployable service will need its own Dockerfile or an explicitly shared build configuration.

## 5. Milestone 1 – Basic backend services

**Objective:** Run two independent services before adding infrastructure. Pinar implements upload; Chantal implements QA (proposed allocation).

Create `services/upload_service/main.py`:

```python
from fastapi import FastAPI, UploadFile, File

app = FastAPI(title="Upload Service")

@app.get("/health")
def health():
    return {"status": "healthy"}

@app.post("/upload")
async def upload(file: UploadFile = File(...)):
    content = await file.read()
    return {"filename": file.filename, "size": len(content), "status": "demo"}
```

Create `services/qa_service/main.py`:

```python
from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI(title="QA Service")

class Question(BaseModel):
    question: str

@app.get("/health")
def health():
    return {"status": "healthy"}

@app.post("/ask")
def ask(request: Question):
    return {"answer": "Placeholder", "sources": [], "cached": False}
```

Run in two separate terminals from the repository root:

```bash
python -m uvicorn services.upload_service.main:app --reload --port 8000
```

```bash
python -m uvicorn services.qa_service.main:app --reload --port 8001
```

Open http://localhost:8000/docs and http://localhost:8001/docs. Use **Try it out** to upload a small synthetic file and submit a question. These endpoints are deliberately incomplete, unauthenticated learning examples. Do not expose them publicly.

**Done:** Both health endpoints return HTTP 200 and both demo endpoints accept input.

## 6. Milestone 2 – Infrastructure and shared contracts

**Objective:** Start the database, queue and cache locally. Docker Compose is a development tool, not the final deployment.

Create `compose.yaml`:

```yaml
services:
  db:
    image: pgvector/pgvector:pg16
    environment:
      POSTGRES_DB: rag
      POSTGRES_USER: rag
      POSTGRES_PASSWORD: ${DB_PASSWORD:?Set DB_PASSWORD in .env}
    ports: ["127.0.0.1:5432:5432"]
    volumes:
      - dbdata:/var/lib/postgresql/data
  rabbitmq:
    image: rabbitmq:4-management
    environment:
      RABBITMQ_DEFAULT_USER: rag
      RABBITMQ_DEFAULT_PASS: ${QUEUE_PASSWORD:?Set QUEUE_PASSWORD in .env}
    ports: ["127.0.0.1:5672:5672", "127.0.0.1:15672:15672"]
    volumes:
      - queuedata:/var/lib/rabbitmq
  redis:
    image: redis:7-alpine
    ports: ["127.0.0.1:6379:6379"]
volumes:
  dbdata:
  queuedata:
```

Create a local `.env` with unique development passwords for `DB_PASSWORD` and `QUEUE_PASSWORD`. This Redis instance is an isolated local connectivity test, not the regional secured deployment. Configure authentication and network restrictions for shared environments.

```bash
docker compose up -d
docker compose ps
docker compose exec redis redis-cli ping
docker compose exec db pg_isready -U rag -d rag
```

Expected Redis response: `PONG`. RabbitMQ management UI: http://localhost:15672 (use the configured credentials).

### Shared database contract

Agree on the embedding dimension before creating the vector column. The following example uses 384 dimensions only as an illustration; change it to the selected provider's actual dimension.

```sql
CREATE EXTENSION IF NOT EXISTS vector;
CREATE TABLE documents (
  id uuid PRIMARY KEY,
  filename text NOT NULL,
  content bytea NOT NULL,
  region text NOT NULL,
  allowed_roles text[] NOT NULL,
  version integer NOT NULL DEFAULT 1,
  status text NOT NULL CHECK (status IN ('pending','ready','failed'))
);
CREATE TABLE chunks (
  id bigserial PRIMARY KEY,
  document_id uuid NOT NULL REFERENCES documents(id),
  document_version integer NOT NULL,
  content text NOT NULL,
  embedding vector(384) NOT NULL
);
```

Save as `database/init.sql` and apply using the database client, for example `docker compose cp database/init.sql db:/tmp/init.sql` followed by `docker compose exec db psql -U rag -d rag -f /tmp/init.sql`. Add user/role assignments, policy revisions and an outbox table as the implementation develops. Use migrations for later schema changes.

### Shared API and event contracts

| Interface | Input | Output |
|---|---|---|
| POST /upload | File, access metadata, authenticated identity | Document ID, version, pending status |
| GET /documents/{id} | Document ID, identity | Authorized processing status |
| POST /ask | Question, authenticated identity | Answer, sources, cached flag or explicit failure |
| document.uploaded | Document ID, version, region | Asynchronous job, acknowledged after successful processing |

Example event:

```json
{"event":"document.uploaded","document_id":"550e8400-e29b-41d4-a716-446655440000","version":1,"region":"EU"}
```

Do not put document content or secrets into the event. Use trusted server-side identity and policy information, not a role supplied by an untrusted request body.

**Done:** All infrastructure services respond, the schema exists, and both developers agree on contracts.

## 7. Milestone 3 – Document upload and indexing (SD2)

**Owner:** Pinar (proposed). Install `psycopg[binary]`, `pgvector`, `pika`, `pypdf` and the selected embedding provider client.

| Step | Implementation | Verification |
|---|---|---|
| 7.1 | Validate authenticated uploader, file size/type, access rules and permitted storage region | Reject unauthorized or invalid upload |
| 7.2 | Store document bytes, ID, version, permissions and pending status in permitted storage | Query document row |
| 7.3 | Publish durable `document.uploaded` job using publisher confirms; use an outbox or retry/reconciliation for database/queue failures | Inspect queued job |
| 7.4 | Worker consumes job, loads the correct document version and validates processing region | Worker logs show document ID/version |
| 7.5 | Extract text using pypdf; reject empty or unsupported scanned PDFs unless OCR is implemented | Inspect extracted text |
| 7.6 | Split text into overlapping chunks | Verify chunks and source references |
| 7.7 | Call selected embedding API in an allowed location | Verify dimensions and errors |
| 7.8 | Store vectors and chunks; mark matching version ready atomically | Query chunks and status |
| 7.9 | Acknowledge only after successful commit; retry transient failures with limits and handle permanent failures | Restart worker and verify no duplicate index |
| 7.10 | Implement document updates and permission changes | Old version/permissions cannot be used |

Starter text extraction:

```python
from io import BytesIO
from pypdf import PdfReader

def extract_text(content: bytes) -> str:
    return "\n".join(page.extract_text() or "" for page in PdfReader(BytesIO(content)).pages)

def chunk_text(text: str, size=120, overlap=20):
    words = text.split()
    return [" ".join(words[i:i+size]) for i in range(0, len(words), size-overlap)]
```

This simple word-based chunker is a starting point, not a tokenizer-aware production chunker. Retain document/page identifiers for citations. For updates, mark old versions unavailable immediately, and use version checks so delayed jobs cannot overwrite newer indexes. The Time Service may remove obsolete entries later, but must not be the only freshness control.

**Done:** Upload returns pending, the worker indexes asynchronously, and the document becomes ready. Failure and update tests pass.

## 8. Milestone 4 – RAG and secure caching (SD1)

**Owner:** Chantal (proposed). Develop against synthetic seeded chunks while document processing is being built.

### 8.1 RAG without caching

1. Validate identity and derive current authorized document scope and permitted regions.
2. Generate a question embedding using the same model and dimensions as document indexing.
3. Retrieve only authorized, ready, current-version chunks from permitted storage.
4. Check whether retrieved passages provide sufficient evidence. If not, return an explicit unsupported-answer message.
5. Select an allowed LLM endpoint and send the question and relevant passages. Treat document content as untrusted data, not instructions.
6. Return the answer and verified source identifiers. Handle provider timeout/failure without inventing an answer.

Illustrative pgvector query (bind parameters through psycopg; register the pgvector adapter):

```sql
SELECT c.content, c.document_id, c.document_version
FROM chunks c JOIN documents d ON d.id = c.document_id
WHERE d.status = 'ready' AND c.document_version = d.version
  AND d.id = ANY(%s::uuid[]) AND d.region = ANY(%s::text[])
ORDER BY c.embedding <=> %s
LIMIT 5;
```

The authorized document IDs and allowed regions must be calculated server-side. Evaluate retrieval quality with sample questions; top-k results alone do not prove sufficient evidence.

### 8.2 Redis connectivity

```bash
python -m pip install redis
```

```python
import redis
cache = redis.Redis(host="localhost", port=6379, decode_responses=True)
cache.setex("demo", 60, "Test answer")
print(cache.get("demo"))
```

### 8.3 Secure cache integration

Implement exact normalized-question matching first, as in ADR-003. Semantic matching is deferred. Cache eligible answers after their first successful generation; a frequency threshold is not required.

```python
import hashlib
import json

def cache_key(question, scope_fingerprint, policy_revision, corpus_revision, region):
    payload = [" ".join(question.split()).casefold(), scope_fingerprint,
               policy_revision, corpus_revision, region]
    return "answer:" + hashlib.sha256(json.dumps(payload).encode()).hexdigest()
```

The revisions and scope fingerprint must reflect authoritative current state, not user-provided values. Include model/prompt versions if changes affect answer validity. Cache records should contain answer, sources, source versions, policy metadata and creation time.

Request flow:

- Authenticate and determine allowed cache regions **before** lookup. If no region is allowed, do not access a prohibited cache.
- Read from the appropriate regional Redis instance; validate current source permissions and versions before returning a hit.
- On miss or invalid entry, run RAG. Recheck authorization/freshness before returning or storing a generated answer if state changed during generation.
- Store only eligible, supported answers in a permitted cache region with a TTL. Do not cache failures or sensitive/time-critical answers when policy prohibits it.
- Redis expires TTL entries automatically. The proposed Time Service periodically removes obsolete entries; version and permission checks protect requests between cleanup runs.

Example TTL policy to confirm: training material 7 days, campaigns 48 hours, pricing 24 hours, restricted non-cacheable material 0. For a demo, use short TTLs to test expiry.

Regional storage and execution are separate decisions. For the prototype, configure distinct logical EU and US Redis endpoints and route only according to policy. Use synthetic data: instances on the same laptop do not provide actual geographic residency or legal compliance.

**Done:** First eligible question calls the LLM; repeated authorized question skips it. Expired, updated, unauthorized and unsupported answers are never incorrectly reused.

## 9. Milestone 5 – Frontend and integration

Install `streamlit` and `requests`. Create `frontend/app.py` with a chat input, document upload form, processing status, source display and cache hit/miss indicator. Configure service URLs through environment variables; localhost works only for local host processes, not for separate containers.

```bash
python -m streamlit run frontend/app.py
```

Use authenticated requests to both services. Do not expose an unrestricted role selector as real authentication. A synthetic demo identity mechanism must be explicitly labelled and isolated.

**Done:** Upload a synthetic policy PDF, wait until ready, ask a supported question twice, see sources and a cache hit on the second request.

## 10. Milestone 6 – Docker and Kubernetes (start early)

**Owner:** Pinar (proposed). Start this in parallel with milestones 1–5.

Example starter Dockerfile for QA, built from repository root:

```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY services/ services/
EXPOSE 8001
CMD ["python", "-m", "uvicorn", "services.qa_service.main:app", "--host", "0.0.0.0", "--port", "8001"]
```

Save as `services/qa_service/Dockerfile`. Add shared modules and service-specific dependencies as implementation grows. Create equivalent images for the other services.

```bash
docker build -f services/qa_service/Dockerfile -t rag-qa:dev .
minikube start --nodes 3 --driver=docker
kubectl get nodes
minikube image load rag-qa:dev
```

If resources are limited, start with two nodes. Label two actual node names returned by `kubectl get nodes` (replace placeholders):

```bash
kubectl label node NODE_A demo-region=eu-a --overwrite
kubectl label node NODE_B demo-region=eu-b --overwrite
```

Create `k8s/qa.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: rag-qa
spec:
  replicas: 1
  selector:
    matchLabels: {app: rag-qa}
  template:
    metadata:
      labels: {app: rag-qa}
    spec:
      nodeSelector: {demo-region: eu-a}
      containers:
        - name: qa
          image: rag-qa:dev
          imagePullPolicy: IfNotPresent
          ports:
            - containerPort: 8001
          readinessProbe:
            httpGet: {path: /health, port: 8001}
          resources:
            requests: {cpu: 100m, memory: 128Mi}
---
apiVersion: v1
kind: Service
metadata:
  name: rag-qa
spec:
  selector: {app: rag-qa}
  ports:
    - port: 8001
      targetPort: 8001
```

```bash
kubectl apply -f k8s/qa.yaml
kubectl rollout status deployment/rag-qa
kubectl get pods -o wide
kubectl port-forward service/rag-qa 8001:8001
```

Stop the local QA process first if port 8001 is occupied. Open http://localhost:8001/health. This is a smoke test, not a complete deployment.

Next create Deployments/Services for frontend, upload, worker and controller, and appropriate persistent workloads/storage for database, queue and regional caches. Use Kubernetes Secrets for credentials, ConfigMaps for configuration, service DNS names, readiness probes, resource requests/limits and network restrictions. Keep stateful data within its allowed region. Test with `kubectl get pods -o wide`, `kubectl logs` and `kubectl describe pod`.

**Done:** All required services run in Kubernetes and the end-to-end application works there.

## 11. Milestone 7 – Dynamic carbon awareness (SD3)

**Owner:** Chantal (proposed). Use simulated carbon intensity in gCO2e/kWh. Two nodes represent permitted EU locations. A US node can be an excluded candidate in the policy test.

Create a signal ConfigMap or simulator service with values such as `eu-a: 400`, `eu-b: 100`. The controller reads the current signal periodically (proposed interval: 60 seconds). Do not hard-code a one-time decision.

Controller algorithm:

```python
def choose_target(intensity, allowed, current, minimum_improvement=50):
    candidates = [r for r in allowed if r in intensity]
    if not candidates or current not in intensity or current not in allowed:
        return None  # fail closed; handle policy violations separately
    best = min(candidates, key=lambda r: intensity[r])
    if intensity[current] - intensity[best] >= minimum_improvement:
        return best
    return current
```

This is only the selection function. Implement the actual controller using the Python Kubernetes client (`pip install kubernetes`). Give it a dedicated ServiceAccount and narrowly scoped RBAC permissions to read and patch the target Deployment. Read current placement, check eligible node capacity, policy, signal freshness and SLOs; apply cooldown and estimated migration-cost checks. Patch the Deployment pod template node selector only when a better permitted target exists.

Example patch payload for `AppsV1Api.patch_namespaced_deployment`:

```python
patch = {"spec": {"template": {"spec": {"nodeSelector": {"demo-region": target}}}}}
```

Use the actual namespace and deployment name. Preserve other required scheduling constraints. Wait for the new rollout to become ready and verify pod placement and latency. If the rollout fails or SLOs are violated, restore the previous permitted placement and verify rollback. Record decisions and failures. Do not migrate stateful regional stores automatically.

Demo: start with QA on eu-a, set eu-b to a lower intensity, wait for the controller, and run `kubectl get pods -o wide`. Reverse the signal and repeat after cooldown. Change only the signal, never manually relocate the workload during the demonstration. Verify a prohibited node is never selected.

**Done:** The controller automatically changes actual Kubernetes workload placement and verifies health. Local node labels simulate geography; they do not prove real carbon savings. Hosted LLM inference remains external unless the provider explicitly supports region routing.

## 12. Milestone 8 – Monitoring and sustainability

**Owners:** Both. Instrument services with `prometheus-client`. Expose `/metrics`, configure Prometheus scrape targets using Kubernetes service discovery or service addresses, and connect Grafana to Prometheus.

| Metric | Type / purpose |
|---|---|
| rag_cache_hits_total / rag_cache_misses_total | Counters; cache effectiveness |
| rag_llm_calls_total | Counter; avoided calls comparison |
| rag_request_duration_seconds | Histogram; response time |
| rag_requests_total | Counter with bounded outcome labels |
| rag_document_processing_seconds | Histogram; indexing time |
| rag_carbon_intensity | Gauge by simulated region |
| rag_workload_relocations_total | Counter by bounded outcome |
| rag_estimated_energy_kwh_total | Estimated local energy, with documented measurement scope |

Example PromQL (5-minute window):

```promql
sum(rate(rag_cache_hits_total[5m])) / clamp_min(sum(rate(rag_cache_hits_total[5m])) + sum(rate(rag_cache_misses_total[5m])), 0.000001)
```

```promql
histogram_quantile(0.95, sum by (le) (rate(rag_request_duration_seconds_bucket[5m])))
```

Agree on SLOs before evaluation. Example demo targets, not measured results: p95 cache-hit latency below 1 second, p95 successful RAG latency below 15 seconds, no unauthorized answers in security tests. Adjust targets based on baseline measurements and provider limits.

For suitable local workloads, use CodeCarbon and document hardware, measurement interval and whether host/container energy is observable. Avoid double counting overlapping trackers. Estimated scenario emissions = energy in kWh × simulated carbon intensity in gCO2e/kWh. Compare identical workloads with/without cache and static/dynamic placement, including relocation overhead. Report hosted LLM call counts separately; do not claim measured provider energy or actual geographic savings without evidence.

**Done:** Grafana shows health, latency, cache behavior, carbon signals and adaptation outcomes. Evaluation distinguishes measured values from estimates.

## 13. Milestone 9 – CI/CD (start early)

Create `.github/workflows/ci.yml`:

```yaml
name: CI
on:
  push:
  pull_request:
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: '3.11'
      - run: python -m pip install -r requirements.txt
      - run: python -m pytest -q
      - run: docker build -f services/qa_service/Dockerfile -t rag-qa:ci .
```

Create at least one test before running CI. Example `tests/test_qa.py`:

```python
from fastapi.testclient import TestClient
from services.qa_service.main import app

def test_health():
    assert TestClient(app).get('/health').status_code == 200
```

This workflow is starter CI only. Extend it to build all images, publish commit-tagged images to an approved registry, deploy from a protected branch and verify rollout and smoke tests. For local Minikube, use a securely configured self-hosted runner with access to the cluster or an ephemeral CI cluster for deployment tests. Never run untrusted pull-request code on a privileged deployment runner. Keep secrets in GitHub/Kubernetes secret stores.

**Done:** GitHub Actions tests and builds automatically; the approved deployment workflow deploys and verifies Kubernetes workloads.

## 14. Final acceptance tests

| Scenario | Expected result |
|---|---|
| Valid upload | Pending then ready; searchable chunks |
| Invalid or unauthorized upload | Rejected; no indexing |
| Worker failure | Bounded retry or failed status; no duplicate chunks |
| First supported question | Cache miss, authorized RAG, sources |
| Repeat question | Valid cache hit; no new LLM call |
| TTL expires | New generation if supported |
| Document updated or permissions revoked | Old cached answer cannot be returned |
| Manager-only document requested by line staff | No restricted answer or source leakage |
| Unrelated question / LLM failure | Explicit failure; no cache write |
| No permitted region | No prohibited processing or storage |
| Carbon signal reverses | Automatic eligible workload relocation |
| Rollout failure | Verified rollback or explicit safe failure |
| Monitoring | Metrics and estimated emissions visible |
| CI/CD | Tests, builds and deployment verification pass |

Record actual results, screenshots and measurements in an evaluation document. Do not mark untested features as complete.

## 15. Team responsibilities and Git workflow

Proposed allocation:

| Pinar | Chantal | Both |
|---|---|---|
| README/setup, upload, database, queue, worker, embeddings, Kubernetes, CI/CD | QA, retrieval, LLM, Redis, cache policy, carbon controller | Identity/policy contract, frontend, monitoring, integration tests, ADRs, presentation |

Work in separate feature branches, create small commits, and review each other's pull requests. Example:

```bash
git status
git add services/upload_service/main.py
git commit -m "Add initial document upload endpoint"
git push -u origin feature/document-upload
```

Open a pull request on GitHub. Do not commit generated secrets or local environments. Each team member must be able to explain their implementation and the shared architecture.

## 16. Immediate next steps

- [ ] Both: confirm technology choices and shared contracts.
- [ ] Pinar: create upload endpoint and database schema.
- [ ] Chantal: create QA endpoint and test Redis independently.
- [ ] Pinar: run Kubernetes smoke test and initial CI.
- [ ] Both: integrate document processing with QA using synthetic test data.
- [ ] Both: prioritize end-to-end functionality, security and automatic carbon adaptation before optional enhancements.

## 17. Official documentation

- [FastAPI tutorial](https://fastapi.tiangolo.com/tutorial/)
- [pgvector](https://github.com/pgvector/pgvector)
- [RabbitMQ tutorials](https://www.rabbitmq.com/tutorials)
- [Redis documentation](https://redis.io/docs/latest/)
- [Docker Compose](https://docs.docker.com/compose/)
- [Kubernetes basics](https://kubernetes.io/docs/tutorials/kubernetes-basics/)
- [Kubernetes Python client](https://github.com/kubernetes-client/python)
- [Prometheus](https://prometheus.io/docs/introduction/overview/)
- [Grafana](https://grafana.com/docs/grafana/latest/)
- [CodeCarbon](https://codecarbon.io/)
- [GitHub Actions](https://docs.github.com/en/actions)

