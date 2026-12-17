# CivicX — Hackathon Judge & Technical Reviewer Q&A

## Problem & Innovation
- **Why CivicX when government apps like Swachhata already exist?**  
  Indian grievance infrastructure is fragmented across 28+ state portals, Swachhata, DIGIT/UPYOG ULBs, NHAI, and CPGRAMS. Ordinary citizens do not know whether a pothole belongs to a Municipality, State PWD, or NHAI, nor which category codes or formal language an authority expects. CivicX uses one photograph + GPS to identify the issue, resolve jurisdiction honestly, retrieve authority guidelines via RAG, draft the grievance, route/submit it, and track resolution in one unified citizen timeline.
- **Is CivicX just an LLM wrapper?**  
  No. The LLM handles only semantic vision classification, formal drafting, and messy email extraction. Core routing, schema enforcement, authentication, coordinate/authority locking, duplicate geo-checks, out-of-order lifecycle transitions, prompt-injection quarantining, and demo/production isolation are strictly **deterministic backend logic** stored in MongoDB Atlas.

## Government Integration & Scale
- **What if a state or ULB does not expose a public REST API?**  
  CivicX never invents endpoints. Our `government_api_registry/` explicitly classifies each jurisdiction (`documentation_available`, `sandbox_or_deployment_available`, `government_to_government`, or `portal_only`). When automated APIs lack credentials or don't exist, CivicX provides an honest **Portal Handoff** (prefilled grievance text + official portal link + optional official docket ID capture) or Demo Mode email workflow.
- **How does CivicX distinguish two different pothole authorities?**  
  Deterministic `AuthorityResolver` rules combine GPS/State/ULB with `road_ownership` (`municipal_street`, `state_highway`, `national_highway`). When jurisdiction is ambiguous, CivicX surfaces the verified eligible authorities and asks the citizen rather than guessing.
- **How will CivicX scale nationwide?**  
  Via **shared platform adapters** (`DigitPgrAdapter`, UPYOG) and JSON-driven config plugins (`authority/adapters/future_authorities/*.json`) loaded without changing frontend or AI pipelines.

## AI, RAG & Anti-Hallucination
- **Is RAG actually implemented, and why use it?**  
  Yes — `PyPDFLoader`/`TextLoader` -> SHA-256 deduplication -> HuggingFace `sentence-transformers/all-MiniLM-L6-v2` -> ChromaDB (`backend/app/rag/`). Retrieval uses `filter={"authority_id": authority_id}` so Swachhata category codes or AP guidelines never bleed across authorities. If a selected authority has no indexed documents, CivicX explicitly discloses that and forbids Groq from inventing procedures.
- **What if Gemini misclassifies the photo or Groq hallucinates?**  
  Citizens see and can change the detected category, edit text, refine the pin location, and switch authorities *before* submission (`POST /api/complaints/confirm`). Server-side `validate_prepared_complaint` locks verified coordinates and resolved authority regardless of LLM text.

## Tracking, Security & Reliability
- **How do you prevent email prompt injection in the Gmail Tracking Agent?**  
  Every inbound message passes deterministic thread/header/`CIVICX-` correlation BEFORE hitting Groq, wraps body text as untrusted input, runs regex/heuristic injection scans (`_PROMPT_INJECTION_RE`), validates sender/SPF/DKIM/DMARC alignment, strips fabricated `official_complaint_id`/`%`/dates not literally present in the email, and quarantines suspicious replies to `queued_for_review` instead of changing complaint status.
- **What happens if a citizen disagrees that an issue is fixed?**  
  CivicX separates `official_status` from citizen `resolution_feedback` (`Yes, resolved`, `No, problem still exists`, `Not checked yet`), preserves the authority status cleanly, and unlocks citizen-confirmed follow-up rather than faking an official reopening.
- **Are Google OAuth and Gmail inbox monitoring safe?**  
  Yes. Citizen OAuth requests only `openid email profile`, never personal Gmail access. Matching emails do not auto-link; citizens prove account ownership once (`link_token`). Gmail monitoring reads only CivicX's dedicated service inbox, and all secrets stay strictly on FastAPI (`SecretRedactionFilter` masks logs).
