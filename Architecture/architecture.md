# Architecture: AI Assistant with Caching for Energy-Aware RAG Answers

Team: Chantal Peter, Pinar Yalcin
Version: 2.2 (markdown), based on architecture_v2 dated 2026-11-26
Repository: https://github.com/IMC-KRR-WS26-27/energy-aware-rag-chatbot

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
| UC1 | Answer a Question Using Authorized Company Documents | Employee (Senior Manager, Line Staff), Hosted LLM | Includes Verify Permitted Regions (**Open**, see section 12). Extended by Generate Answer Using RAG (condition: no valid and authorized cached answer). |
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
| Time Service | On schedule, find expired cache entries and changed documents; remove affected answers | Internal (ADR-006) | Invalidate (to Redis); Query changes (to Document Database) |
| Redis Cache | Stores answers with TTL and scoped keys; sources and document version stored with each entry | UC1 | Lookup and store (from QA Service); delete (from Time Service) |
| Document Database | Documents, metadata, access rules, chunks, vectors | UC1, UC2 | Read and write (from Upload Service, Document Worker, QA Service, Access & Policy) |
| Carbon Signal Provider (simulated) | Provides carbon intensity (gCO₂eq/kWh) for the deployment region over time | UC3 | Intensity (to QA Service) |
| Hosted LLM API and Embedding API (external) | Generate answers and create embeddings | UC1, UC2 | Called only by QA Service and Document Worker (ADR-007) |
| Monitoring (Prometheus, Grafana) | Collects cache hit rate, response time, estimated CO₂ saved; CodeCarbon measures container energy | Non-functional | Metrics (from QA Service, Document Worker, Upload Service) |

Note: the deployment region is fixed (ADR-009). The carbon signal changes the model tier and token limit inside that region, not the region itself (ADR-010).

### Component diagram

