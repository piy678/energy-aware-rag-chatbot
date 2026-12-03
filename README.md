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

## A Day in the Marketing Team

Imagine a typical working day in the marketing department of an international retailer preparing its spring campaign.

### 08:30 – Preparing the campaign

Anna, a senior marketing manager, uploads the latest campaign guidelines, pricing rules and sales training documents.

The Upload Service stores the documents in PostgreSQL and sends processing messages through RabbitMQ. The Document Worker automatically extracts the content, creates embeddings and makes the documents available for retrieval.

**Business value:** Employees can access a central knowledge base without manually searching through multiple documents.

### 09:00 – Checking campaign information

Ben, a marketing employee, is preparing promotional content and asks:

> When does the spring campaign launch?

The assistant retrieves relevant information from authorised company documents and generates an answer with sources.

**Business value:** Employees spend less time searching for information and can base their work on approved company documents.

### 09:15 – Reusing existing knowledge

Another marketing employee asks the same question. If the employee has equivalent access permissions and the cached answer is still valid, the assistant retrieves it from Redis instead of calling the language model again.

**Business value:** Faster responses, fewer unnecessary AI requests and lower estimated energy consumption.

### 11:00 – Protecting confidential information

Ben needs pricing information for a promotional campaign. However, the global pricing document is restricted to senior managers.

The assistant excludes restricted documents from retrieval. Anna, as a senior manager, has the required permissions.

**Business value:** Sensitive business information remains protected while authorised employees can access the information they need.

### 13:00 – Adapting to changing carbon intensity

During the afternoon, the simulated carbon intensity increases. The QA Service selects a lightweight language model for new answers, while the Carbon Controller evaluates whether the workload can be relocated to a permitted Kubernetes node with lower carbon intensity.

**Business value:** The company can reduce the estimated environmental impact of its AI operations without changing access permissions or cache policies.

### 16:00 – Evaluating system performance

The technical team reviews the Grafana dashboards to monitor cache efficiency, response times, resource utilisation, estimated CO₂ savings and workload relocation.

**Business value:** The company gains visibility into the performance and estimated environmental impact of its AI assistant.

The result is a marketing knowledge assistant that supports everyday business operations while combining efficient information retrieval, access control, automated infrastructure management and sustainable AI computing.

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

- **Carbon-aware tier:** The QA service reads a simulated carbon signal per region. At or above 300 gCO2e/kWh it uses the light model (llama3.2:1b), otherwise the standard model (llama3.2:3b). Without a reading it uses the standard model.
- **Region placement:** The carbon controller moves the `rag-qa` pod to a permitted region (eu-a, eu-b) by patching its nodeSelector. It verifies the rollout and rolls back after 90 s if the pod is not ready. There is a 240 s cooldown between moves. us-a is prohibited (ADR-009).
- **Caching:** Answers are cached in Redis per region, with a TTL per document category. Every cache hit is checked again for permissions and document versions. After generation there is a recheck before an answer is served.
- **CO2 estimates:** 2.0 Wh per standard answer and 0.7 Wh per light answer. On a cache hit, the avoided CO2 uses the tier a new call would use today.
- **Modes:** `USE_DB=0` uses built-in demo passages. `USE_DB=1` reads the uploaded documents from PostgreSQL.
- **No separate services:** There is no time service, no hosted LLM and no separate policy service.

## Known gaps

- New uploads do not invalidate cached answers yet. The cache key still uses a fixed corpus revision (`c1`).
- The identity is a demo header (`x-demo-user`), not real authentication.
- The carbon signal is simulated, so the CO2 values are estimates.

## What we measure

1. **Cache hit rate:** how many questions are answered without a model call.
2. **CO₂ per answer:** estimated from the model tier and the carbon-intensity signal.
3. **Baseline comparison (planned):** the same question set run without the cache.

Planned: compare answers from the light model with answers from the standard model, to check quality.

Create the ConfigMap that initialises the database schema. Postgres runs this file only when its volume is empty:

```
kubectl create configmap postgres-init --from-file=init.sql=database/init.sql
```

If a resource already exists, the command fails with `AlreadyExists`. Then delete it first (`kubectl delete configmap postgres-init`) or ignore the error if the existing one is correct.

## Project Objectives

The project aims to improve the efficiency and sustainability of document-based AI assistants without compromising answer quality, data privacy or access control.

The main objectives are:

- Reduce unnecessary LLM calls by reusing previously generated and validated answers.
- Provide accurate, document-based answers with traceable sources.
- Ensure role-based access control and regional data residency.
- Adapt AI workloads dynamically to changing carbon intensity.
- Evaluate the environmental and performance benefits of caching and carbon-aware computing.


