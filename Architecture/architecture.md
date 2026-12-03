# Architecture: AI Assistant with Caching for Energy-Aware RAG Answers

Team: Chantal Peter, Pinar Yalcin
Version: 2.2 (markdown), based on architecture_v2 dated 2026-11-26
Repository: https://github.com/piyy678/energy-aware-rag-chatbot

Status legend: **Accepted** = agreed by the team or required by the course. **Proposed** = recommended, team must confirm. **Open** = no decision yet.

Claims rule: targets are goals, not results. Simulated carbon data demonstrates policy behaviour; it does not prove real carbon savings. Estimates are always labelled as estimates.

## Scope and goals

Employees ask questions about company documents they are allowed to read. Answers are generated with retrieval-augmented generation (RAG), cached where the content type allows it, and produced with a model tier that depends on the current grid carbon intensity. The system reports cache hit rate, average response time, and estimated and measured CO₂.

### In scope
- Employee authentication and role-based access (Senior Manager, Line Staff)
- Document upload, processing, and indexing
- Question answering with sources
- Permission checks before any cache read
- Content-based cache TTLs
- Carbon-aware model tier selection (simulated carbon signal)
- Kubernetes deployment, CI/CD, monitoring, and carbon measurement

### Deliberately out of scope (initial version)
- Semantic cache matching (deferred, see ADR-003)
- Cross-region request routing at run time (see ADR-009)
- Training or fine-tuning any model (see ADR-007)
- Real-time carbon data; the signal is simulated (see ADR-010)
- Graphical administration interface; document access is managed through the Upload Service

### Business scenario and assumptions
- A multinational company uses an AI assistant for internal documents such as marketing campaigns, pricing reports, and sales training.
- Each document has a home region and a tag (regional or global) plus an access rule.
- Legal and data-residency rules take precedence over carbon. Regional data does not leave its region.
- A cached answer is delivered only if the asker holds the permissions for every document the answer uses.
- Answers are generated with RAG to reduce made-up answers and to show sources.

## Functional requirements

| ID | Requirement | Use case |
|---|---|---|
| FR-01 | Employees log in and get a role (Senior Manager or Line Staff) | UC1 |
| FR-02 | Employees submit questions through a web chat | UC1 |
| FR-03 | The system returns answers with their document sources | UC1 |
| FR-04 | The system checks permissions before it reads the cache | UC1 |
| FR-05 | The system returns a cached answer when it is valid and permitted | UC1 |
| FR-06 | The system generates a new answer with RAG when the cache cannot help | UC1 |
| FR-07 | The system caches eligible answers with a TTL based on content type | UC1 |
| FR-08 | The system selects the model tier from the current carbon intensity | UC3 |
| FR-09 | Administrators upload documents and set access rules | UC2 |
| FR-10 | The system processes documents asynchronously and shows their status | UC2 |
| FR-11 | Updated documents invalidate the affected cache entries | UC2, ADR-006 |
| FR-12 | The system reports cache hit rate, response time, and estimated CO₂ | Non-functional |

## Use cases

| ID | Use case | Actors | Relationships |
|---|---|---|---|
| UC1 | Answer a Question Using Authorized Company Documents | Employee (Senior Manager, Line Staff), Local LLM | Includes Verify Permitted Regions (**Open**, see section 12). Extended by Generate Answer Using RAG (condition: no valid and authorized cached answer). |
| UC2 | Process and Index Company Documents | Document Administrator | Includes Manage Document Access Permissions. Extended by Update Document (condition: document is updated). |
| UC3 | Adapt AI Workloads to Carbon Intensity | Carbon Signal Provider (simulated) | Included by Generate Answer Using RAG (runs on every generation). |

Detailed use case descriptions (preconditions, main flow, alternative flows, expected results) are in `use_case_descriptions_v2.docx`.

### Why these use cases matter for the architecture
- **UC1** connects the frontend, QA service, access check, cache, document database, and LLM API.
- **UC2** is asynchronous, so upload speed does not depend on indexing speed.
- **UC3** changes how each answer is generated without changing cache rules or the deployment region.

### How the use cases relate
- UC1 is the normal path. Generation (the extension of UC1) runs only when no valid, authorized cached answer exists: no match, expired entry, changed document, time-sensitive question, or failed permission check.
- UC3 runs on every generation, so every new answer is produced with a tier chosen for the current carbon intensity.
- UC2 runs independently of employee questions.

```plantuml
@startuml
title Energy Aware RAG Assistant: Use Case Diagram 

left to right direction
skinparam linetype polyline
skinparam backgroundColor white
skinparam shadowing false
skinparam defaultFontName Arial
skinparam arrowColor #1F6FB2
skinparam arrowThickness 1.2
skinparam actorBackgroundColor #FFF4E5
skinparam actorBorderColor #C77700
skinparam usecaseBackgroundColor #E8F4FD
skinparam usecaseBorderColor #1F6FB2
skinparam usecaseFontSize 13
skinparam rectangleBackgroundColor #F7FBFF
skinparam rectangleBorderColor #5A6B7B
skinparam noteBackgroundColor #FFFBE6
skinparam noteBorderColor #E0B000

actor "Senior Manager" as SM
actor "Line Staff" as LS
actor "Employee" as EMP
actor "Document Administrator" as ADM
actor "Hosted AI Provider\n(LLM and embeddings)" as AI <<external>>
actor "Carbon Signal Provider" as CSP <<external>>

SM --|> EMP
LS --|> EMP

rectangle "Energy Aware RAG Assistant" {
  usecase "Answer a Question Using\nAuthorized Company Documents" as UC1
  usecase "Generate Answer\nUsing RAG" as UC1A
  usecase "Verify Permitted\nRegions" as VPR
  usecase "Adapt AI Workloads\nto Carbon Intensity" as UC3
  usecase "Process and Index\nCompany Documents" as UC2
  usecase "Manage Document Access\nPermissions" as MAP
  usecase "Update Document" as UPD
}

EMP --> UC1
ADM --> UC2
ADM --> UPD

UC1 ..> VPR : <<include>>
UC1A ..> UC1 : <<extend>>
UC1A ..> UC3 : <<include>>
UC3 ..> VPR : <<include>>
UC2 ..> MAP : <<include>>
UPD ..> UC2 : <<extend>>

UC1A --> AI
UC2 --> AI
UC3 --> CSP

note right of UC1A
  Condition: no valid and
  authorized cached answer
end note

legend right
  Include: always executed part (base -> included)
  Extend: optional, conditional part (extension -> base)
endlegend
@enduml
```