```plantuml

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
| 005 | Location of the permission check | Proposed (recommended) |
| 006 | Cache freshness handled by a Time Service | Proposed |
| 007 | Hosted language-model and embedding APIs | Proposed |
| 008 | Docker containers orchestrated by Kubernetes | Accepted (course) |
| 009 | Single low-carbon cloud region | Open |
| 010 | Carbon-aware workload adaptation (UC3) | Proposed |
| 011 | Content-based cache rules | Proposed |
| 012 | Monitoring and carbon measurement | Accepted (tools), method Proposed |
| 013 | Delivery pipeline with GitHub Actions | Proposed |

### ADR-001: Microservices with REST client-server frontend
- **Status:** Proposed
- **Context:** Document processing is bursty and slow; question answering must be fast. Their scaling needs differ.
- **Options:** (a) Monolithic backend: simpler, but workloads compete for resources. (b) Microservices: Upload, QA, Time, Document Worker, Access & Policy.
- **Decision:** Option (b). The frontend talks to the backend through REST APIs.
- **Consequences:** Services scale and deploy independently; processing failures do not block answers. More operational overhead (service discovery, inter-service authentication, monitoring).
- **Sustainability trade-off:** Independent scaling avoids idle capacity for the slower document workload. Each extra service adds base resource use; keep the number of services to the five listed.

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
- **Options:** (a) Key by question text only: can leak restricted or outdated answers. (b) Key by normalised question + document version + user's allowed scope, with TTL. (c) Semantic matching: deferred to a later version.
- **Decision:** Option (b). A hit returns the stored answer and sources without calling the model.
- **Consequences:** Repeated questions skip the AI call. Entries are invalidated when sources change (ADR-006). Version and scope in the key prevent stale answers and cross-user leaks.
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
- **Status:** Proposed (recommended; team to accept)
- **Context:** Permission rules are a policy concern shared by the QA Service and the Upload Service. Keeping them in the document store couples policy to data.
- **Options:** (a) Database lookup inside the QA Service: simple, no extra service. (b) Separate Access & Policy Service called by the QA Service and the Upload Service.
- **Decision:** Option (b). The Access & Policy Service owns role and permission rules. The upload sequence already uses it.
- **Consequences:** One place for security rules; easier to audit. Adds a service to deploy and an extra network call per request.
- **Sustainability trade-off:** The extra call adds latency and a small energy cost per request. This is the price of a single, auditable control point.

### ADR-006: Cache freshness handled by a Time Service
- **Status:** Proposed
- **Context:** Cached answers become invalid when the TTL expires or a source document changes. Something must find and remove them.
- **Options:** (a) Redis TTL only: handles expiry, not document changes. (b) Scheduled Time Service that removes expired and changed entries.
- **Decision:** Option (b). The Time Service runs on a schedule, finds expired entries and changed documents, and removes the affected answers from Redis. The request path does not scan entries; it verifies the document version and permission for the entry it found.
- **Consequences:** Stale answers are removed without checking every entry on each request. The Time Service depends on the database and Redis, so its schedule and error handling need care.
- **Sustainability trade-off:** Batch invalidation runs in small scheduled jobs rather than on every request.

### ADR-007: Hosted language-model and embedding APIs
- **Status:** Proposed
- **Context:** The project does not train models; it uses existing hosted services.
- **Options:** (a) Self-hosted models: control over energy, but large infrastructure cost and training effort. (b) Hosted APIs.
- **Decision:** Option (b). Use a hosted language-model API for answers and a hosted embedding model for search. Only the QA Service and the Document Worker call them.
- **Consequences:** No training or hosting. Data sent to providers must be checked against data-protection rules and retention terms. Energy depends on the provider and can only be estimated.
- **Sustainability trade-off:** Provider energy cannot be measured inside our containers. It is reported as an estimate with the method and source stated (section 11).

### ADR-008: Docker containers orchestrated by Kubernetes
- **Status:** Accepted (course requirement)
- **Context:** Several services must be built, deployed, scaled, and restarted reliably.
- **Options:** (a) Virtual machines with manual deployment. (b) Docker containers on Kubernetes.
- **Decision:** Option (b). Package each service in a Docker container and deploy with Kubernetes.
- **Consequences:** Services scale independently, so only needed capacity runs. Kubernetes adds operational complexity that a small team must maintain.
- **Sustainability trade-off:** Scaling replicas down when load is low reduces idle energy use.

### ADR-009: Single low-carbon cloud region
- **Status:** Open (region not selected; number of regions to be decided)
- **Context:** Computing energy causes emissions; the region determines the carbon intensity of its electricity. Data residency rules apply to each document. The team definition describes a business scenario with two regions (US and EU), each with its own deployment, while this ADR assumes one region.
- **Options:** (a) One fixed low-carbon region. (b) Two regional deployments, one per data-residency zone, each fixed. (c) Switch region per request based on carbon intensity: conflicts with data residency and is not used.
- **Decision (pending):** Option (a) or (b). Documents stay in their home region; requests are not moved between regions at run time.
- **Consequences:** Affects emissions estimates, user latency, and data residency. Carbon-aware behaviour is kept inside each region (ADR-010).
- **Sustainability trade-off:** Region choice sets the baseline emission factor. Open items: candidate regions, carbon-intensity source, selected region(s), selection date.

### ADR-010: Carbon-aware workload adaptation (UC3)
- **Status:** Proposed
- **Context:** Carbon intensity changes over time. UC3 must reduce the energy of each answer when the grid is dirty, without breaking the TTL rules or the fixed-region decision.
- **Options:** (a) Extend TTL when the grid is dirty: conflicts with content TTLs (for example pricing, 24 h). (b) Change model tier and token limit: keeps TTLs fixed. (c) Delay requests until the grid is cleaner: unacceptable latency for employees.
- **Decision:** Option (b). Low intensity: full model, standard token limit. High intensity: lightweight model, capped tokens. TTLs stay as defined in ADR-011. The QA Service reads the intensity from the Carbon Signal Provider (simulated, as the course requires).
- **Threshold:** The high/low intensity threshold is **Open**.
- **Unavailable signal (proposed):** If no reading is available, use the standard tier and record that the signal was unavailable.
- **Consequences:** Each answer is generated with the chosen tier and recorded with it, so cached answers can be compared later. Quality may drop on the lightweight tier; this must be measured.
- **Sustainability trade-off:** Lower-tier models and shorter outputs reduce energy per answer. The saving is estimated from the tier used and shown in the metrics.

### ADR-011: Content-based cache rules
- **Status:** Proposed
- **Context:** The team defined different freshness needs: sales training 7 days, campaigns 48 h, pricing 24 h, HR personal data and unreleased products never cached.
- **Options:** (a) One TTL for all content. (b) TTL per content type, with zero TTL for sensitive or volatile content.
- **Decision:** Option (b). Sales training 7 days; campaigns 48 h; pricing 24 h; HR and unreleased content TTL 0 (not cached). The decision is made before the model is called, so sensitive content is never stored.
- **Consequences:** Sensitive content is never cached, so privacy is kept. Those answers always cost a model call.
- **Sustainability trade-off:** The cache is used where the saving is largest and the risk is low.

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
- **Decision:** Option (b). The pipeline builds images, runs tests, and deploys to the cluster on merge to main.
- **Consequences:** Repeatable deployments; less risk of manual error. Pipeline runs use shared runner energy.
- **Sustainability trade-off:** Cache dependencies and skip unchanged services to avoid unnecessary builds.

## Sequence flows

### Flow table

| Flow | Steps | ADRs |
|---|---|---|
| UC1 cache lookup | Employee submits question; QA Service authenticates; Access & Policy checks permission for candidate documents; Redis read with scoped key; on hit, Document Database verifies document version; answer returned. On miss, a failed check, or a version mismatch, go to generation. | 001, 003, 004, 005 |
| UC1 generation with UC3 | QA Service loads authorized passages; Verify Permitted Regions (**Open**); reads carbon intensity; selects model tier and token limit; calls Hosted LLM; writes cache entry if content is cacheable; records metrics; returns answer and sources. | 007, 009, 010, 011, 012 |
| UC2 upload and access | Administrator uploads document with access rules; Upload Service checks administrator permission (Access & Policy); on allowed, checks file type; on unsupported type, rejects; stores document and rules; publishes document.uploaded; returns processing status. Denied branch returns an error. | 002, 005 |
| UC2 processing | Document Worker consumes document.uploaded; loads content; creates embeddings; stores chunks and vectors; sets status ready; acknowledges. On failure sets status not ready and records error; negative acknowledgement for retry. | 002, 007 |
| Update Document | Administrator uploads new version; Upload Service stores it; Document Worker re-indexes; Time Service removes cache entries for the old document version. | 006 |
| Freshness (Time Service) | On schedule: find expired entries and changed documents; delete affected answers in Redis. | 006 |

### UC1 cache lookup (permission before cache, ADR-004)

```plantuml