### Architecture Style

The system combines several architectural styles:

- **Microservice architecture:** Independent services handle document uploads, document processing, question answering and carbon-aware workload management.
- **Client-server architecture:** The web frontend communicates with backend services through REST APIs.
- **Event-driven architecture:** RabbitMQ enables asynchronous document processing, allowing uploaded documents to be processed independently of the upload request.
- **Cache-aside pattern:** The QA service checks Redis before generating a new answer with the language model.
- **Controller pattern:** The carbon-aware controller monitors carbon-intensity signals and dynamically adjusts Kubernetes workload placement within permitted regions.

This architecture supports modularity, maintainability, scalability and energy-aware operation.

## Sustainability Goals

The project addresses the computational and environmental inefficiencies of repeated LLM inference. Instead of generating a new answer for every request, the system reuses valid cached answers whenever possible and adapts its AI workloads to changing carbon intensity.

| Sustainability goal | Architectural approach | Expected benefit |
|---|---|---|
| Reduce energy consumption | Reuse validated cached answers | Fewer unnecessary LLM calls |
| Reduce carbon emissions | Carbon-aware model selection and workload relocation | Lower estimated CO₂ emissions |
| Reduce computational effort | Use smaller language models during periods of high carbon intensity | Lower computational resource requirements |
| Improve response times | Retrieve previously generated answers from Redis | Faster responses to repeated questions |
| Reduce operational costs | Avoid redundant inference and computation | Potentially lower infrastructure and energy costs |
| Reduce indirect environmental impact | Reduce computational workloads | Potentially lower heat generation and cooling-related water consumption |

The system prioritises answer quality, access control and data residency alongside environmental efficiency.

Energy and CO₂ savings are estimated within the scope of the project. Operational cost savings and cooling-related water consumption are potential indirect benefits and are not directly measured.

## Evaluation and Sustainability Metrics

The system is evaluated in terms of environmental impact, performance, reliability and answer quality.

| Metric | Description |
|---|---|
| Cache Hit Rate | Percentage of requests served from the cache without a new LLM call |
| Avoided LLM Calls | Number of model calls avoided through caching |
| Estimated Energy Consumption (Wh) | Estimated energy required to generate answers |
| Estimated Energy Savings (Wh) | Estimated energy avoided through caching and model selection |
| Estimated CO₂ Emissions (gCO₂e) | Estimated emissions based on energy consumption and carbon intensity |
| Estimated CO₂ Savings (gCO₂e) | Estimated emissions avoided through caching and carbon-aware adaptation |
| Average Response Time | Average time required to return an answer |
| CPU Usage | Computational resource utilisation |
| Memory Usage | Memory consumption of the deployed services |
| Workload Relocations | Number of carbon-aware Kubernetes workload relocations |
| Answer Quality | Comparison of answers generated by the standard and lightweight models |

The evaluation compares the following scenarios:

- Answer generation with and without caching.
- Standard and lightweight language models.
- Low and high carbon-intensity conditions.
- Workload relocation between permitted Kubernetes nodes.
- System behaviour during model failures and unsuccessful deployments.

Prometheus and Grafana support system observability and the visualisation of available runtime metrics.

The carbon-intensity signal is simulated, and energy and CO₂ values are estimates rather than direct physical measurements.

### Content-Based Cache Policy

The cache lifetime depends on the sensitivity and expected freshness of the underlying documents.

| Document category | Time to Live (TTL) |
|---|---|
| Sales training | 7 days |
| Marketing campaigns | 48 hours |
| Pricing information | 24 hours |
| Unreleased products | 0 – no caching |
| Personal HR data | 0 – no caching |

Carbon intensity does not change the cache lifetime. Cached answers remain subject to permission and document version validation.

## Error Handling and Reliability

| Scenario | Expected system behaviour |
|---|---|
| Cache miss | Generate a new answer using RAG. |
| Expired cache entry | Generate a new answer. |
| Changed document version | Reject the outdated cached answer. |
| Insufficient permissions | Prevent access to restricted content. |
| Prohibited region | Prevent processing in that region. |
| Unsupported file type | Reject the document upload. |
| Document processing failure | Mark the document as failed or not ready. |
| LLM failure | Return an error without caching an invalid answer. |
| Carbon signal unavailable | Use the standard model. |
| Workload relocation failure | Roll back to the previous Kubernetes workload placement. |

### UC1: Answer a Question Using Authorized Company Documents

**Actors:** Employee (Senior Manager or Line Staff)

**Preconditions:** The employee is identified and has a role. The cache and the document database are available.

**Trigger:** The employee submits a question.