## Non-functional requirements and targets

Targets marked *Proposed* must be measured during the demo. Targets marked *Open* need a decision first.

| Category | Requirement | Target | Status |
|---|---|---|---|
| Performance | Cached answers return faster than generated answers | Cache hit p95 under 1 s | Proposed |
| Performance | Generated answers | p95 under 5 s, measured to final checked response | Proposed |
| Sustainability | Reduce LLM calls | Cache hit rate target, set after first test run | Open |
| Sustainability | Report estimated CO₂ per answer | Method in section 11 | Proposed |
| Security | Employees only see permitted documents and answers | Zero cached answers served without a passed permission check (tested) | Proposed |
| Reliability | Failed containers restart | Kubernetes restart policy and health probes | Accepted (course) |
| Reliability | Processing failures do not block answers | Answers work while the Document Worker is down | Proposed |
| Scalability | Backend services run with multiple replicas | At least 2 replicas for QA Service in the demo | Proposed |
| Availability | Service availability | 99 % (measurement period and scope to be defined) | Open |
| Data privacy | Data stays in permitted regions | Per ADR-009 and the open region decision | Open |
| Maintainability | Services deploy independently | Separate container images per service | Proposed |
| Observability | Cache hit rate, response time, CO₂ visible | Prometheus dashboards for all three | Accepted (course) |

## Components

| Component | Responsibility | Use cases | Named interfaces (uses / is used by) |
|---|---|---|---|
| Web Frontend | Submit questions, show answers and sources, show document processing status | UC1, UC2 | Question API (to QA Service); Document API (to Upload Service) |
| Upload Service | Receive document and access rules, check administrator permission, store document, publish document.uploaded | UC2 | Authorization (to Access & Policy); Publish (to Message Queue); Store (to Document Database) |
| Message Queue | Delivers document.uploaded to the Document Worker; keeps messages until acknowledged | UC2 | Consume (to Document Worker) |
| Document Worker | Load document, split into chunks, create embeddings, store chunks and vectors, set status | UC2 | Embed (to Embedding API); Store (to Document Database) |
| QA Service | Authenticate user, check permission, read cache, generate RAG answer, choose model tier, write cache, record metrics | UC1, UC3 | Authorization (to Access & Policy); Cache (to Redis); Query (to Document Database); Generate (to LLM API); Carbon intensity (to Carbon Signal Provider); Metrics (to Monitoring) |
| Access & Policy Service | Decide document access for users and administrator actions; owns role and permission rules | UC1, UC2 | Decide (from QA Service and Upload Service); Policy store (to Document Database) |
| Redis Cache | Stores answers with TTL and scoped keys; sources and document version stored with each entry | UC1 | Lookup and store (from QA Service) |
| Document Database | Documents, metadata, access rules, chunks, vectors | UC1, UC2 | Read and write (from Upload Service, Document Worker, QA Service, Access & Policy) |
| Carbon Signal Provider (simulated) | Provides carbon intensity (gCO₂eq/kWh) for the deployment region over time | UC3 | Intensity (to QA Service) |
| Local LLM (Ollama) and embedding model | Generate answers with llama3.2:3b (standard) and llama3.2:1b (light); embeddings with all-MiniLM-L6-v2 | UC1, UC2, UC3 | Called by QA Service and Document Worker (ADR-007) |
| Monitoring (Prometheus, Grafana) | Collects cache hit rate, response time, estimated CO₂ saved; CodeCarbon measures container energy | Non-functional | Metrics (from QA Service, Document Worker, Upload Service) |

Note: the deployment region is fixed (ADR-009). The carbon signal changes the model tier and token limit inside that region, not the region itself (ADR-010).

### Component diagram

```plantuml
@startuml
title Energy-Aware RAG Chatbot – Component Diagram

skinparam componentStyle rectangle
skinparam shadowing false
skinparam defaultFontName Arial

actor "Employee\n(Senior Manager, Line Staff)" as EMP
actor "Document Administrator" as ADM
component "Carbon Intensity Provider" as CIP <<external>>
component "Local LLM & Embedding Provider\n(US / EU Endpoints)" as HOST <<external>>

rectangle "Energy-Aware RAG Chatbot System" {
  component "Web Chatbot" as WEB
  component "RAG Orchestrator" as RAG
  component "LLM Manager" as LLM
  component "Document Service" as DOC
  component "Message Queue" as MQ
  component "Monitoring Service" as MON
  database "Documents Database" as DB
  database "Redis Cache" as REDIS
}

EMP --> WEB
ADM --> WEB

WEB -- DOC : Upload REST API
WEB ..> RAG : QA REST API

RAG <--> REDIS
RAG <--> DB
DOC --> DB

DOC <--> MQ
DOC ..> HOST : Embedding API

RAG --> LLM : Carbon-aware LLM API
LLM ..> HOST : Inference API
CIP --> LLM : Carbon Signal API

RAG ..> MON : Metrics API
@enduml
```

