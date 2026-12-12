# Recallo

**AI-Powered Meeting Intelligence & Productivity Assistant**

> **Make every meeting more meaningful.**

Recallo is an AI-powered meeting workspace that supports the meeting lifecycle: checking calendar availability and scheduling meetings, capturing completed meeting transcripts, extracting structured meeting intelligence, preserving searchable meeting memory, tracking follow-up work, and reviewing productivity analytics.

**Live beta:** [https://recallo-6vp.pages.dev](https://recallo-6vp.pages.dev)

> **Beta access:** Recallo is currently in a limited beta. The Google OAuth application is configured for external testing, so a Google account may need to be added to the project's approved test-user list before it can sign in. The live URL is public; Google authentication is not yet unrestricted public access.

---

## 🎬 Product Demonstration

Explore Recallo's actual application, key capabilities, and meeting intelligence workflow through this promotional video.

[![Watch the Recallo Promotional Video](docs/recallo-promotional-video-thumbnail.jpg)](https://rec allo-6vp.pages.dev/media/recallo-promotional-video.mp4)

**▶ [Watch the Recallo Promotional Video](https://rec allo-6vp.pages.dev/media/recallo-promotional-video.mp4)**

---

## Contents

- [Why Recallo](#why-recallo)
- [Product capabilities](#product-capabilities)
- [Application walkthrough](#application-walkthrough)
- [System architecture](#system-architecture)
- [Core workflows](#core-workflows)
  - [Conversational assistant](#1-conversational-assistant)
  - [Meeting scheduling and approval](#2-meeting-scheduling-and-approval)
  - [Post-meeting transcript intelligence](#3-post-meeting-transcript-intelligence)
  - [Meeting Memory retrieval](#4-meeting-memory-retrieval)
- [MCP architecture](#mcp-architecture)
- [Data model](#data-model)
- [Technology stack](#technology-stack)
- [Repository structure](#repository-structure)
- [Local development](#local-development)
- [Environment configuration](#environment-configuration)
- [Deployment architecture](#deployment-architecture)
- [API overview](#api-overview)
- [Security and privacy](#security-and-privacy)
- [Testing](#testing)
- [Health checks and monitoring](#health-checks-and-monitoring)
- [Known beta limitations](#known-beta-limitations)
- [Roadmap](#roadmap)

---

## Why Recallo

Meetings generate information that teams need to act on after the call ends. That information is often fragmented across calendars, transcripts, notes, decisions, and task lists.

Recallo brings these parts into one workspace:

1. **Before a meeting:** check the organizer's Google Calendar availability, find a suitable time, resolve participants, and prepare a meeting request.
2. **During and after a meeting:** receive a completed transcript from TranscripTonic and associate it with a meeting in Recallo.
3. **After processing:** generate a summary, identify decisions and action items, and create searchable transcript embeddings.
4. **Over time:** retrieve context from previous meetings and review meeting and action-item analytics.

The application is designed around a clear separation between scheduling operations and post-meeting intelligence processing.

## Product capabilities

| Capability | Description |
|---|---|
| **Google sign-in** | Authenticate users through Google OAuth and establish a Recallo workspace. A first successful sign-in creates the corresponding Recallo user record. |
| **Intelligent scheduling** | Use natural language to check availability in the authenticated user's primary Google Calendar. The user can specify a date, time window, meeting duration, and slot interval. |
| **Approval-based meeting creation** | Resolve participants, verify the requested time, present the meeting details, and require explicit approval before the AI workflow creates the Google Calendar event. |
| **Meeting management** | View, filter, update, and cancel meetings stored in Recallo and synchronized with Google Calendar. |
| **Participant Directory** | Maintain a user-scoped directory of participants, resolve names against saved participants and previous calendar attendees, and reuse participant groups. |
| **Transcript ingestion** | Receive completed Simple or Advanced transcript payloads from TranscripTonic through an authenticated webhook. |
| **Meeting intelligence** | Generate structured meeting summaries, key discussion points, decisions, and action items from completed transcripts. |
| **Action-item tracking** | Review extracted tasks, assignees, due dates, and task status; update action-item status in the workspace. |
| **Meeting Memory** | Search processed transcript chunks using semantic similarity and retrieve relevant discussions from previous meetings. |
| **Productivity analytics** | Review meeting overview metrics, meeting frequency, transcript processing, action-item status, and assignee workload. |
| **RSVP synchronization** | Retrieve attendee response statuses from Google Calendar and synchronize them with Recallo's meeting records. |

### Calendar access boundary

Availability checks use the **authenticated Recallo user's primary Google Calendar**. Recallo does not inspect another participant's private calendar by default. Participant names and email addresses are used for participant resolution and invitations; they do not grant access to those participants' calendars.

Meeting creation through the AI scheduling workflow requires an explicit approval step. A calendar event is not created simply because a user asks the assistant to schedule a meeting.

---

## Application walkthrough

The React application is organized around the following workspace areas:

| Workspace area | What users can do |
|---|---|
| **Overview** | See workspace-level meeting, transcript, and action-item summaries, upcoming meetings, recent transcripts, and tasks needing attention. |
| **Meetings** | Browse and manage meetings, create calendar events, check availability, manage attendees, and synchronize RSVP responses. |
| **Participants** | Add, import, search, edit, and organize participants into reusable groups. |
| **AI Assistant** | Use natural language to check availability, request meeting scheduling, find participants, ask about previous meetings, and request analytics. |
| **Transcripts** | View received transcripts, processing states, and the TranscripTonic webhook configuration. |
| **Action Items** | Review extracted tasks and update their statuses. |
| **Meeting Memory** | Search previous meeting discussions and inspect relevant transcript passages. |
| **Analytics** | Review meeting trends, workload, transcript completion, and action-item analytics. |
| **Settings** | Update the user's display name and configured timezone. |

---

## System architecture

Recallo uses a React frontend, a FastAPI application, LangGraph for agent orchestration, an MCP server for application tools and resources, and PostgreSQL with pgvector for application data, workflow checkpoints, and semantic transcript retrieval.

### High-level architecture

```mermaid
flowchart TB
    U[User in browser]
    CF[Cloudflare Pages<br/>React + Vite static frontend]
    CFAPI[Cloudflare Pages Functions<br/>/api/* and /mcp proxy]
    R[Render Web Service<br/>FastAPI application]
    API[FastAPI routes<br/>Auth, meetings, participants, agent, transcripts, analytics]
    LG[LangGraph conversational agent]
    CP[PostgreSQL checkpoint saver]
    MCPClient[Custom MCP client manager<br/>Streamable HTTP]
    MCP[MCP server<br/>Tools, resources and prompts]
    Worker[Transcript background worker]
    PM[Post-meeting LangGraph workflow]
    DB[(PostgreSQL<br/>Supabase in deployed environment<br/>pgvector)]
    Google[Google OAuth + Google Calendar API]
    OpenAI[OpenAI API<br/>Responses + embeddings]
    TT[TranscripTonic<br/>completed-transcript webhook]

    U --> CF
    CF --> CFAPI
    CFAPI -->|server-side origin secret| R
    R --> API
    API --> LG
    LG <--> CP
    LG --> MCPClient
    MCPClient <--> MCP
    MCP --> DB
    API --> DB
    API <--> Google
    LG <--> OpenAI
    TT -->|authenticated webhook| API
    API -->|persist transcript job| DB
    Worker -->|claim pending transcript| DB
    Worker --> PM
    PM <--> OpenAI
    PM -->|summaries, decisions, tasks, chunks| DB
    LG -->|meeting-memory query| OpenAI
    LG -->|semantic search| DB
```

### Component responsibilities

| Component | Responsibility |
|---|---|
| **React + TypeScript frontend** | Provides the authenticated workspace, login experience, AI Assistant, scheduling interface, participant management, transcript views, Meeting Memory, and analytics. |
| **Cloudflare Pages** | Serves the built frontend. Pages Functions proxy `/api/*` and `/mcp` requests to the Render origin. The proxy adds the origin-protection header server-side so the secret is not exposed to browser JavaScript. |
| **FastAPI** | Hosts the REST API, Google OAuth callbacks, authenticated user sessions, webhook receiver, health endpoints, and application lifecycle. |
| **LangGraph conversational agent** | Classifies requests, extracts structured requirements, routes operations, manages conversational state, and coordinates approval-gated actions. |
| **LangGraph PostgreSQL checkpointer** | Persists assistant conversation state by thread so a conversation can be resumed across requests and approval interruptions. |
| **MCP client manager** | Connects the agent and API workflows to the MCP server over Streamable HTTP, forwards signed user context, discovers tools, and invokes tool operations. |
| **MCP server** | Exposes user-scoped scheduling, participant, transcript-memory, and analytics tools, along with resources and prompt templates. |
| **Transcript worker** | Polls PostgreSQL for eligible transcript jobs, claims work, and executes the post-meeting processing graph. |
| **PostgreSQL + pgvector** | Stores users, meetings, participants, transcripts, extracted intelligence, transcript embeddings, and LangGraph checkpoints. |
| **Google APIs** | Provide Google identity and primary-calendar availability, event creation, meeting links, and attendee response data. |
| **OpenAI API** | Supports intent/structured extraction, meeting-intelligence generation, assistant responses, and embedding generation. |
| **TranscripTonic** | Sends completed meeting transcript payloads to Recallo's authenticated webhook. |

### Production and local MCP topology

The MCP server is not deployed as a second Render service in the production configuration. When `MCP_IN_PROCESS=true`, its Streamable HTTP ASGI application is mounted inside the FastAPI application. The FastAPI lifespan explicitly starts the MCP session manager.

In local development, `MCP_IN_PROCESS=false` keeps the MCP server on its own local process (port `8001`) while the FastAPI application runs on port `8000`.

---

## Core workflows

### 1. Conversational assistant

The conversational assistant uses a LangGraph state graph. The graph stores message history and workflow state, and the FastAPI route uses a stable thread identifier to continue the same conversation.

```mermaid
flowchart TD
    A[User message] --> B[FastAPI /api/agent/chat]
    B --> C[Load or create LangGraph thread]
    C --> D[Classify intent]
    D --> E{Intent}
    E -->|Schedule or availability| F[Extract request details]
    E -->|Participant lookup| F
    E -->|Previous meeting question| G[Search meeting memory]
    E -->|Analytics| H[Run analytics tool]
    E -->|General conversation| I[Generate scoped response]
    E -->|Unknown or unclear| J[Clarify request]
    F --> K{Workflow path}
    K -->|Availability check| L[Check primary calendar]
    K -->|Scheduling| M[Resolve participants]
    M --> N[Check calendar availability]
    N --> O{Requested slot available?}
    O -->|Yes| P[Request explicit approval]
    O -->|No| Q[Offer closest available alternatives]
    P --> R{User decision}
    R -->|Approve with trusted grant| S[Create calendar event through MCP]
    R -->|Reject| T[Stop without creating event]
    L --> U[Save conversational result]
    G --> U
    H --> U
    I --> U
    J --> U
    Q --> U
    S --> U
    T --> U
    U --> V[Return response and checkpoint state]
```

At a high level, the assistant performs the following steps:

1. **Receive the message:** the authenticated API route appends the user's latest message to the conversation thread.
2. **Classify intent:** the classifier chooses the relevant path, such as scheduling, availability, participant resolution, previous-meeting retrieval, or analytics.
3. **Extract details:** structured extraction resolves dates, times, duration, title, participants, and other request fields using the conversation history.
4. **Execute a supported workflow:** LangGraph routes to calendar, participant, meeting-memory, or analytics operations.
5. **Persist the state:** the checkpointer stores conversation state under the thread identifier.

### 2. Meeting scheduling and approval

The scheduling workflow is intentionally approval-gated.

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant UI as Frontend
    participant API as FastAPI
    participant Graph as LangGraph agent
    participant MCP as MCP tools
    participant Google as Google Calendar
    participant DB as PostgreSQL

    User->>UI: Request a meeting in natural language
    UI->>API: POST /api/agent/chat + thread_id
    API->>Graph: Invoke graph with authenticated user context
    Graph->>Graph: Classify intent and extract meeting details
    Graph->>MCP: Resolve participant(s)
    MCP->>DB: Search user's directory / history
    DB-->>MCP: Participant matches
    MCP-->>Graph: Resolved participant details
    Graph->>MCP: get_available_slots
    MCP->>Google: Query organizer's primary calendar free/busy
    Google-->>MCP: Busy intervals
    MCP-->>Graph: Candidate available slots
    Graph->>API: Pause for explicit approval
    API-->>UI: Return approval request
    User->>UI: Approve or reject
    UI->>API: POST /api/agent/approval
    API->>API: Validate pending action and authenticated user
    alt User approves
        API->>Graph: Resume with trusted approval grant
        Graph->>MCP: create_meeting_event
        MCP->>MCP: Verify signed identity and approved action
        MCP->>Google: Create event and send invitations
        Google-->>MCP: Event details / Meet link when available
        MCP->>DB: Persist meeting and attendee records
        DB-->>MCP: Saved meeting
        MCP-->>Graph: Creation result
        Graph-->>API: Completed workflow
        API-->>UI: Meeting confirmation
    else User rejects
        API->>Graph: Resume with rejection
        Graph-->>API: Stop without creating event
        API-->>UI: Rejection confirmation
    end
```

Key safeguards:

- Availability is checked against the requesting user's primary Google Calendar.
- Participant resolution searches the user's directory and previous calendar attendees; new participant details require confirmation before being saved.
- The approval request is persisted as a LangGraph interrupt.
- The approval API verifies that the thread is actually waiting for the expected approval action.
- A trusted, short-lived backend-issued action grant is passed to the MCP layer after approval.
- The MCP tool independently verifies the signed user context and that the specific action was approved.

### 3. Post-meeting transcript intelligence

Recallo receives completed transcript data from TranscripTonic. The webhook authenticates the account through a per-user URL token, normalizes supported payload formats, and stores the transcript for background processing.

```mermaid
flowchart TD
    A[TranscripTonic completes a meeting] --> B[POST to Recallo webhook]
    B --> C[Validate per-user webhook token]
    C --> D[Normalize Simple or Advanced payload]
    D --> E[Normalize timestamps and transcript text]
    E --> F[Create SHA-256 idempotency fingerprint]
    F --> G{Already received?}
    G -->|Yes| H[Return duplicate response]
    G -->|No| I[Try to match an existing meeting]
    I --> J{Meeting matched?}
    J -->|Yes| K[Save transcript as pending]
    J -->|No| L[Save as unmatched_meeting]
    K --> M[Background worker claims job]
    M --> N[Post-meeting LangGraph workflow]
    N --> O[Load transcript, meeting and participants]
    O --> P[OpenAI structured intelligence extraction]
    P --> Q[Summary, key points, decisions, action items]
    Q --> R[Chunk transcript and generate embeddings]
    R --> S[Persist intelligence and 1536-dim vectors]
    S --> T[Mark transcript completed]
    P -->|Failure| U[Mark processing failed]
    R -->|Failure| U
    S -->|Failure| U
```

The processing stages are:

1. **Webhook authentication:** each Recallo user can generate a unique TranscripTonic webhook token. Recallo stores its hash, not the plaintext secret.
2. **Payload normalization:** Simple and Advanced transcript payloads are converted into normalized transcript text and chat-message records. Naive timestamps are interpreted in the user's configured timezone.
3. **Idempotency:** Recallo creates a SHA-256 fingerprint from normalized meeting and transcript content to avoid duplicate ingestion.
4. **Meeting association:** the webhook attempts to match the transcript to a Recallo meeting using the Google event ID, Google Meet code, or normalized meeting title and nearby start time.
5. **Queueing:** matched transcripts are stored with a pending processing status. Unmatched transcripts are retained with an `unmatched_meeting` status rather than being processed as if they belonged to a known meeting.
6. **Background processing:** the worker claims eligible jobs and invokes the post-meeting LangGraph workflow.
7. **Intelligence extraction:** OpenAI generates a structured summary, key points, decisions, and action items. Participant assignment and deadlines are constrained by the source transcript and known participant information.
8. **Embeddings:** transcript text is chunked and embedded with the configured OpenAI embedding model. The current database model expects 1536-dimensional vectors.
9. **Persistence:** summaries, decisions, action items, chunks, and embeddings are saved to PostgreSQL. The transcript is marked completed or failed.

### 4. Meeting Memory retrieval

Meeting Memory combines embedding generation with PostgreSQL vector similarity search.

```mermaid
flowchart LR
    A[User enters a question] --> B[Generate query embedding]
    B --> C[1536-dimensional vector]
    C --> D[PostgreSQL + pgvector]
    D --> E[Filter to authenticated user's completed transcripts]
    E --> F[Order by cosine distance]
    F --> G[Return relevant transcript chunks]
    G --> H[Display source meeting and discussion]
```

The search service embeds the user's question, then retrieves the nearest transcript chunks using cosine distance. Retrieval is scoped to the authenticated user and completed transcripts associated with the user's meetings. The assistant can also use retrieved passages to answer questions about previous meetings.

---

## MCP architecture

Recallo uses the official Python MCP SDK and a custom MCP client manager/server integration.

### Why MCP is used

The MCP layer provides a consistent tool interface between the LangGraph agent and application capabilities. It separates orchestration logic from the implementation of calendar, participant, transcript-memory, and analytics operations.

### Registered tool groups

| Tool | Purpose |
|---|---|
| `recallo_health_check` | Confirm that the MCP server is operational. |
| `list_participant_groups` | List the authenticated user's saved participant groups. |
| `resolve_participant` | Find a participant in the directory, saved groups, or historical attendee records. |
| `confirm_participant` | Save a participant after explicit approval. |
| `get_available_slots` | Retrieve available slots from the authenticated user's primary calendar. |
| `create_meeting_event` | Create a Google Calendar event after explicit approval. |
| `sync_attendee_responses` | Synchronize Google Calendar RSVP statuses with Recallo. |
| `search_meeting_memory` | Search the authenticated user's processed meeting transcripts. |
| `get_analytics_overview` | Retrieve workspace analytics overview. |
| `get_meeting_frequency` | Retrieve daily, weekly, or monthly meeting frequency. |
| `get_action_item_analytics` | Retrieve task status and assignee workload analytics. |
| `get_productivity_report` | Retrieve a combined productivity report. |

The MCP server also registers:

- **Resources:** workspace overview, authenticated meeting context, and authenticated transcript context.
- **Prompts:** scheduling suggestions, meeting briefing, meeting-memory queries, and related prompt templates.

### Internal identity and approval context

The MCP client attaches signed identity headers containing the Recallo user ID, timestamp, and approved-action context. The MCP server validates the HMAC signature and timestamp before resolving the user. Approval grants are restricted to explicitly supported actions and are only forwarded for the specific operation that requires them.

---

## Data model

The main persistence layer is PostgreSQL. The migration and ORM models use the `pgvector` extension for transcript embeddings.

| Entity / table | Purpose |
|---|---|
| `users` | Recallo account identity, Google subject, email, display name, timezone, encrypted Google refresh token, and hashed TranscripTonic webhook token. |
| `meetings` | User-owned meetings, dates, timezone, Google event ID, Google Meet URL, and meeting status. |
| `meeting_attendees` | Attendees associated with a meeting, optional participant link, email, and RSVP status. |
| `participants` | User-scoped participant directory entries. |
| `participant_groups` | User-owned reusable participant groups. |
| `participant_group_members` | Membership links between groups and participants. |
| `transcripts` | Ingested transcript content, provider fingerprint, meeting association, processing state, retry metadata, and errors. |
| `meeting_summaries` | Generated meeting summary text. |
| `meeting_decisions` | Structured decisions extracted from a meeting. |
| `action_items` | Extracted tasks, assignee information, due date, status, and extraction confidence. |
| `transcript_chunks` | Transcript chunks and their 1536-dimensional pgvector embeddings. |
| LangGraph checkpoint tables | Persist conversational state and resumable approval interruptions in PostgreSQL. |

Records are associated with an owning Recallo user. Repository and service operations use the authenticated user's identity when reading or modifying user-specific data.

---

## Technology stack

### Frontend

- **React** — component-based user interface.
- **TypeScript** — frontend type safety.
- **Vite** — development server and production bundler.
- **Tailwind CSS** — utility-first styling.
- **React Router** — client-side routing and protected workspace routes.
- **Recharts** — analytics visualizations.
- **Lucide React** — interface icons.

### Backend and orchestration

- **Python 3.12.10** — backend runtime.
- **FastAPI** — asynchronous API and application server.
- **Uvicorn** — ASGI server.
- **Pydantic / pydantic-settings** — request validation and environment configuration.
- **SQLAlchemy Async + asyncpg** — asynchronous database access.
- **Alembic** — database schema migrations.
- **LangGraph** — conversational and post-meeting workflow orchestration.
- **LangGraph PostgreSQL checkpointer** — persistent conversation state and approval resumability.
- **MCP Python SDK** — Streamable HTTP tools, resources, and prompts.

### AI and integrations

- **OpenAI API** — assistant responses, structured information extraction, and text embeddings.
- **Google OAuth 2.0** — user authentication and delegated calendar authorization.
- **Google Calendar API** — primary-calendar availability, event creation, conference links, and RSVP synchronization.
- **TranscripTonic** — completed transcript delivery through webhooks.
- **PostgreSQL + pgvector** — relational data and semantic transcript retrieval.

### Deployment

- **Cloudflare Pages** — frontend hosting and API/MCP reverse-proxy functions.
- **Render** — FastAPI web service, mounted MCP application, and transcript worker.
- **Supabase PostgreSQL** — deployed relational database and pgvector storage.

---

## Repository structure

```text
recallo/
├── app/
│   ├── agents/
│   │   ├── graph.py                 # Conversational LangGraph workflow
│   │   ├── nodes.py                 # Intent, extraction, scheduling and approval nodes
│   │   ├── state.py                 # Main workflow state and runtime context
│   │   ├── checkpointer.py          # PostgreSQL LangGraph checkpointer
│   │   ├── tools/
│   │   │   └── mcp_tools.py         # Adapter from LangGraph to MCP tools
│   │   └── post_meeting/
│   │       ├── graph.py             # Post-meeting LangGraph workflow
│   │       ├── nodes.py             # Transcript intelligence and persistence nodes
│   │       └── state.py             # Post-meeting workflow state
│   ├── api/
│   │   ├── dependencies.py          # Authenticated API dependencies
│   │   └── routes/                  # FastAPI route modules
│   ├── clients/
│   │   ├── google/                  # Google OAuth and Calendar clients
│   │   ├── mcp/                     # MCP client manager
│   │   └── openai_client.py         # OpenAI Responses and embeddings client
│   ├── core/
│   │   ├── config.py                # Application settings
│   │   ├── security.py              # Encryption and secret hashing
│   │   └── mcp_auth.py              # Signed internal MCP identity context
│   ├── database/
│   │   ├── models/                  # SQLAlchemy models
│   │   ├── base.py
│   │   └── session.py
│   ├── mcp_server/
│   │   ├── server.py                # MCP server and Streamable HTTP app
│   │   ├── tools/                   # Calendar, participant, transcript and analytics tools
│   │   ├── resources/               # Meeting and transcript resources
│   │   └── prompts/                 # Scheduling and meeting prompt templates
│   ├── repositories/                # Database access functions
│   ├── schemas/                     # Pydantic request and response schemas
│   ├── services/                    # Application and domain services
│   ├── workers/
│   │   └── transcript_worker.py     # Background transcript processing worker
│   └── main.py                      # FastAPI application and lifespan
├── frontend/
│   ├── functions/                   # Cloudflare Pages API and MCP proxy functions
│   ├── public/                      # Public static assets and Recallo logo
│   └── src/
│       ├── api/                     # Typed API clients
│       ├── components/              # Shared UI components and layout
│       ├── context/                 # Authentication provider
│       ├── hooks/                   # Frontend hooks
│       ├── pages/                   # Workspace pages
│       └── types/                   # Frontend API types
├── migrations/                      # Alembic migration history
├── tests/
│   └── integration/                # Integration workflow scripts
├── .python-version                 # Python runtime version
├── alembic.ini
├── render.yaml                     # Render Blueprint configuration
└── requirements.txt
```

---

## Local development

### Prerequisites

- Python **3.12.10** (the repository's `.python-version`).
- Node.js and npm compatible with the Vite version in `frontend/package-lock.json`.
- PostgreSQL with the `vector` extension available.
- A Google Cloud OAuth 2.0 Web application client.
- An OpenAI API key.
- A TranscripTonic account if you want to test transcript ingestion.

### 1. Clone the repository

```bash
git clone https://github.com/Fouad-Showmik/Recallo-AI-Powered-Meeting-Intelligence-Productivity-Platform.git
cd Recallo-AI-Powered-Meeting-Intelligence-Productivity-Platform
```

### 2. Create and activate a Python virtual environment

Linux / macOS / WSL:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
```

Windows PowerShell:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
```

Install backend dependencies:

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### 3. Configure environment variables

Create a `.env` file in the repository root. Use the [environment configuration](#environment-configuration) section below as a reference. Do not commit `.env` or real credentials to Git.

At minimum, configure the database, OpenAI, Google OAuth, session, encryption, and MCP internal-signing values before running the complete application.

### 4. Apply database migrations

With `DATABASE_URL` configured and PostgreSQL reachable:

```bash
alembic upgrade head
```

The initial schema migration enables the PostgreSQL `vector` extension and creates the application's relational and vector tables.

### 5. Start the local MCP server

For local development, use a separate MCP process. In a terminal with the virtual environment activated:

```bash
uvicorn app.mcp_server.server:app --host 127.0.0.1 --port 8001
```

Set the local environment values:

```dotenv
MCP_IN_PROCESS=false
MCP_SERVER_URL=http://127.0.0.1:8001/mcp
```

### 6. Start the FastAPI backend

In another terminal, from the repository root:

```bash
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

The local FastAPI API is available at:

- API base: `http://127.0.0.1:8000/api`
- Swagger UI: `http://127.0.0.1:8000/docs`
- Application health: `http://127.0.0.1:8000/api/health`
- Render-style process health: `http://127.0.0.1:8000/_origin-health`

### 7. Start the frontend

In another terminal:

```bash
cd frontend
npm ci
npm run dev
```

The Vite development server is configured for `http://127.0.0.1:5500`.

For local browser-to-backend requests, set the frontend environment value:

```dotenv
VITE_API_BASE_URL=http://127.0.0.1:8000/api
```

The backend's `FRONTEND_ORIGIN` must match the browser origin, which defaults to `http://127.0.0.1:5500` in the application settings.

### 8. Configure Google OAuth for local development

In the Google Cloud OAuth client, register the exact local redirect URI:

```text
http://127.0.0.1:8000/api/auth/google/callback
```

The configured `GOOGLE_REDIRECT_URI` must match it exactly. Use the same Google Cloud project and OAuth client values in the local `.env` file.

---

## Environment configuration

The application reads settings from environment variables and a root `.env` file. The table below describes the settings defined by the backend configuration and deployment Blueprint.

### Backend variables

| Variable | Purpose | Local development value / guidance |
|---|---|---|
| `APP_NAME` | Application display name. | `Recallo` |
| `APP_ENV` | Environment mode. | `development` locally; `production` on Render. |
| `APP_DEBUG` | FastAPI debug setting. | `true` locally; `false` in production. |
| `API_PREFIX` | Prefix for REST API routes. | `/api` |
| `DATABASE_URL` | PostgreSQL connection URI. | Use a PostgreSQL URI for a database with the `vector` extension. Keep credentials private. |
| `OPENAI_API_KEY` | OpenAI API authentication. | Set a private API key. |
| `OPENAI_MODEL` | Chat and structured-response model. | Defaults to `gpt-4.1-mini`; choose a model supported by your account. |
| `OPENAI_EMBEDDING_MODEL` | Embedding model. | Defaults to `text-embedding-3-small`. |
| `EMBEDDING_DIMENSIONS` | Embedding vector size. | `1536`; this must match the current `TranscriptChunk` database model. |
| `GOOGLE_CLIENT_ID` | Google OAuth client ID. | Set the Web application client ID. |
| `GOOGLE_CLIENT_SECRET` | Google OAuth client secret. | Store as a secret; never commit it. |
| `GOOGLE_REDIRECT_URI` | OAuth callback URL. | Local: `http://127.0.0.1:8000/api/auth/google/callback`. Production: the callback URL on the deployed frontend origin. |
| `TOKEN_ENCRYPTION_KEY` | Fernet key used to encrypt Google refresh tokens. | Generate a valid Fernet key; preserve it because existing encrypted tokens depend on it. |
| `SESSION_SECRET_KEY` | Signing secret for the browser session cookie. | Use a long, random, private value. |
| `SESSION_MAX_AGE_SECONDS` | Browser session maximum age. | Defaults to `604800` seconds (7 days). |
| `MCP_INTERNAL_SHARED_SECRET` | HMAC key for signed internal MCP identity and approval context. | Use a random secret of at least 32 characters. |
| `MCP_IN_PROCESS` | Whether MCP is mounted inside FastAPI. | `false` locally; `true` in the single-service Render deployment. |
| `MCP_SERVER_URL` | Streamable HTTP MCP endpoint used by the client manager. | Local: `http://127.0.0.1:8001/mcp`. Production Blueprint: `http://127.0.0.1:10000/mcp`. |
| `MCP_ALLOWED_HOSTS` | Allowed host values for production MCP transport security. | Review for the deployment hostname; do not widen unnecessarily. |
| `MCP_ALLOWED_ORIGINS` | Additional allowed MCP origins. | Optional comma-separated origins. |
| `API_PROXY_SECRET` | Secret shared by Cloudflare Pages Functions and Render to protect the origin. | In production, use a random value of at least 32 characters. Never expose it to browser code. |
| `FRONTEND_ORIGIN` | Frontend origin for redirects and CORS. | Local: `http://127.0.0.1:5500`. Production: the deployed frontend origin. |
| `TRANSCRIPT_WORKER_POLL_SECONDS` | Idle delay between transcript queue polls. | Defaults to `5.0`. |
| `TRANSCRIPT_WORKER_STALE_AFTER_SECONDS` | Age after which a stale processing claim can be recovered. | Defaults to `1800` seconds. |

### Frontend variables

| Variable | Purpose | Example |
|---|---|---|
| `VITE_API_BASE_URL` | API base URL used by the React application. | Local: `http://127.0.0.1:8000/api`; Cloudflare Pages: `/api`. |

### Cloudflare Pages Function variables

Configure these in the Cloudflare Pages project settings. They are used by the server-side Pages Functions, not browser JavaScript.

| Variable | Purpose |
|---|---|
| `RENDER_ORIGIN` | Base URL of the Render web service, without a trailing slash. |
| `RECALLO_PROXY_SECRET` | Must match the Render `API_PROXY_SECRET`. The Pages Function adds it as `X-Recallo-Proxy-Secret` when forwarding requests. |

### Generating local secrets

Generate a Fernet-compatible encryption key for `TOKEN_ENCRYPTION_KEY`:

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Generate a strong random value for `SESSION_SECRET_KEY` and `MCP_INTERNAL_SHARED_SECRET`:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Generate a separate random value for `API_PROXY_SECRET`; configure the same value in Render and Cloudflare Pages. Do not reuse production secrets in local development.

---

## Deployment architecture

The deployed topology uses one frontend project, one backend web service, and one PostgreSQL database.

```mermaid
flowchart TB
    Browser[Visitor browser]
    Pages[Cloudflare Pages<br/>React build from frontend/]
    Functions[Pages Functions<br/>API and MCP reverse proxy]
    Render[Render Web Service<br/>FastAPI + mounted MCP + transcript worker]
    Supabase[(Supabase PostgreSQL<br/>pgvector)]
    Google[Google OAuth and Calendar]
    OpenAI[OpenAI API]
    TT[TranscripTonic]

    Browser --> Pages
    Pages --> Functions
    Functions -->|RENDER_ORIGIN + server-side proxy secret| Render
    Render <--> Supabase
    Render <--> Google
    Render <--> OpenAI
    TT -->|per-user webhook URL token| Render
```

### Cloudflare Pages

The frontend project is configured with:

- **Root directory:** `frontend`
- **Build command:** `npm ci && npm run build`
- **Build output directory:** `dist`
- **Frontend API base URL:** `/api`

The Pages Functions under `frontend/functions/` proxy API and MCP traffic to Render. They add the origin-protection secret on the server side and forward redirects manually so Google OAuth redirects can reach the browser.

### Render

The root `render.yaml` defines the Render web service. The production process runs Uvicorn on `0.0.0.0:$PORT` and uses `/_origin-health` as Render's health-check path.

Production-specific settings include:

- `APP_ENV=production`
- `APP_DEBUG=false`
- `MCP_IN_PROCESS=true`
- MCP Streamable HTTP mounted in the FastAPI process
- Transcript worker started by the FastAPI lifespan
- PostgreSQL connection supplied through `DATABASE_URL`
- API origin protection through `API_PROXY_SECRET`

### Database migrations

Apply schema changes with Alembic when deploying a change that modifies the database schema:

```bash
alembic upgrade head
```

Application-only code changes do not inherently require a migration. Keep migration execution and application startup aligned with the deployment process used by the project.

### Production URLs

| Purpose | URL |
|---|---|
| Recallo frontend | `https://recallo-6vp.pages.dev` |
| Public application health through Cloudflare | `https://recallo-6vp.pages.dev/api/health` |
| Render process health path | `/_origin-health` (configured as Render's health-check path) |
| OAuth callback | `https://recallo-6vp.pages.dev/api/auth/google/callback` |

If the public frontend hostname changes, update the OAuth redirect URI, `FRONTEND_ORIGIN`, Cloudflare Pages configuration, and Google Cloud OAuth client configuration consistently.

---

## API overview

All application REST endpoints use the configured API prefix, which defaults to `/api`. Most workspace endpoints require an authenticated Recallo session.

| Area | Route examples | Purpose |
|---|---|---|
| Authentication | `GET /api/auth/google/login`, `GET /api/auth/google/callback`, `GET /api/auth/me`, `POST /api/auth/logout` | Google sign-in, callback, current-user details, and logout. |
| Agent | `POST /api/agent/chat`, `POST /api/agent/approval`, `GET /api/agent/{thread_id}` | Start or continue a conversation, approve/reject a pending action, and restore a conversation. |
| Health | `GET /api/health`, `HEAD /api/health` | Check database and MCP dependency health. |
| Calendar | `POST /api/calendar/availability`, `POST /api/calendar/events`, `POST /api/calendar/events/{event_id}/sync-rsvps` | Availability, event creation, and RSVP synchronization. |
| Meetings | `GET /api/meetings`, `GET /api/meetings/{meeting_id}`, `PATCH /api/meetings/{meeting_id}`, `POST /api/meetings/{meeting_id}/cancel` | List, retrieve, update, and cancel meetings. |
| Participants | `/api/participants` and `/api/participants/groups` | Directory, participant resolution, and reusable groups. |
| Transcripts | `GET /api/transcripts`, `GET /api/transcripts/{transcript_id}` | List and retrieve transcripts. |
| Webhooks | `POST /api/webhooks/transcriptonic/{webhook_token}` | Receive completed TranscripTonic transcripts. |
| Action items | `GET /api/action-items`, `PATCH /api/action-items/{action_item_id}` | Retrieve and update action items. |
| Meeting Memory | `POST /api/meeting-memory/search` | Search semantically relevant transcript passages. |
| Analytics | `/api/analytics/*` | Overview, meeting frequency, action-item analytics, and productivity reports. |
| Prompt suggestions | `GET /api/prompts/suggestions` | Retrieve registered MCP prompt suggestions for frontend surfaces. |

For the complete request and response schemas, use the FastAPI OpenAPI documentation in a running development environment at `http://127.0.0.1:8000/docs`.

---

## Security and privacy

Recallo handles calendar credentials, meeting information, transcripts, and participant data. The implementation includes several controls to reduce unnecessary exposure and protect operations.

### Authentication and sessions

- Google OAuth is used to authenticate the user's Google identity.
- The OAuth flow validates the returned state value and uses a PKCE code verifier.
- The Google refresh token is encrypted before it is stored in the user record.
- The browser session is stored in a signed session cookie.
- User-specific API operations use the authenticated Recallo user ID.

### Calendar permissions

The current OAuth scopes include Google identity/profile information and:

- `https://www.googleapis.com/auth/calendar.freebusy`
- `https://www.googleapis.com/auth/calendar.events`

The application does not request Gmail message access in the current implementation. Calendar availability checks target the authenticated user's primary calendar.

### Origin protection

- In production, the FastAPI middleware rejects direct Render-origin requests unless the expected `X-Recallo-Proxy-Secret` header is present.
- Cloudflare Pages Functions add the proxy secret server-side before forwarding requests.
- The proxy secret must not be included in frontend source code or exposed to the browser.

### MCP identity and approval security

- MCP requests carry a signed user identity context.
- The MCP server validates the HMAC signature and timestamp.
- Approved actions are constrained to supported action names.
- Meeting creation and participant confirmation require an explicit approval grant from the trusted backend.
- Approval state is validated against the pending LangGraph checkpoint before the workflow resumes.

### Webhook security

- A per-user TranscripTonic webhook token is generated for the account.
- Recallo stores only its SHA-256 hash.
- The plaintext token is returned only when it is generated or rotated.
- Webhook payloads are normalized and fingerprinted to support idempotent ingestion.

### Data isolation

Participant, meeting, transcript, and semantic-search operations are scoped to the authenticated user's records. The meeting-memory search joins transcript and meeting ownership before returning matches.

### Operational guidance

- Never commit `.env`, API keys, Google client secrets, database credentials, proxy secrets, session secrets, encryption keys, or webhook tokens.
- Use separate secrets for development and production.
- Restrict Google OAuth scopes to those required by the application.
- Do not use real confidential meeting content when demonstrating the beta publicly.
- Rotate any credential that is accidentally exposed; removing it from the latest commit does not remove it from Git history.

---

## Testing

The repository contains integration scripts under `tests/integration/` for areas including:

- MCP connection, tool discovery, and adapter behavior.
- LangGraph workflow execution and PostgreSQL checkpoint persistence.
- Calendar availability and participant resolution.
- Meeting creation approval and approval-resume security.
- RSVP synchronization.

The current integration files are executable scripts and may require a configured PostgreSQL database, Google OAuth/calendar credentials, OpenAI access, and a reachable MCP server. They are not a self-contained unit-test suite that can be run safely against an arbitrary environment.

Run an individual script from the repository root with the project root on the Python import path. For example:

```bash
PYTHONPATH=. python tests/integration/test_recallo_availability_workflow.py
```

**Important:** inspect an integration script before running it. Some scripts use real external integrations; scheduling or MCP test scripts may create Google Calendar events or send invitations. Use a dedicated test account and test calendar, and confirm the script's side effects before execution. Do not run side-effecting integration scripts against a production user's calendar.

### Local validation commands

```bash
python -m compileall -q app
git diff --check
```

Frontend checks:

```bash
cd frontend
npm run lint
npm run build
```

---

## Health checks and monitoring

Recallo exposes two health endpoints for different purposes.

| Endpoint | What it checks | Intended use |
|---|---|---|
| `/_origin-health` | Returns a minimal HTTP 200 response when the FastAPI process is responding. It does not query dependencies. | Render web-service health check. |
| `/api/health` | Runs a database connectivity check (`SELECT 1`) and lists MCP tools to verify MCP connectivity. Returns HTTP 503 if a dependency check fails. | Application monitoring, such as UptimeRobot. |

The deployed external health URL is:

```text
https://recallo-6vp.pages.dev/api/health
```

An HTTP `HEAD` request is supported. The response body is empty for `HEAD`, while a successful `GET` returns a JSON status including the application, database, MCP connection, and available MCP tool names.

---

## Known beta limitations

- Google OAuth is currently configured for **External / Testing**. New testers may need to be added to the Google OAuth test-user list before sign-in succeeds.
- The application is a beta deployment. Availability, transcript processing, and analytics depend on the configured third-party services and the health of the deployed free-tier infrastructure.
- Calendar availability checks the requesting user's primary calendar only; it does not automatically inspect invitees' calendars.
- Transcript intelligence depends on successful TranscripTonic delivery, correct meeting association, OpenAI processing, and vector persistence.
- A transcript that cannot be associated with a Recallo meeting is retained as `unmatched_meeting` and does not enter the normal post-meeting processing path until it can be associated.

---

## Roadmap

Potential areas for continued development include:

- Complete Google OAuth branding and sensitive-scope verification for broader public access.
- Add a custom domain and publish public privacy and terms pages before a wider release.
- Expand automated test coverage and isolate side-effecting integration tests from real calendars.
- Improve operational visibility for transcript retries, unmatched transcripts, and integration failures.
- Continue refining natural-language scheduling, conversation-context retention, and participant resolution.
- Improve product onboarding and beta tester feedback collection.

---

## Contributing

Contributions, bug reports, and product feedback are welcome. Before opening a change:

1. Keep secrets and personal account data out of commits, screenshots, logs, and test fixtures.
2. Run the relevant backend or frontend validation commands.
3. Inspect integration tests for external side effects before executing them.
4. Update documentation when API behavior, environment configuration, workflows, or deployment settings change.

---

## License

Recallo is a proprietary software project. All rights reserved.

This repository is publicly available for portfolio demonstration, technical review, and educational reference. No general permission is granted to reuse, modify, redistribute, or commercially exploit the project's original materials.

For complete licensing terms and restrictions, see [LICENSE.md](LICENSE.md).

Third-party libraries, frameworks, and dependencies remain subject to their respective licenses.

---

**Recallo — AI-Powered Meeting Intelligence & Productivity Assistant.**
