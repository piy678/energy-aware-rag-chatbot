# AI Assistant with Caching for Energy-Aware RAG Answers

An AI assistant that answers employee questions from company documents using retrieval-augmented generation (RAG). Answers are cached, so repeated questions do not trigger another call to the language model. This saves energy, cost and response time.

**Team:** Chantal Peter, Pinar Yalcin

## Key ideas

- **Answers from documents:** the assistant searches the uploaded documents and generates an answer with sources.
- **Caching:** answers are stored in Redis with a time-to-live (TTL). A cache hit returns the stored answer without calling the language model.
- **Security first:** every question is checked against the user's permissions before the cache is read or the model is called. Users only get answers built from documents they may read.
- **Energy awareness:** the system runs in a low-carbon cloud region (to be selected by the team).

## Architecture

The backend is split into four services:

| Component | Responsibility |
|---|---|
| Frontend (web app) | Upload documents, ask questions, show answers and sources |
| QA service | Permission check, cache lookup, vector search, answer generation |
| Upload service | Receives documents and publishes a `document.uploaded` message |
| Document worker | Creates embeddings and stores chunks and vectors |
| Time service | Removes expired or outdated cache entries |

Supporting infrastructure: a message queue, Redis (answer cache), a database (documents, chunks, vectors), and hosted language-model and embedding APIs. Services are packaged in Docker containers and deployed with Kubernetes.

## Repository contents

| Path | Content |
|---|---|
| `architecture_decisions.md` / `.pdf` | Architecture Decision Records (ADR-001 to ADR-009) |
| `AI_Assistant_Architecture_and_Use_Cases.docx` | Architecture, use cases, relationships, non-functional and functional requirements |
| `diagrams/` | Sequence, component and use case diagrams (draw.io and PlantUML) |

## Diagrams

- **Sequence diagram:** `rag_cache_sequence_v3.puml`. Upload, cache miss, cache hit and cache maintenance, including the permission check.
- **Component diagram:** `rag_chatbot_component_diagram.puml`.
- **Use cases:** `uc1_retrieve_from_cache.puml` (answer from cache) and `uc2_answer_with_rag.puml` (answer with the language model). UC2 extends UC1.

PlantUML files can be rendered at [plantuml.com](https://www.plantuml.com/plantuml) or with a PlantUML extension in VS Code.

## Open decisions

- **ADR-005:** where the permission check runs (database lookup or a separate Access and Policy service).
- **ADR-009:** which low-carbon cloud region to use, and the carbon-intensity source.

## Getting started

<!-- Add setup instructions here once the implementation exists, e.g. prerequisites, installation, configuration and how to run the services. -->

## Status

Design phase. The architecture decisions are proposed and not yet accepted by the team.