## Separate checks

Several checks run on each request. They have different purposes and must not be mixed.

| Check | Purpose | Effect |
|---|---|---|
| Permission check (ADR-004, ADR-005) | Decide which documents the user may use | Denies the request or limits the cache key to permitted documents |
| Freshness check (ADR-006) | Confirm the cache entry matches the current document version | Treats a mismatch as a miss |
| Content rule (ADR-011) | Decide whether the answer may be cached at all | Sensitive or volatile content is never written to Redis |
| Carbon policy (ADR-010) | Choose the model tier and token limit | Changes cost and quality of a generated answer, never the TTL or region |

A cache hit is valid only when the permission check passes and the freshness check passes. Passing one check does not imply the other.

## Architecture Decision Records

### ADR index

| ADR | Title | Status |
|---|---|---|
| 001 | Microservices with REST client-server frontend | Proposed |
| 002 | Asynchronous document processing through a message queue | Proposed |
| 003 | Redis as the answer cache with a time-to-live | Proposed |
| 004 | Permission check before the cache is read | Proposed |
| 005 | Location of the permission check | Accepted (prototype: shared policy module) |
| 006 | Cache freshness: check on every hit, Redis TTL for expiry | Accepted (Time Service dropped) |
| 007 | Local language and embedding models | Accepted (revised, replaces hosted APIs) |
| 008 | Docker containers orchestrated by Kubernetes | Accepted (course) |
| 009 | Placement of the stateless QA service across permitted regions | Accepted (revised) |
| 010 | Carbon-aware workload adaptation (UC3) | Accepted (threshold is an assumption) |
| 011 | Content-based cache rules | Accepted |
| 012 | Monitoring and carbon measurement | Accepted (tools), method Proposed |
| 013 | Delivery pipeline with GitHub Actions | Proposed |

### ADR-001: Microservices with REST client-server frontend
- **Status:** Proposed
- **Context:** Document processing is bursty and slow; question answering must be fast. Their scaling needs differ.
- **Options:** (a) Monolithic backend: simpler, but workloads compete for resources. (b) Microservices: Upload, QA, Document Worker, Access & Policy.
- **Decision:** Option (b). The frontend talks to the backend through REST APIs.
- **Consequences:** Services scale and deploy independently; processing failures do not block answers. More operational overhead (service discovery, inter-service authentication, monitoring).
- **Sustainability trade-off:** Independent scaling avoids idle capacity for the slower document workload. Each extra service adds base resource use; keep the number of services to the four listed.

### ADR-002: Asynchronous document processing through a message queue
- **Status:** Proposed
- **Context:** Uploaded documents must be split, embedded, and stored before search; the upload must not wait for this.
- **Options:** (a) Synchronous processing in the upload request: simpler, but slow and fragile. (b) Message queue with a Document Worker.
- **Decision:** Option (b). The Upload Service publishes document.uploaded; the Document Worker consumes it and stores chunks and vectors.
- **Consequences:** Upload returns quickly; failed work is retried because messages stay queued until acknowledged. Users wait before a document is searchable, so the frontend shows status.
- **Sustainability trade-off:** Work runs when the worker has capacity. Retries cost energy, so limit the retry count.

### ADR-003: Redis as the answer cache with a time-to-live
- **Status:** Proposed
- **Context:** Employees often ask similar questions about the same documents. Each repeated model call costs energy, money, and latency.
- **Options:** (a) Key by question text only: can leak restricted or outdated answers. (b) Key by normalised question + policy revision + corpus revision (fixed c1 in this version) + user's allowed scope + region, with TTL. (c) Semantic matching: deferred to a later version.
- **Decision:** Option (b). A hit returns the stored answer and sources without calling the model.
- **Consequences:** Repeated questions skip the AI call. Entries are invalidated when sources change (ADR-006). Scope, revisions and region in the key, together with the version check from ADR-006, prevent stale answers and cross-user leaks.
- **Sustainability trade-off:** Every hit avoids one model call, which is the main energy saving. TTLs stay at the content-type values (ADR-011), so carbon adaptation does not make answers live longer.

### ADR-004: Permission check before the cache is read
- **Status:** Proposed
- **Context:** Documents may be restricted. A cached answer built from a restricted document must not reach a user who cannot read it.
- **Options:** (a) Check only on cache misses: faster hits, but a cached answer could reach a user who lost access. (b) Check before the cache is read, on every request.
- **Decision:** Option (b). Order per request: authenticate, check permission for the candidate documents, read cache with a key scoped to the permitted documents, call the model only on a miss. A failed check returns a denial.
- **Correction:** Version 1 of the sequence diagram read the cache before the check. This is corrected here and in the sequence flows.
- **Consequences:** The check runs on every request and adds a small latency. Permission changes apply on the next request because permissions are not cached.
- **Sustainability trade-off:** The check is a small lookup compared with a model call, so its energy cost is negligible.

