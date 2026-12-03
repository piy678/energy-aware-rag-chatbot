# AI Assistant with Caching for Energy-Aware RAG Answers

> Ask once, answer many times, and do it with less energy.

This project is built around one real-life problem: a marketing team that asks the same questions about campaigns, claims and brand rules over and over, and every answer costs a large language model call. Our assistant answers from the company's own documents, reuses approved answers, respects who may read what, and uses a smaller model when the electricity grid is dirty.

**Team:** Chantal Peter, Pinar Yalcin

## The case: the marketing team of a mid-sized retailer

The company is fictional, but the situation is typical. Sixty people in marketing work on campaigns across Germany, Austria and the US. Before a campaign launches, the same questions come up dozens of times a week:

| Who asks | Question | What the assistant does | Why it matters |
|---|---|---|---|
| Marketing specialist, Berlin | "Which claims are approved for the spring campaign in Germany?" | Answers from approved documents. Cached for 48 hours. | Twelve colleagues ask the same thing. Only the first answer needs a model call. |
| Content writer, Vienna | "What tone does the brand guide require for social posts?" | Answers from the global brand guide. Cached for 7 days (proposed). | Stable content, reused for a week. |
| Campaign manager | "What is the tagline of the unreleased summer campaign?" | Answers, but never caches the result. Only campaign managers may read these documents. | Unreleased content must not leak or stay in a cache. |
| Marketing specialist, Vienna | "What is the EU price for product X?" | Uses only EU documents. A US price sheet is never used for an EU answer. | Data must stay in its region. |
| Anyone, weekday afternoon | Any question, while the grid is dirty | Uses a lighter model and a shorter answer limit. Cache rules stay the same. | Less energy per answer when the electricity is dirtiest. |

## The idea in one question

**How much energy can reusing answers save, without breaking access rules?**

We test this with three measurements:

1. **Cache hit rate:** how many questions are answered without a model call.
2. **CO₂ per answer:** estimated from the model tier and the carbon-intensity signal, and measured inside the containers with CodeCarbon.
3. **Baseline comparison:** the same question set run without the cache, to show the difference.

Quality matters as much as savings. Answers from the lighter model are checked against answers from the full model.

## How it works

1. An employee asks a question.
2. The system checks the employee's permissions for the candidate documents.
3. It looks up a cached answer with a key built from the normalised question, the document version and the permitted scope.
4. A valid hit returns the stored answer with its sources.
5. Otherwise the system retrieves passages the employee may read, checks which regions are allowed, chooses the model tier for the current carbon intensity, generates the answer, and caches it if the content type allows.

## Architecture

The backend is split into five services:

| Component | Responsibility |
|---|---|
| Frontend (web app) | Upload documents, ask questions, show answers, sources and processing status |
| QA service | Authentication, permission check, cache lookup, answer generation, model tier selection |
| Access & Policy service | Decides who may read which document and who may upload (ADR-005) |
| Upload service | Receives documents and access rules, publishes a `document.uploaded` message |
| Document worker | Creates embeddings and stores chunks and vectors |
| Time service | Removes expired or outdated cache entries (ADR-006) |

Supporting infrastructure: a message queue, Redis (answer cache), a database (documents, access rules, chunks, vectors), hosted language-model and embedding APIs, and a simulated carbon-intensity signal. Services run in Docker containers on Kubernetes. Prometheus collects metrics; CodeCarbon measures container energy (ADR-012).

## Use cases

| ID | Use case | Relationship |
|---|---|---|
| UC1 | Answer a Question Using Authorized Company Documents | Extended by Generate Answer Using RAG; includes Verify Permitted Regions |
| UC2 | Process and Index Company Documents | Includes Manage Document Access Permissions; extended by Update Document |
| UC3 | Adapt AI Workloads to Carbon Intensity | Included by Generate Answer Using RAG; includes Verify Permitted Regions |

Full descriptions: `use_case_descriptions_v2.docx`.

## Decisions

