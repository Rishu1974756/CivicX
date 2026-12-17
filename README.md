# CivicX — AI-Powered Civic Grievance Reporting & Tracking

> **Don't fill a complaint. Just show the problem.**

CivicX is an intelligent civic grievance platform that simplifies reporting public infrastructure issues using image understanding, GPS-based authority mapping, Retrieval-Augmented Generation (RAG), and Agentic AI for complaint progress tracking.

Citizens can report an issue through a React website or a Flutter mobile application. Both clients use the same FastAPI backend and MongoDB database, allowing a consistent complaint history across devices.

[![Live Website](https://img.shields.io/badge/Live%20Website-Vercel-000000?logo=vercel)](https://civic-x-sooty.vercel.app/)
[![Backend](https://img.shields.io/badge/Backend-Render-46E3B7?logo=render)](https://civicx-backend-6i9t.onrender.com)
[![API Docs](https://img.shields.io/badge/API-Swagger-009688?logo=fastapi)](https://civicx-backend-6i9t.onrender.com/docs)
[![Flutter](https://img.shields.io/badge/Mobile-Flutter-02569B?logo=flutter)](https://flutter.dev/)

**Prototype status:** Live web deployment and Android APK build reported. Authority communication is demonstrated through an approved demo Gmail recipient; this is not an official government grievance service. Hosting availability and individual features may vary during testing.

## Table of Contents

- [Problem Statement](#problem-statement)
- [Proposed Solution](#proposed-solution)
- [Key Features](#key-features)
- [System Architecture](#system-architecture)
- [AI Models and RAG](#ai-models-and-rag)
- [Agentic AI and Lifecycle Tracking](#agentic-ai-and-lifecycle-tracking)
- [Backend Optimization](#backend-optimization)
- [Technology Stack](#technology-stack)
- [Data Storage and Security](#data-storage-and-security)
- [Project Structure](#project-structure)
- [Local Setup](#local-setup)
- [Mobile Application](#mobile-application)
- [Deployment](#deployment)
- [Testing and Evaluation](#testing-and-evaluation)
- [Limitations and Future Scope](#limitations-and-future-scope)
- [Team](#team)

## Problem Statement

Citizens frequently encounter potholes, open manholes, garbage accumulation, drainage problems and damaged streetlights. Reporting such problems can involve lengthy forms, identifying the correct department, navigating multiple portals and repeatedly checking for updates. These barriers can discourage civic participation.

## Proposed Solution

CivicX brings issue identification, complaint preparation, citizen-authorized submission and progress tracking into one workflow. Rather than asking a citizen to compose a complaint from scratch, the application uses a photograph, device location and contextual information to prepare a structured report that the citizen can review before submission.

## Key Features

| Feature | Description |
| --- | --- |
| Image-based reporting | Identify civic issues using Gemini's multimodal capabilities. |
| Location-aware routing | Use device GPS, reverse geocoding and jurisdiction rules to identify the relevant authority. |
| AI complaint generation | Generate a formal complaint using GPT-OSS-120B through Groq. |
| RAG | Retrieve relevant civic guidelines and reference documents using MiniLM embeddings and ChromaDB. |
| Citizen review | Review, correct and explicitly confirm complaint details before sending. |
| Gmail integration | Connect each citizen's own Gmail account with consent for demo complaint submission and reply monitoring. |
| Agentic AI | Orchestrate complaint-related email retrieval, interpretation, validation and progress updates using LangGraph. |
| Complaint lifecycle | Track six workflow stages separately from authority-reported physical work percentage. |
| Manual follow-up | Record a reminder for unanswered complaints without automatically spamming authorities. |
| Shared web and mobile experience | Use the same backend, user records and complaint history on React and Flutter. |
| Authentication | Email/password and Google Sign-in, with separate Gmail authorization. |
| Image storage | Cloudinary integration for complaint image storage and delivery; verify successful upload and access in the deployed environment. |
| Resource-efficient inference | ONNX-based embedding execution and lazy initialization to reduce backend resource pressure. |

## System Architecture

```mermaid
flowchart TD
    A[React Web App] --> B[FastAPI Backend]
    M[Flutter Mobile App] --> B
    B --> C[Gemini Vision: Issue Identification]
    B --> D[GPS and Reverse Geocoding]
    C --> E[Authority Resolver]
    D --> E
    E --> F[RAG Retrieval]
    F --> G[MiniLM + ONNX Runtime]
    G --> H[(ChromaDB)]
    H --> I[Retrieved Context]
    I --> J[GPT-OSS-120B via Groq]
    E --> J
    J --> K[Citizen Review and Confirmation]
    K --> L[Demo Gmail Submission]
    L --> N[Authority Reply]
    N --> O[LangGraph Tracking Agent]
    O --> P[Validated Status Update]
    P --> Q[(MongoDB Atlas)]
    B --> Q
    B --> R[Cloudinary Image Storage]
    Q --> A
    Q --> M
```

### End-to-end workflow

1. The citizen signs in and captures or uploads a civic issue image (gallery use is intended for demo mode).
2. Device GPS supplies coordinates; reverse geocoding provides a readable location.
3. Gemini identifies the visible issue and relevant descriptive details.
4. The authority resolver uses category and jurisdiction information to identify an appropriate destination.
5. RAG retrieves relevant source material when available.
6. GPT-OSS-120B drafts a structured complaint from the supplied context.
7. The citizen reviews the complaint, edits inaccuracies and confirms submission.
8. In demo mode, the complaint is sent from the citizen's authorized Gmail to the approved demo authority recipient.
9. The tracking agent processes relevant replies and validates status changes.
10. The citizen views progress and explicitly verifies resolution when appropriate.

## AI Models and RAG

CivicX integrates pretrained models through APIs and local inference. It does not train or fine-tune a foundation model.

| Model / component | Role |
| --- | --- |
| Gemini Flash (`gemini-3.5-flash`, configured model identifier) | Multimodal image understanding and issue identification. |
| GPT-OSS-120B (`openai/gpt-oss-120b`) via Groq | Formal complaint generation and authority reply interpretation. |
| `sentence-transformers/all-MiniLM-L6-v2` | Generates 384-dimensional semantic text embeddings. |
| ONNX Runtime | Executes the pretrained embedding model in the optimized backend. |
| LangChain | Document processing, retrieval and context assembly. |
| ChromaDB | Vector storage and similarity retrieval. |
| LangGraph | Orchestration of the complaint tracking workflow. |

Model availability depends on the respective provider and configured account. Groq is the inference platform, not the name of the LLM. ONNX Runtime is an execution engine, not a new embedding model.

### RAG architecture

**Offline knowledge preparation:**

```mermaid
flowchart LR
    A[Official Reference Documents] --> B[Text Extraction and Cleaning]
    B --> C[Document Chunking]
    C --> D[MiniLM Embeddings via ONNX]
    D --> E[(ChromaDB: Vectors, Text, Metadata)]
```

**Online retrieval and generation:**

```mermaid
flowchart LR
    A[Issue Category and Location] --> B[Query Embedding]
    B --> C[Semantic Similarity Search]
    C --> D[Relevant Document Chunks]
    D --> E[Context and Instructions]
    E --> F[GPT-OSS-120B]
    F --> G[Structured Complaint]
```

For example, a query about an open manhole can retrieve relevant drainage or public safety guidance even when the document uses different wording. The retrieved text, location and verified routing information are supplied to the LLM. If no relevant source is available, the system should disclose that rather than invent a guideline or citation.

The ONNX migration report recorded a rebuilt vector store with 51 entries and FP32 embedding compatibility checks. This is a reported snapshot, not a claim that every jurisdiction or issue category has complete knowledge coverage.

### Hallucination reduction

Hallucinations may occur during issue classification, complaint generation, authority selection or email interpretation. CivicX uses or is designed to use the following safeguards:

- Ground complaint generation in retrieved documents and supplied evidence.
- Use device location and verified jurisdiction rules instead of guessing an authority.
- Constrain model responses using prompts and structured output schemas.
- Validate data types, required fields, status transitions and explicitly reported percentages.
- Allow citizen review and correction before submission.
- Treat incoming email content as untrusted data, not executable instructions.
- Never invent official registration IDs, citations, work percentages or resolution evidence.

RAG reduces hallucination risk but cannot guarantee factual correctness. Classification accuracy, retrieval quality and hallucination rates require separately labeled evaluation datasets.

## Agentic AI and Lifecycle Tracking

The Gmail tracking workflow uses LangGraph to coordinate the following steps:

```mermaid
flowchart TD
    A[Authorized Citizen Gmail] --> B[Retrieve Relevant Complaint Thread]
    B --> C[Match Complaint Reference and Validate Sender]
    C --> D[Extract New Reply Content]
    D --> E[GPT-OSS-120B Structured Extraction]
    E --> F{Valid Update?}
    F -->|Yes| G[Update MongoDB and Status History]
    F -->|No| H[Retain Existing Status or Flag for Review]
    G --> I[Website and Mobile Dashboard]
```

### Six-stage lifecycle

| Stage | Meaning |
| --- | --- |
| 1. Submitted | Complaint submission recorded; this does not imply official registration. |
| 2. Acknowledged | Authority confirms receipt. |
| 3. Registered | Authority explicitly confirms registration. |
| 4. In Progress | Authority reports that work is underway. |
| 5. Authority Resolved | Authority reports completion or resolution. |
| 6. Citizen Verified | Citizen explicitly confirms the reported resolution. |

**Workflow stage and physical work percentage are separate.** For example, Stage 4 of 6 does not imply 66.7% physical completion. If an authority reports 60% work completed, the dashboard can display 60%. If no percentage is supplied, the agent must not fabricate one.

The manual follow-up feature records a reminder when an authority has not responded. It does not automatically send repeated emails to authorities.

## Backend Optimization

During deployment, Render explicitly reported repeated out-of-memory failures because the original backend exceeded its 512 MB runtime memory limit. The project was optimized in stages:

| Aspect | Original | Optimized approach |
| --- | --- | --- |
| Embedding execution | SentenceTransformers with PyTorch | Lightweight ONNX Runtime implementation |
| Embedding model | all-MiniLM-L6-v2 | Same model retained |
| Dependencies | GPU-enabled PyTorch and NVIDIA libraries | CPU-only intermediate build, then ONNX migration |
| Initialization | Model loading at startup | Lazy initialization |
| Vector store | Original embedding collection | Compatibility checks and rebuilt ONNX vectors |
| Gmail monitor | Frequent background polling | More resource-conscious polling and processing |
| Service health | Startup and runtime failures | Lightweight health checks and graceful error handling |

### Measured deployment-size improvement

| Build | Compressed deployment size |
| --- | ---: |
| Original GPU-enabled PyTorch | 3.4 GiB |
| Intermediate CPU-only PyTorch | 651 MiB |
| Approximate reduction | 81.3% |

The 81.3% figure measures **compressed build size**, not RAM or CPU utilization. CPU-only PyTorch still exceeded the memory limit. ONNX FP32 and INT8 benchmarking was initiated to evaluate further improvements. No final measured CPU, RAM or latency improvement is claimed here without the final benchmark report.

## Technology Stack

| Layer | Technologies |
| --- | --- |
| Web frontend | React, Vite, TypeScript, Tailwind CSS, React Router |
| Mobile | Flutter, Dart, Material 3, Riverpod, GoRouter, Dio |
| Backend | Python, FastAPI, Uvicorn, Pydantic |
| AI | Gemini API, Groq API, GPT-OSS-120B |
| RAG | LangChain, all-MiniLM-L6-v2, ONNX Runtime, ChromaDB |
| Agentic AI | LangGraph |
| Application database | MongoDB Atlas |
| Image storage | Cloudinary |
| Location | Device GPS, OpenStreetMap, Nominatim |
| Authentication | Google OAuth, JWT, password hashing, Flutter secure storage |
| Email | Gmail API with per-user OAuth consent |
| Hosting | Vercel (web), Render (backend) |
| Version control | Git and GitHub |

## Data Storage and Security

- **MongoDB Atlas:** user accounts, complaints, complaint lifecycle, email references, notifications and encrypted Gmail connection records. The configured database name is `one_click_report`.
- **ChromaDB:** document chunks, embeddings and retrieval metadata. Maintain embedding model signatures and rebuild incompatible collections safely.
- **Cloudinary:** uploaded image assets and delivery references. Store image metadata in MongoDB and enforce appropriate access controls.

Keep credentials exclusively in backend environment variables. Do not expose Gemini, Groq, MongoDB, Cloudinary or OAuth secrets in the frontend or APK. Google Sign-in and Gmail access require separate authorization. The Gmail integration should request only necessary permissions, encrypt tokens, and restrict processing to relevant complaint threads. Public Gmail access may require Google OAuth verification and a security assessment. Do not send unrelated mailbox content to AI providers.

## Project Structure

Representative project layout (consult the repository for the exact current files):

```text
CivicX/
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── core/
│   │   ├── database/
│   │   ├── rag/
│   │   └── ...
│   ├── chroma_store/
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── src/
│   ├── package.json
│   └── .env.example
├── mobile/
│   ├── lib/
│   ├── assets/
│   ├── android/
│   ├── ios/
│   ├── test/
│   ├── pubspec.yaml
│   └── README.md
├── tests/
├── .gitignore
└── README.md
```

## Local Setup

### Prerequisites

- Git
- Python 3.12 (the deployment used Python 3.12.10)
- Node.js and npm compatible with the frontend package configuration
- MongoDB Atlas database and appropriate network access
- AI provider, Cloudinary and OAuth credentials
- Flutter SDK, Android SDK and JDK for mobile development

### 1. Clone the repository

```bash
git clone https://github.com/Rishu1974756/CivicX.git
cd CivicX
```

### 2. Start the backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Create `backend/.env` from the current backend configuration example. Use your own credentials; do not commit the file. The following is a configuration guide, not a substitute for checking the latest `.env.example` and ONNX-specific settings.

```dotenv
APP_ENV=development
APP_MODE=demo
JWT_SECRET_KEY=REPLACE_WITH_SECURE_RANDOM_SECRET
BACKEND_URL=http://127.0.0.1:8000
FRONTEND_URL=http://localhost:5174
CORS_ORIGINS=http://localhost:5174,http://127.0.0.1:5174
RATE_LIMIT_ENABLED=true

MONGODB_URI=REPLACE_WITH_MONGODB_URI
MONGODB_DB_NAME=one_click_report

GEMINI_API_KEY=REPLACE_WITH_API_KEY
GEMINI_MODEL=gemini-3.5-flash
GROQ_API_KEY=REPLACE_WITH_API_KEY
GROQ_MODEL=openai/gpt-oss-120b
EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2

CLOUDINARY_CLOUD_NAME=REPLACE_WITH_CLOUD_NAME
CLOUDINARY_API_KEY=REPLACE_WITH_API_KEY
CLOUDINARY_API_SECRET=REPLACE_WITH_API_SECRET

GOOGLE_CLIENT_ID=REPLACE_WITH_WEB_CLIENT_ID
GOOGLE_CLIENT_SECRET=REPLACE_WITH_WEB_CLIENT_SECRET
GOOGLE_REDIRECT_URI=http://localhost:5174/auth/google/callback

EMAIL_PROVIDER=gmail_api
EMAIL_DISPATCH_ENABLED=false
DEMO_RECIPIENT_EMAIL=REPLACE_WITH_APPROVED_DEMO_RECIPIENT
DEMO_APPROVED_REPLY_SENDERS=REPLACE_WITH_APPROVED_DEMO_SENDER
GMAIL_CLIENT_ID=REPLACE_WITH_GMAIL_CLIENT_ID
GMAIL_CLIENT_SECRET=REPLACE_WITH_GMAIL_CLIENT_SECRET
GMAIL_REDIRECT_URI=http://localhost:8000/api/auth/gmail/callback
GMAIL_TOKEN_ENCRYPTION_KEY=REPLACE_WITH_FERNET_KEY
GMAIL_MONITORING_ENABLED=false
GMAIL_POLL_INTERVAL_SECONDS=300

DIGIT_PGR_ENABLED=false
```

Enable demo email dispatch and monitoring only after OAuth and recipient restrictions have been configured and tested. Preserve any existing token encryption key when redeploying to keep existing encrypted connections usable.

Run the backend:

```powershell
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

- API documentation: http://127.0.0.1:8000/docs
- Health endpoint: http://127.0.0.1:8000/health (optimized backend)

### 3. Start the frontend

In another terminal, from the repository root:

```powershell
cd frontend
npm install
```

Create `frontend/.env`:

```dotenv
VITE_API_BASE_URL=http://127.0.0.1:8000
```

```powershell
npm run dev -- --port 5174 --strictPort
```

Open http://localhost:5174. Use the exact environment variable names from the current frontend code.

## Mobile Application

The Flutter mobile application lives in `mobile/` and uses the same FastAPI backend. It includes sign-in, camera-based reporting, GPS, complaint review, history, Gmail connection and progress tracking screens.

### Development and build

```powershell
cd mobile
flutter doctor
flutter pub get
flutter analyze
flutter test
```

Build an Android APK using the deployed backend:

```powershell
flutter build apk --release --dart-define=CIVICX_ENV=production --dart-define=CIVICX_API_BASE_URL=https://civicx-backend-6i9t.onrender.com --dart-define=CIVICX_ALLOW_DEMO_GALLERY=true
```

The gallery flag above is for the demo. Disable it for a live-camera-only release and enforce the restriction server-side. Native Android Google Sign-in requires an Android OAuth client registered in the same Google Cloud project with the actual APK package name (`com.civicx.app`) and signing certificate SHA-1. Retain the Web Client ID as the `serverClientId` for backend ID-token verification. Do not store OAuth client secrets in the APK.

APK output:

```text
mobile/build/app/outputs/flutter-apk/app-release.apk
```

A publicly distributed release needs proper signing, privacy disclosures and real-device testing. The debug-signed prototype APK is not equivalent to a Play Store-ready release. Keep signing keys and `key.properties` private.

## Deployment

### Render — shared FastAPI backend

| Setting | Value |
| --- | --- |
| Service type | Web Service |
| Branch | `main` |
| Root directory | `backend` |
| Python version | `3.12.10` (previously used) |
| Build command | `pip install -r requirements.txt` (ONNX-only production requirements) |
| Start command | `uvicorn app.main:app --host 0.0.0.0 --port $PORT` |
| Health check path | `/health`, if available in the deployed version |

Set backend environment variables securely on Render. The optimized build command assumes PyTorch is no longer required by production dependencies. Ensure the ChromaDB knowledge base and model files are available or rebuilt reliably after deployment; free instance storage may be ephemeral. Free hosting may sleep when inactive, interrupting background Gmail monitoring. Test peak memory during actual AI requests, not only startup.

### Vercel — React frontend

| Setting | Value |
| --- | --- |
| Framework | Vite |
| Root directory | `frontend` |
| Build command | `npm run build` |
| Output directory | `dist` |
| Install command | `npm install` |

Set the production frontend environment variable:

```dotenv
VITE_API_BASE_URL=https://civicx-backend-6i9t.onrender.com
```

Redeploy after changing build-time frontend variables. Ensure SPA routes such as OAuth callbacks resolve correctly.

### Live backend URLs

```dotenv
APP_ENV=production
APP_MODE=demo
BACKEND_URL=https://civicx-backend-6i9t.onrender.com
FRONTEND_URL=https://civic-x-sooty.vercel.app
CORS_ORIGINS=https://civic-x-sooty.vercel.app
GOOGLE_REDIRECT_URI=https://civic-x-sooty.vercel.app/auth/google/callback
GMAIL_REDIRECT_URI=https://civicx-backend-6i9t.onrender.com/api/auth/gmail/callback
```

Keep demo mode enabled until official integrations are authorized. Register the exact local and live callback URLs in the corresponding Google OAuth clients. The Web, Gmail and Android clients serve distinct purposes. Website and mobile share one backend deployment.

## Testing and Evaluation

Suggested evaluation criteria:

| Area | Evaluation method |
| --- | --- |
| Image understanding | Compare predicted issue categories against labeled photographs. |
| Authority routing | Compare predicted authorities against verified category/jurisdiction references. |
| RAG | Measure retrieval relevance, source coverage and grounding. |
| Hallucination | Count unsupported claims, invented identifiers and invented progress values. |
| Agentic AI | Compare extracted status and percentages against labeled authority emails. |
| Performance | Measure response latency, peak memory, CPU utilization and recovery from failures. |
| Security | Test authorization, account isolation, token handling and malformed or malicious inputs. |
| Web/mobile | Test real user flows, permissions, poor connectivity and backend unavailability. |

An earlier implementation report stated that 131 backend/integration/security tests, 23 web end-to-end tests and 37 frontend tests passed (191 total). A later mobile report stated that 9 Flutter tests passed. These are reported results from particular development snapshots, not a guarantee that the latest deployment passes every test or that live third-party integrations have been fully verified.

Example local verification commands (run from the appropriate directory):

```bash
python -m pytest backend/tests tests/backend tests/integration tests/security
npm test --prefix frontend -- --run
npm run build --prefix frontend
```

For the mobile application, run `flutter analyze` and `flutter test` inside `mobile/`. Review the latest test report and repeat tests after changes.

## Limitations and Future Scope

- **Authorized government integrations:** connect to appropriate official grievance APIs only with verified access and authorization. The current demo does not establish a government partnership or official complaint registration.
- **Fake-image prevention:** strengthen live-camera capture using multi-angle challenges, screen detection, duplicate checks, timestamp/location consistency and review of suspicious reports. No detector guarantees authenticity; these are proposed enhancements unless independently verified in the current build.
- **Duplicate reports:** improve category, location and visual-similarity matching without incorrectly merging distinct issues.
- **Resolution evidence:** verify image upload, attachment processing and before/after display; never treat simulated photographs as genuine repair proof.
- **Reliability:** improve Cloudinary delivery, persistent vector storage, background monitoring, error handling and memory profiling.
- **Scalability:** evaluate caching, queues, horizontal scaling and database indexing under realistic load. Large-scale user capacity has not yet been demonstrated.
- **Accessibility:** expand multilingual support and inclusive mobile workflows.
- **Sustainability:** explore nonintrusive advertising on appropriate public pages and optional institutional subscriptions or integrations, while keeping essential reporting accessible. These are planned options, not established revenue.

CivicX simplifies civic reporting and tracking. It cannot guarantee that an authority will respond or physically resolve a problem. AI-generated output and authority-reported resolution require appropriate verification.

## Team

| Member | Roll number |
| --- | --- |
| Rishu Kumar | 24501A4246 |
| P Venkatesh | 23501A4239 |
| V Chaitanya Sai | 24501A4261 |
| A Yaswanth | 24501A4206 |

**Institution:** Prasad V. Potluri Siddhartha Institute of Technology (PVPSIT)

---

**CivicX — From a photograph to a tracked civic complaint.**