### ADR-005: Location of the permission check
- **Status:** Accepted (prototype). Changes the earlier recommendation of a separate service.
- **Context:** Permission rules are needed by the QA Service and the Upload Service. The implementation guide allows a shared policy module for a small prototype.
- **Options:** (a) Shared policy module plus permission data in the document database. (b) Separate Access & Policy Service called over the network.
- **Decision:** Option (a). Each document row carries `category`, `scope` (`regional` or `global`), `region` and `allowed_roles`. The QA Service enforces them inside the retrieval SQL (`status = 'ready'`, role in `allowed_roles`, `scope = 'global'` or region permitted), so a document the user may not read never leaves the database. Users and roles come from `shared/policy.py`; the `x-demo-user` header is a labelled demo identity, not real authentication.
- **Consequences:** No extra service and no extra network call per request. The rules live in code, so a role change needs a redeploy, and the role and category names are repeated in the Upload Service (`CATEGORIES`, `ROLES`); they must be kept in sync. `POLICY_REVISION` is part of the cache key, so a policy change makes old cache entries unreachable.
- **Sustainability trade-off:** One in-process check and one SQL filter per request cost far less energy than a model call or an extra service.
- **Limitation:** The Upload Service has no identity check yet (its image contains only its own folder, so it cannot import the shared module). TO DO: shared demo identity for `/upload`.

### ADR-006: Cache freshness: check on every hit, Redis TTL for expiry
- **Status:** Accepted. The Time Service from the original proposal is not built.
- **Context:** A cached answer becomes invalid when its TTL ends, a source document changes, or the user's permission changes.
- **Options:** (a) Redis TTL only. (b) Scheduled Time Service that removes changed entries. (c) Redis TTL plus a synchronous check of version and permission on every hit.
- **Decision:** Option (c). Every cache entry stores the document versions it was built from. On every hit the QA Service asks the database for the current state of those documents (`current_state`): all must still be `ready`, readable for the user, and at the stored version, otherwise the entry counts as invalid and the answer is generated again. After generation, the same check runs again; if a document changed meanwhile, the request ends with HTTP 409 and nothing is stored. If the database cannot be reached, a cached answer is never served unverified. Expiry is done by the Redis TTL.
- **Consequences:** Stale or no-longer-permitted answers are never returned, independent of any cleanup schedule. Invalid entries stay in Redis until their TTL ends (small memory cost). One small database lookup per hit. A new document that would improve an old answer does not invalidate it before the TTL ends, because `CORPUS_REVISION` is a fixed value in this version.
- **Sustainability trade-off:** One indexed lookup per hit is far cheaper than the avoided model call; no background job runs.

### ADR-007: Local language and embedding models
- **Status:** Accepted (revised). Replaces the hosted-API proposal.
- **Context:** The prototype runs on laptops. Hosted APIs would need keys and data-protection checks, and their energy cannot be measured. The guide allows local models if an ADR says so.
- **Options:** (a) Hosted APIs. (b) Local models: embeddings with `all-MiniLM-L6-v2` (384 dimensions, used by the Document Worker and the QA Service) and answer generation through Ollama.
- **Decision:** Option (b). Two tiers (ADR-010): standard `llama3.2:3b` and light `llama3.2:1b`, set through `MODEL_STANDARD` and `MODEL_LIGHT` (the code defaults are placeholder names). Document text is passed to the model as untrusted data inside `<passages>` tags, and the system prompt tells the model not to follow instructions found there. If the model is unreachable, the service answers HTTP 502 and stores nothing.
- **Consequences:** No data leaves the machine and local compute can be measured (CodeCarbon, Kepler). Answer quality is lower than a hosted model, and speed depends on the laptop (about 2.6 s per generated answer on the test laptop). Generation is off by default (`USE_OLLAMA=1` switches it on), so tests and demos run without a model.
- **Sustainability trade-off:** Small models use less energy per answer. The per-answer energy values in the metrics (`ENERGY_WH`: 2.0 Wh standard, 0.7 Wh light) are assumptions and still have to be replaced with measured values.

### ADR-008: Docker containers orchestrated by Kubernetes
- **Status:** Accepted (course requirement)
- **Context:** Several services must be built, deployed, scaled, and restarted reliably.
- **Options:** (a) Virtual machines with manual deployment. (b) Docker containers on Kubernetes.
- **Decision:** Option (b). Package each service in a Docker container and deploy with Kubernetes.
- **Consequences:** Services scale independently, so only needed capacity runs. Kubernetes adds operational complexity that a small team must maintain.
- **Sustainability trade-off:** Scaling replicas down when load is low reduces idle energy use.

### ADR-009: Placement of the stateless QA service across permitted regions
- **Status:** Accepted (revised). The "single fixed region" proposal is replaced, following the implementation guide.
- **Context:** The team scenario has an EU and a US deployment. Documents have a home region and must not leave it. The QA Service itself is stateless and can run in any permitted place. Electricity carbon intensity differs between places and over time.
- **Options:** (a) One fixed region. (b) Two fixed regional deployments. (c) Move the stateless QA service between permitted regions or nodes when another place is cleaner, with the law check first.
- **Decision:** Option (c). A control loop (`services/carbon_controller`) reads the carbon signal every 20 s in the demo manifest (60 s is the code default) and calls `choose_target`: (1) if the current placement is not permitted, move to the cleanest permitted one (law first); (2) if there is no usable signal (missing, broken, or older than 300 s), keep the placement; (3) otherwise move only if the gain is at least 50 gCO2e/kWh and the last move was more than 300 s ago (the demo manifest uses 240 s). Both numbers are assumptions. Data does not move: each region has its own Redis (EU on port 6379, US on 6380), and documents are filtered by region in SQL. The controller applies a move by patching the Deployment's `nodeSelector` (label `demo-region`).
- **Consequences:** Cleaner placement without moving data. Cache entries are never shared between regions because the region is part of the cache key. Implementation status: implemented, tested and shown on a two-node Minikube cluster. The controller moved the `rag-qa` Deployment from node `minikube` (`eu-a`) to `minikube-m02` (`eu-b`), waited until the new pod was Ready on the labelled node, and only then removed the old pod. When the target node could not start the pod (node cordoned), the move timed out after 90 s and the controller rolled back to the previous placement and verified it. A failed move also starts the cooldown; a cooldown equal to the rollout timeout caused repeated retries, so the demo cooldown is 240 s. The controller exposes `rag_carbon_intensity{region}` and `rag_workload_relocations_total{outcome}` on port 9100. The QA pod in the cluster runs with USE_DB=1. Postgres, RabbitMQ, the upload service and the document worker run in Kubernetes.
- **Limitations:** On one laptop the "regions" are Minikube node labels (for example `eu-a`, `eu-b`, `us-a`), so data residency is demonstrated logically, not physically. The signal is simulated and is an average intensity, not the marginal intensity of the extra load. The controller's rule for a missing signal (keep the placement) differs on purpose from the QA Service's rule (standard tier, ADR-010): moving a workload on unknown data is riskier than answering with the standard model.
- **Sustainability trade-off:** Running where electricity is cleaner reduces emissions per answer; a move costs a restart, so the cooldown and the minimum gain prevent unnecessary moves.