All architecture decisions (ADR-001 to ADR-013) are in `architecture_v2.docx`, chapter 4. The most important for the marketing case:

- **ADR-004:** permission check before the cache is read.
- **ADR-009:** one fixed low-carbon region, no moving of requests between regions.
- **ADR-010:** carbon adaptation changes the model tier, not the cache lifetime.
- **ADR-011:** cache lifetime per content type; unreleased and HR content is never cached.

## Open questions

- **ADR-005:** where the permission check runs. Recommended: Access & Policy service.
- **ADR-009:** which low-carbon region and which carbon-intensity source.
- **Update Document:** extends UC2 (specification) or is included in it.
- **Manage Document Access Permissions:** part of UC2 or part of the upload.
- **Naming:** align team definition with specification names.

## Repository

| Path | Content |
|---|---|
| `architecture.docx` | Architecture document |
| `use_case_descriptions.docx` | Use case descriptions |
| `diagrams/` | Sequence, component and use case diagrams (draw.io and PlantUML) |

Diagrams are being updated to version 2. PlantUML files render at [plantuml.com](https://www.plantuml.com/plantuml) or with a PlantUML extension in VS Code.

### Kubernetes prerequisites

Before applying the manifests in `k8s/`, create the two resources they depend on. Both are created from local files and are not stored in Git.

1. **Secret `rag-secrets`** from the local `.env` file (keys `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `RABBITMQ_USER`, `RABBITMQ_PASSWORD`):

   ```powershell
   kubectl create secret generic rag-secrets --from-env-file=.env
   ```

2. **ConfigMap `postgres-init`** from `database/init.sql` (runs once when the Postgres volume is empty):

   ```powershell
   kubectl create configmap postgres-init --from-file=init.sql=database/init.sql
   ```

If a resource already exists, the command fails with `AlreadyExists`. Delete it first (`kubectl delete secret rag-secrets` or `kubectl delete configmap postgres-init`), or ignore the error if the existing resource is correct.

Then apply the manifests:

```powershell
kubectl apply -f k8s/
```

## Monitoring (Prometheus and Grafana)

The monitoring stack runs in the `monitoring` namespace and is installed with the kube-prometheus-stack Helm chart.

```
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo update
helm install monitoring prometheus-community/kube-prometheus-stack --version 94.4.0 --namespace monitoring --create-namespace
```

Check the installation with:

```
helm list -n monitoring
```

The app and controller are scraped through ServiceMonitors in `k8s/`. They need the label `release: monitoring` so that Prometheus picks them up.

## How the system works (current state)

- **Carbon-aware tier:** The carbon controller reads a simulated carbon signal per region. Above 300 gCO2e/kWh the QA service uses the light model (llama3.2:1b), otherwise the standard model (llama3.2:3b).
- **Region placement:** The carbon controller moves the `rag-qa` pod to a permitted region (eu-a, eu-b) by patching its nodeSelector. It verifies the rollout and rolls back after 90 s if the pod is not ready. There is a 240 s cooldown between moves. us-a is prohibited (ADR-009).
- **Caching:** Answers are cached in Redis per region, with a TTL per document category. Every cache hit is checked again for permissions and document versions. After generation there is a recheck before an answer is served.
- **CO2 estimates:** 2.0 Wh per standard answer and 0.7 Wh per light answer. On a cache hit, the avoided CO2 uses the tier a new call would use today.
- **Modes:** `USE_DB=0` uses built-in demo passages. `USE_DB=1` reads the uploaded documents from PostgreSQL.
- **No separate services:** There is no time service, no hosted LLM and no separate policy service.

## Known gaps

- New uploads do not invalidate cached answers yet. The cache key still uses a fixed corpus revision (`c1`).
- The identity is a demo header (`x-demo-user`), not real authentication.
- The carbon signal is simulated, so the CO2 values are estimates.

## Status

Design phase. The architecture decisions are proposals until the team accepts them. The marketing scenario is the reference case for demos and evaluation.