**Main flow**
1. The system identifies the employee and resolves the role.
2. The system checks the permission for the candidate documents (ADR-004).
3. The system looks up the cache with a key from the normalised question, the document versions and the permitted scope.
4. If a valid entry exists and all its documents are still current and readable, the system returns the cached answer with its sources.
5. Otherwise the system generates a new answer (UC1 extension, see below).

**Alternative flows**
- A1: No entry, expired entry or changed document: go to step 5.
- A2: Permission check fails: the system returns a denial and does not use restricted content.
- A3: The question contains a time-sensitive word: the system bypasses the cache and generates a new answer.

**Postconditions:** The employee receives an answer with sources or a denial. No answer built from a document the employee cannot read is returned.

### UC2: Process and Index Company Documents

**Actors:** Document Administrator

**Preconditions:** The administrator is identified and has permission to upload documents. The database and message queue are available.

**Trigger:** The administrator uploads a company document.

**Main flow**
1. The administrator uploads a document and specifies its metadata, region, category and access permissions.
2. The Upload Service validates the file type and metadata.
3. The system stores the document in PostgreSQL with the status `pending`.
4. The Upload Service publishes a document processing message to RabbitMQ.
5. The Document Worker receives the message and extracts the document content.
6. The Document Worker splits the content into chunks and generates embeddings using the local embedding model.
7. The system stores the chunks and vectors in PostgreSQL using pgvector.
8. The document status is updated to `ready`, making the document available for authorised retrieval.

**Alternative flows**
- A1: Insufficient permissions: the system rejects the upload.
- A2: Unsupported file type or invalid metadata: the system rejects the document.
- A3: Document processing fails: the system marks the document as `failed`.
- A4: An existing document is updated: the system processes the new version and rejects cached answers that depend on outdated document versions.

**Postconditions:** The document is indexed and available for authorised retrieval, or its processing failure is recorded.

### UC3: Adapt AI Workloads to Carbon Intensity

**Actors:** Carbon Signal Provider (simulated)

**Preconditions:** The Kubernetes cluster, QA Service and Carbon Controller are running. Permitted workload locations are configured.

**Trigger:** The Carbon Controller periodically evaluates the carbon-intensity signal, or the QA Service needs to generate a new answer.

**Main flow**
1. The system reads the current carbon intensity for the available regions.
2. The system evaluates permitted workload locations according to data residency and legal constraints (ADR-009).
3. The Carbon Controller identifies whether a permitted location offers lower carbon intensity.
4. If relocation is beneficial and the cooldown period has elapsed, the controller updates the Kubernetes nodeSelector of the QA Service.
5. Kubernetes relocates the QA workload to the selected node.
6. The controller verifies that the relocated workload becomes ready.
7. For answer generation, the QA Service selects the standard or lightweight language model based on the current carbon intensity (ADR-010).
8. The system records workload relocation, model selection and estimated CO₂ emissions for monitoring and evaluation.

**Alternative flows**
- A1: No permitted location offers an improvement: the workload remains on its current node.
- A2: The carbon-intensity signal is unavailable: the QA Service uses the standard model.
- A3: The relocation fails or the workload does not become ready: the controller rolls back to the previous placement.
- A4: The cooldown period has not elapsed: the controller postpones further relocation.
- A5: A location violates data residency requirements: the location is excluded from consideration.

**Postconditions:** The AI workload operates in a permitted location with an appropriate model tier. Carbon-aware adaptation does not change access permissions or cache lifetime.

## CI/CD Pipeline

The project uses GitHub Actions to automate code validation, Docker image builds and Kubernetes deployment.

### Continuous Integration (CI)

The CI pipeline runs on code pushes and pull requests targeting the main branch.

- Checks Python source code for compilation errors.
- Builds the Upload Service and Document Worker Docker images.
- Detects compilation and image build errors before deployment.

### Continuous Deployment (CD)

The CD pipeline runs automatically when changes are pushed to the main branch and can also be triggered manually.

A self-hosted GitHub Actions runner connects the repository to the local Minikube cluster.

The deployment process includes:

1. Checking Minikube and Kubernetes availability.
2. Building Docker images for the Upload Service, Document Worker, QA Service and Carbon Controller.
3. Tagging images with the Git commit SHA for traceability.
4. Loading the images into Minikube.
5. Applying Kubernetes manifests.
6. Updating the service deployments with the new images.
7. Verifying the rollout of the Upload Service and Document Worker.

### Benefits

- Reduced manual deployment effort.
- Early detection of compilation and build errors.
- Reproducible and traceable deployments.
- Consistent deployment of application components.
- Improved maintainability and collaboration between developers.

Workflow definitions:

- [CI Pipeline](.github/workflows/ci.yaml)
- [CD Pipeline](.github/workflows/cd.yaml)