```

### UC3 carbon-aware generation (proposed)

```plantuml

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
- Keep API keys for the hosted LLM and embedding services out of the browser, the repository, and logs.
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

## Team work allocation (proposed, to confirm)

| Team member | Main responsibility |
|---|---|
| Chantal Peter | Upload Service, Document Worker, Access & Policy, data model |
| Pinar Yalcin | QA Service, cache, carbon policy, monitoring |

Both contribute to diagrams, ADRs, and integration testing.

## Open decisions for the team

| Decision | Current position | What is needed |
|---|---|---|
| One region or two (US/EU) | ADR-009 assumes one region; team definition describes two | Team decision, then update ADR-009 and the scenario |
| Verify Permitted Regions | Used in UC1 and UC3, not a component | Define it or remove it from UC1, UC3 and the flows |
| High/low carbon threshold | Not set | Value from the simulated signal range |
| Cache hit rate target | Not set | First measurement, then a target |
| Availability scope | 99 % proposed | Measurement period and what counts |
| Backend language and framework | Not selected | Team decision |
| Frontend framework | Not selected | Team decision |
| Hosted model and spending cap | Not set | Model choice and a budget limit |
| Carbon intensity source and zone | Electricity Maps is a candidate; zone depends on region | Source, zone, and access confirmed |
| Cache key normalisation | Normalised question proposed | Define the rules and test them |
| Data retention | Cached answers and metrics | Retention period for each |
| Deployment runner and cluster access | Unresolved | Choose a runner that can reach the demo cluster |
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