### ADR-010: Carbon-aware workload adaptation (UC3)
- **Status:** Accepted. The threshold is an assumption until the evaluation supports it.
- **Context:** When the grid is dirty, each answer should use less energy, without changing the content-based TTLs (ADR-011) or the data placement rules (ADR-009).
- **Options:** (a) Longer TTL when the grid is dirty. (b) Change model tier and token limit. (c) Delay requests.
- **Decision:** Option (b). If the intensity of the user's region is at or above `CARBON_HIGH_INTENSITY` (default 300 gCO2e/kWh, assumption), use the light tier with 200 output tokens; otherwise the standard tier with 512 tokens. If no reading is available, use the standard tier. The tier used is stored with the cached answer and returned with every response. TTLs are never changed by the carbon signal. Shown live: at EU = 350 the answer was generated by the light tier, at EU = 180 by the standard tier.
- **Consequences:** Answers generated on a dirty grid may be of lower quality. This still has to be measured (light versus standard tier on the same questions). A cached answer keeps the tier it was generated with.
- **Estimate of emissions (SCI):** per answer, ((E x I) + M) per R, with E from the tier (placeholder values, to be replaced by measurements), I the regional intensity at request time, and M the embodied emissions share. Metrics: `cache_requests_total{result,region}`, `llm_calls_total{tier}`, `estimated_co2_grams_total{tier}`, `co2_saved_grams_total` (a cache hit counts as one avoided standard-tier call), `answer_latency_seconds{cached}`, `request_errors_total{status}`.
- **Sustainability trade-off:** The light tier reduces energy per answer; cache hits remove the model call altogether, which is the larger saving.
- **Implemented:** every response carries the CO2 estimate (`co2_grams` for a generated answer, `co2_saved_grams` for a cache hit); the Ask page shows it.
- **TO DO:** count requests answered without a signal as a metric.

### ADR-011: Content-based cache rules
- **Status:** Accepted.
- **Context:** Freshness needs differ by content: sales training 7 days, company policy 7 days, campaigns 48 h, pricing 24 h; HR personal data and unreleased products are never cached.
- **Options:** (a) One TTL for everything. (b) TTL per category, with 0 for sensitive or volatile content.
- **Decision:** Option (b). The category of each document is stored in the database (`documents.category`). The lifetime of an answer is the shortest lifetime of the categories of the documents it is built from; if any category is 0 or unknown, the answer is never stored (`ttl_for_categories`). Questions containing time-sensitive words (for example "today", "now", "latest", "fresh") bypass the cache. A demo setting (`DEMO_TTL_SECONDS`) can only shorten a lifetime, never lengthen it and never make a 0 cacheable.
- **Consequences:** Sensitive content is never written to Redis. Those answers always cost a model call. The word list for time-sensitive questions is a simple heuristic and misses some cases.
- **Sustainability trade-off:** The cache is used where the saving is large and the risk is low.

### ADR-012: Monitoring and carbon measurement
- **Status:** Accepted (course requirement for the tools); estimation method Proposed
- **Context:** The project must report cache hit rate, response time, and estimated and measured CO₂, and check SLOs under a simulated carbon signal.
- **Options:** (a) Carbon numbers from provider reports only. (b) Estimates from the simulated signal and tier, plus measured container energy with CodeCarbon (which only measures inside containers). (c) Measure everything on the host.
- **Decision:** Option (b). Prometheus collects metrics from the QA Service, Document Worker, and Upload Service. CodeCarbon measures container energy. SLOs are defined for response time and cache hit rate (section 4) and checked under the simulated carbon signal.
- **Consequences:** Clear reporting of what is measured and what is estimated. Measurement adds a small overhead.
- **Sustainability trade-off:** Measurement is itself a cost; keep the sampling interval moderate.

### ADR-013: Delivery pipeline with GitHub Actions
- **Status:** Proposed
- **Context:** Each change must be built, tested, and deployed the same way, and the team needs a reliable path to Kubernetes.
- **Options:** (a) Manual build and deploy. (b) GitHub Actions: build images, run tests, deploy to Kubernetes. (c) Another CI tool (for example Jenkins): more setup for a small team.
- **Decision:** Option (b), in two workflows.
  - CI (`.github/workflows/ci.yaml`) runs on GitHub-hosted runners on every push to `main`: a Python compile check, the tests with Redis services, and the image builds.
  - CD (`.github/workflows/cd.yaml`) runs on a self-hosted Windows runner next to a local Minikube cluster. It runs on push to `main` and manually (`workflow_dispatch`). It builds the images, loads them into Minikube, applies `k8s/`, sets the new image tags and waits for the rollouts.
