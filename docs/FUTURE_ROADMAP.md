# CivicX — Production & Government MCP Roadmap

CivicX is designed modularly so nationwide expansion and future standardized government APIs require zero frontend or AI-pipeline rewrites.

## Phase 1: Official Demonstration -> Municipal Pilot (Months 1–3)
- **Swachhata Partner Onboarding:** Complete vendor key provisioning with MoHUA (`SWACHHATA_VENDOR_NAME`, `SWACHHATA_ACCESS_KEY`) and verify consent-based public delivery URLs for photo evidence under `APP_MODE=production`.
- **Andhra Pradesh ULB / Puraseva Pilot:** Formalize G2G/API integration with AP CDMA (`Puraseva`) / `AP PGRS` for automated ward-level grievance submission and status polling across urban local bodies (Vijayawada, Visakhapatnam, Guntur).
- **Persistent Vector & Worker Infra:** Move ChromaDB to dedicated managed hosting (`CHROMA_SERVER_HOST`) and run `GmailTrackingAgent` on a non-sleeping worker alongside persistent checkpointing.

## Phase 2: Shared Municipal Stack Expansion (Months 4–6)
- **DIGIT PGR & UPYOG Rollouts:** Because Punjab `mSeva`, Odisha `Sujog`, and multiple NIUA UPYOG municipalities share standardized eGov DIGIT OpenAPI contracts, onboarding additional cities only requires authorized tenant URLs and OAuth service credentials inside `DigitPgrAdapter` / shared adapters.
- **API Setu & State PGRS Integrations:** Pursue formal onboarding with DARPG (CPGRAMS) and prioritized state portals (Karnataka Janaspandana, Telangana Prajavani, Tamil Nadu CM Helpline, Maharashtra Aaple Sarkar, Rajasthan Sampark, UP Jansunwai) via `government_api_registry/`.

## Phase 3: Standardized Government MCP Proposal (Months 6–12)
CivicX proposes partnering with central, state, and urban digital missions (NIUA / eGov / NIC) to expose grievance APIs via standardized **Model Context Protocol (MCP)** tool contracts wrapped cleanly around authenticated `GovernmentAdapter` backends:

```text
Proposed Standardized Government MCP Tools (Requires Official Authorization):
  - get_jurisdiction(lat, lon, road_ownership, urban_rural)
  - get_supported_categories(authority_id)
  - get_required_fields(authority_id, category_id)
  - validate_grievance(payload)
  - submit_grievance(payload, idempotency_key, citizen_consent_token)
  - get_grievance_status(official_complaint_id)
  - get_resolution_evidence(official_complaint_id)
  - request_reopening(official_complaint_id, citizen_feedback_evidence)
```

> **Strict Principle:** MCP serves as an interoperable tool interface—not a bypass around government authentication, citizen consent, or legal grievance accountability. Currently, CivicX does **not** claim that any government body operates live public MCP servers.
