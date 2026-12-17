# CivicX — Retrieval-Augmented Generation (RAG) Architecture

CivicX uses real **LangChain + ChromaDB + HuggingFace (`sentence-transformers/all-MiniLM-L6-v2`)** RAG (`backend/app/rag/`) to ground generated formal complaints in verified authority documentation without cross-state document contamination.

## 1. Ingestion Pipeline (`backend/app/rag/knowledge_base.py`, `ingestion.py`)

```text
data/knowledge/
├── Integrate_With_Swachhata_App_V2.2.pdf   (36 chunks, SHA-256 checksummed, per-page metadata)
├── ap_cdma_citizen_guide.md                (3 chunks)
├── cpgrams_citizen_guide.md                (3 chunks)
├── digit_pgr_citizen_guide.md              (3 chunks)
├── upyog_citizen_guide.md                  (3 chunks)
└── nhai_highways_guide.md                  (3 chunks)
        |
PyPDFLoader / TextLoader -> Cleaning -> RecursiveCharacterTextSplitter (chunk=800, overlap=120)
        |
HuggingFace Embeddings (`sentence-transformers/all-MiniLM-L6-v2`, cached singleton)
        |
ChromaDB Persistent Store (`./chroma_db` or HttpClient when `CHROMA_SERVER_HOST` set)
        + MongoDB `knowledge_documents` metadata ledger (source URL, version, checksum)
```

- **Incremental Ingestion & Deduplication:** `has_up_to_date_document(authority_id, source_name, doc_hash)` computes SHA-256 of every document before embedding so restarts skip unchanged documents cleanly.
- **No Secrets in RAG:** Government API keys and `.env` credentials are strictly excluded from indexed files and retriever metadata.

## 2. Scoped Retrieval & Anti-Injection (`backend/app/rag/retriever.py`)

1. Queries use strict metadata filtering: `filter={"authority_id": authority_id}` so Andhra Pradesh guidelines are never retrieved for Punjab or NHAI queries.
2. Retrieved chunks pass through `sanitize_untrusted_rag_snippet` to neutralize prompt-injection strings and control directives before reaching Groq.
3. Retrieval states are explicit:
   - `retrieved`: relevant chunks found.
   - `low_relevance_only`: chunks matched `authority_id` but scored poorly (`score < 0.0`).
   - `no_documents_for_authority`: empty result set; Groq prompt explicitly instructs: *"Do NOT invent official policy rules when documentation is absent."*
   - `rag_not_initialized` / `error`: gracefully degrades without fabricating citations.

## 3. Live Observed Verification Evidence

Verified live against real ChromaDB + HuggingFace + Groq (`scratch/live_verify.py`):
- Query for resolved authority `ap_cdma_puraseva` returned `rag_status="retrieved"`, `rag_sources_count=3`, top citation `ap_cdma_citizen_guide.md` (`score=0.2665`).
- Grounded Groq generation (`openai/gpt-oss-120b`) consumed retrieved context cleanly (`prompt_tokens=879`, `completion_tokens=574`, `total_tokens=1453`).
- Note observed during live run: Chroma default L2 distance yields uncalibrated negative scores on secondary chunks with LangChain's relevance wrapper (`score < 0`); keeping the `all(score < 0.0)` threshold prevents false rejections on valid primary domain chunks while preserving strict relevance checks.