- **Consequences:** Repeatable deployments with less risk of manual error. The demo deployment depends on the runner machine being online with Minikube and Docker running. A hosted runner cannot reach a local cluster (see the open decisions).
- **Sustainability trade-off:** Cache dependencies and skip unchanged services to avoid unnecessary builds.

## Sequence flows

### Flow table

| Flow | Steps | ADRs |
|---|---|---|
| UC1 cache lookup | Employee submits question; QA Service authenticates; Access & Policy checks permission for candidate documents; Redis read with scoped key; on hit, Document Database verifies document version; answer returned. On miss, a failed check, or a version mismatch, go to generation. | 001, 003, 004, 005 |
| UC1 generation with UC3 | QA Service loads authorized passages; Verify Permitted Regions (**Open**); reads carbon intensity; selects model tier and token limit; calls Local LLM; writes cache entry if content is cacheable; records metrics; returns answer and sources. | 007, 009, 010, 011, 012 |
| UC2 upload and access | Administrator uploads document with access rules; Upload Service checks administrator permission (Access & Policy); on allowed, checks file type; on unsupported type, rejects; stores document and rules; publishes document.uploaded; returns processing status. Denied branch returns an error. | 002, 005 |
| UC2 processing | Document Worker consumes document.uploaded; loads content; creates embeddings; stores chunks and vectors; sets status ready; acknowledges. On failure sets status not ready and records error; negative acknowledgement for retry. | 002, 007 |
| Update Document | Administrator uploads new version; Upload Service stores it; Document Worker re-indexes; Time Service removes cache entries for the old document version. | 006 |
| Freshness (Time Service) | On schedule: find expired entries and changed documents; delete affected answers in Redis. | 006 |

### UC1 cache lookup (permission before cache, ADR-004)

```plantuml
@startuml
title Cache Hit / Miss

skinparam backgroundColor #FFFFFF
skinparam defaultFontName Arial
skinparam defaultFontSize 13
skinparam shadowing false
skinparam ArrowColor #334155
skinparam ArrowThickness 1.5
skinparam SequenceLifeLineBorderColor #94A3B8
skinparam ParticipantPadding 28
skinparam sequenceMessageAlign center
skinparam NoteBackgroundColor #FEFCE8
skinparam NoteBorderColor #E2D9A0

autonumber "<b>[0]</b>"

actor "Employee\n(Senior Manager / Line Staff)" as EMP #FDF4FF
participant "Web Frontend" as UI #F0FDFA
participant "RAG Orchestrator" as Orch #FFF7ED
participant "Redis Cache" as Cache #ECFEFF
participant "Document Database" as DB #F0FDF4
participant "Monitoring Service" as Mon #F5F3FF

EMP -> UI : Submit question
UI -> Orch : POST /ask (question, userToken)
Orch -> Orch : Authenticate user & resolve role\n(Manager vs. Line Staff)

alt#FDBA74 #FFF7ED Question needs real-time / time-sensitive info
    Orch -> Orch : Bypass cache, hand over to UC2 (RAG)
else #CBD5E1 #F8FAFC Cacheable query type
    Orch -> Cache : Search identical or semantically\nsimilar question

    alt#86EFAC #F0FDF4 Matching cache entry found
        Cache --> Orch : Cached answer, sourceDocIDs,\ncachedVersion, expiry
        Orch -> DB : Verify entry not expired,\ndoc unchanged & role permitted

        alt#86EFAC #F0FDF4 Cache hit: valid, fresh & authorized
            DB --> Orch : Authorized & up to date
            Orch -> Mon : Log cache hit, responseTime,\nestimated CO2 saved
            Orch --> UI : Return cached answer + sources
            UI --> EMP : Display answer & sources
        else #FCA5A5 #FEF2F2 Cache miss: expired, doc changed or unauthorized
            DB --> Orch : Invalid / unauthorized
            Orch -> Mon : Log cache miss\n(invalidated / unauthorized)
            Orch -> Orch : Hand over to UC2\n(Dynamic Carbon-Aware RAG)
        end

    else #FCA5A5 #FEF2F2 No matching cache entry (cache miss)
        Cache --> Orch : Cache miss
        Orch -> Mon : Log cache miss
        Orch -> Orch : Hand over to UC2\n(Dynamic Carbon-Aware RAG)
    end
end
@enduml
```

### UC3 carbon-aware generation (proposed)

```plantuml
@startuml
title Carbon-aware RAG-Answere: Sequenzdiagramm

skinparam backgroundColor #FFFFFF
skinparam defaultFontName Arial
skinparam defaultFontSize 13
skinparam shadowing false
skinparam ArrowColor #334155
skinparam ArrowThickness 1.5
skinparam SequenceLifeLineBorderColor #94A3B8
skinparam ParticipantPadding 28
skinparam sequenceMessageAlign center
skinparam NoteBackgroundColor #FEFCE8
skinparam NoteBorderColor #E2D9A0

autonumber "<b>[0]</b>"

participant "RAG Orchestrator" as Orch #FDF4FF
participant "Document Database" as DB #F0FDFA
participant "Carbon Signal Provider\n(simuliert)" as Carbon #FFF7ED
participant "LLM Manager" as LLMMgr #ECFEFF
participant "Local LLM Provider" as LLM #F0FDF4
participant "Redis Cache" as Cache #F5F3FF
participant "Monitoring Service" as Mon #FEF2F2
participant "Web Frontend" as UI #FEFCE8

Orch -> DB : Retrieve authorized passages (userRole)
DB --> Orch : Authorized passages + metadata\n(zone, regional/global, category)

Orch -> Orch : Legal policy (Law > Carbon):\nlock to homeZone if "regional",\nelse allow US & EU

Orch -> LLMMgr : Generate RAG answer\n(question, passages, permittedRegions, category)
LLMMgr -> Carbon : Get live carbon intensity\n(gCO2eq/kWh) for permittedRegions
Carbon --> LLMMgr : Carbon intensity levels

alt#86EFAC #F0FDF4 Low carbon intensity (green grid)
    LLMMgr -> LLMMgr : Pick cleanest region\nFull LLM, standard tokens, 1.0x TTL
else #FDBA74 #FFF7ED High carbon intensity (dirty grid)
    LLMMgr -> LLMMgr : Pick cleanest region\nLightweight LLM, capped tokens
end

LLMMgr -> LLM : Send prompt & passages\nto selected endpoint
LLM --> LLMMgr : Generated answer + token usage
LLMMgr --> Orch : Return answer, region,\nmodelTier, adjustedTTL

alt#FCA5A5 #FEF2F2 Sensitive / volatile (HR or unreleased): TTL = 0
    Orch -> Orch : Do not cache answer
else #86EFAC #F0FDF4 Cacheable (training 7d, campaigns 48h, pricing 24h)
    Orch -> Cache : Store answer + sources + baseline CO2\n(with adjustedTTL)
    Cache --> Orch : Ack cached
end

Orch -> Mon : Record RAG metric\n(region, modelTier, responseTime, CO2 used)
Orch --> UI : Return generated answer + sources
@enduml

```

### The UC2 upload and indexing flow

```plantuml
@startuml
title UC2 - Upload, Access Control and Indexing

skinparam shadowing false
skinparam backgroundColor #FAFAF9
skinparam defaultFontColor #334155
skinparam sequenceMessageAlign center
skinparam sequenceArrowThickness 1.5
skinparam ArrowColor #64748B
skinparam ActorBorderColor #94A3B8
skinparam ActorBackgroundColor #F8FAFC
skinparam ParticipantBorderColor #94A3B8
skinparam ParticipantBackgroundColor #F8FAFC
skinparam DatabaseBackgroundColor #F8FAFC
skinparam DatabaseBorderColor #94A3B8
skinparam QueueBackgroundColor #F8FAFC
skinparam QueueBorderColor #94A3B8
skinparam NoteBackgroundColor #FEFCE8
skinparam NoteBorderColor #E2D9A0
skinparam sequenceGroupBorderColor #CBD5E1
skinparam sequenceGroupHeaderFontColor #475569

autonumber "<color:#94A3B8><b>[0]</b></color>"

actor "Document Administrator" as ADM

box "Upload request" #F0F9FF
    participant "Web Frontend" as FE
    participant "Upload Service" as UP
    participant "Access & Policy\nService" as AP
end box

box "Storage" #F5F5F4
    database "Database\n(documents, chunks, vectors)" as DB
end box

box "Asynchronous indexing" #FFFBEB
    queue "Message Queue\n(document.uploaded)" as MQ
    participant "Document Worker" as W
    participant "Hosted Embedding\nProvider" as EMB <<external>>
end box

ADM -> FE : Upload document with access rules
FE -> UP : Submit document and access rules
UP -> AP : Check administrator permission

alt#86EFAC #F0FDF4 Administrator authorized
    AP --> UP : Allowed

    alt#93C5FD #EFF6FF Supported file type
        UP -> DB : Store document and metadata
        DB --> UP : Document ID
        UP -> DB : Store access rules for Document ID
        DB --> UP : Access rules stored
        UP -> MQ : Publish document.uploaded
        MQ --> UP : Accepted
        UP --> FE : Upload accepted, status processing
        FE --> ADM : Show processing
    else #FDBA74 Unsupported file type
        UP --> FE : Rejected if unsupported type
        FE --> ADM : Show error
    end

else #FCA5A5 Administrator not authorized
    AP --> UP : Denied
    UP --> FE : Reject upload
    FE --> ADM : Show error
end

note over MQ, W
  Indexing runs in the background.
  The user does not wait for it.
end note

MQ -> W : Deliver document.uploaded
W -> DB : Load document content
DB --> W : Document content
W -> EMB : Create embeddings for chunks

alt#86EFAC #F0FDF4 Embeddings created
    EMB --> W : Vectors
    W -> DB : Store chunks and vectors, status ready
    W --> MQ : Acknowledge message
else #FCA5A5 Processing failed
    EMB --> W : Error
    W -> DB : Set status not ready and record error
    W --> MQ : Negative acknowledgement (retry)
end

opt#CBD5E1 #F8FAFC Administrator checks status
    ADM -> FE : Check document status
    FE -> DB : Read status
    DB --> FE : ready / processing / not ready
    FE --> ADM : Show status
end

@enduml
```


## Data and records

| Record | Fields |
|---|---|
| Document | ID, version, home region, access tags, status, error |
| Access rule | Document ID, role, permission |
| Cache entry | Key (question, document version, scope), answer, sources, tier, TTL, created time |
| Metric sample | Timestamp, cache hit or miss, response time, tier, estimated energy, estimated CO₂ |

Rules:
- Raw prompts and answers are not stored in metrics or logs by default. Cached answers are stored only where ADR-011 allows.
- Use request IDs to correlate logs, metrics, and records.
- Do not use user IDs, session IDs, or raw questions as metric labels.
- Retention for cached answers follows ADR-011; retention for metrics is open (section 13).

## Security and reliability rules

- Check permissions on the server for every request, including cache hits (ADR-004).
- Use bounded timeouts for LLM calls. Do not retry model calls without limits; each retry costs energy and money.
- Save document status and access rules together, so a document is never marked ready without its rules.
- Failed indexing does not affect answers to questions about other documents.
- Limit the number of queued retries for document processing (ADR-002).

## Carbon measurement and adaptation

### Measurement boundary
- **Measured:** container energy inside our services, using CodeCarbon. Containers share hardware, so we avoid counting the same machine energy for several services. The document states what CodeCarbon does and does not cover.
- **Estimated:** emissions (gCO₂e) = energy (kWh) × carbon intensity (gCO₂e/kWh). Intensity comes from the simulated signal, labelled as simulated.
- **Hosted models:** provider energy is not measured. It is estimated per call with a stated method and an uncertainty note (ADR-007).

### Calculation rules
- If a tool already gives an emissions figure, do not multiply it by intensity again. Use the energy figure when applying a separate intensity source.
- For variable intensity, calculate over matching time intervals.
- Present carbon estimates separately from token counts. Fewer tokens do not automatically mean lower emissions.

### Savings
- A cache hit is compared with the energy of a generated answer for the same question, using the same tier as the baseline.
- Any claimed saving must compare equivalent work under a documented baseline and an adapted schedule. A simulated signal alone is not proof of real savings.

## Deployment

- Run each service as a separate container on a local Kubernetes cluster for the demo.
- Choose kind or minikube and record the decision.
- Describe a cloud target in an ADR, and clearly separate planned cloud deployment from what was demonstrated locally.
- **Proposed:** Helm for Kubernetes packaging.
- Include resource requests and limits, health probes for every service, and a persistent volume for the database.
- Keep credentials out of the repository and out of logs.

## CI/CD and test cases

### Pipeline (GitHub Actions, ADR-013)
1. Lint and unit tests for each service
2. Integration checks for the cache and permission paths
3. Dependency and secret checks; image scan
4. Build images and validate Kubernetes manifests
5. On merge to main, push versioned images and deploy to the demo cluster
6. Check readiness and run a smoke test
7. Roll back the release if the smoke test fails

The deployment runner needs an explicit connection to the demo cluster. A local cluster is not assumed to be reachable from a hosted runner (open decision, section 14).

### Test cases (planned)
- A user without permission never receives a cached answer (ADR-004).
- A document update removes the old cache entries (ADR-006).
- HR and unreleased content is never written to Redis (ADR-011).
- Failure of the Document Worker does not stop answers (ADR-002).
- High carbon intensity selects the lightweight tier and a lower token limit (ADR-010).
- Missing carbon reading selects the standard tier and records the condition (ADR-010).
- Cache hit rate and response time are visible in Prometheus (ADR-012).

## Observability

Dashboard coverage:
- Request volume, error rate, and availability
- Response time (p50 and p95) for cache hits, generated answers, and the full request
- Cache hit rate, by content type
- Model tier used, token counts, and estimated cost
- Carbon intensity, data freshness, estimated energy, and estimated CO₂
- Document processing status and failed indexing jobs

## Team work allocation (confirmed)

| Team member | Main responsibility |
|---|---|
| Chantal Peter | QA Service and RAG pipeline, LLM integration, Redis caching and cache validation, access control and data residency, carbon-aware workload adaptation including the Kubernetes move |
| Pinar Yalcin | Prometheus and Grafana in Kubernetes, README and setup, upload service, document worker, database and queue, Kubernetes base manifests, CI/CD |

Both: identity and policy contract, frontend, monitoring, integration tests, ADRs, presentation.

## Open decisions for the team

| Decision | Current position | What is needed |
|---|---|---|
| One region or two (US/EU) | Decided: two regions with a separate Redis each; the QA service is placed on permitted nodes (ADR-009) | Nothing |
| Verify Permitted Regions | Implemented in the QA Service: no permitted region means no cache access | Nothing |
| High/low carbon threshold | Set to 300 gCO2e/kWh as an assumption (ADR-010) | Justify with a light versus standard quality comparison |
| Cache hit rate target | First measurement in the evaluation document (21 requests) | Longer run with realistic repetition, then a target |
| Availability scope | 99 % proposed | Measurement period and what counts |
| Backend language and framework | Decided: Python with FastAPI | Nothing |
| Frontend framework | Decided: Streamlit | Nothing |
| Hosted model and spending cap | Not needed: local models through Ollama (ADR-007) | Nothing |
| Carbon intensity source and zone | Simulated signal file, as the project definition allows | A real source is future work |
| Cache key normalisation | Implemented (question, scope fingerprint, policy and corpus revision, region); exact repeats only | Semantic caching is future work |
| Data retention | Per-category TTL; HR and unreleased content are never stored | Retention of metrics (Prometheus) |
| Deployment runner and cluster access | Self-hosted Windows runner (CD) registered to Pinar's repository, deploying to local Minikube | Re-register the runner after the repository transfer to IMC-KRR-WS26-27; decide whether a shared cluster is needed for the demo |
| Accept ADR-005 | Recommended | Team agreement |
| Accept Proposed ADRs | Most ADRs are Proposed | Team agreement, then change status to Accepted |

## Demo acceptance

The demonstration should show:
1. An administrator uploads a document, and the status changes from processing to ready.
2. An employee asks a question and gets an answer with sources, the tier used, and a CO₂ estimate.
3. The same question again returns a cache hit, with lower response time and energy.
4. An employee without permission asks the same question and gets a denial, not the cached answer.
5. A document update removes the old cache entries.
6. Simulated high carbon intensity selects the lightweight tier.
7. A Document Worker pod is stopped; answers still work, and processing resumes.
8. Dashboards and a successful pipeline run.

Prepare a backup recording for demo reliability. Do not present untested targets, simulated readings, or estimated emissions as measured production results.
