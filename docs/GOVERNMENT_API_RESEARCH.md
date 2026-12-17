# CivicX — All-India Government API Research & Registry

CivicX maintains an honest, verification-backed registry under `government_api_registry/` merging live workspace research with the supplied `CivicX_Government_API_Registry` dossier: **5 Central Government Platforms**, **4 Provider Reference Folders**, all **28 States**, all **8 Union Territories**, and **municipal local bodies** without inventing non-existent public APIs.

## 1. Registry Directory Layout

```text
government_api_registry/
├── README.md                          # Classification policy & DARPG discrepancy disclosure
├── registry.json                      # Normalized index served at GET /api/authorities/registry
├── central_government/                # swachhata, cpgrams (+ sources.md/config.example), dpg, highways, railways
├── providers/                         # digit_pgr, upyog, karnataka_ipgrs, shared_platforms
├── states/                            # 28 individual state metadata JSONs (with DARPG map classifications)
├── union_territories/                 # 8 individual UT metadata JSONs (with DARPG map classifications)
└── municipalities/
    └── verified_local_bodies/         # Verified major ULB portal directory
```

## 2. Classification Taxonomy Used Strictly Across Registry

- **`documentation_available`**: Official API documentation / OpenAPI / Postman / PDF specification verified (`Swachhata MoHUA V2.2`, `eGov DIGIT PGR`), requires vendor/government credentials for live submission.
- **`government_to_government` / `authorization_required`**: Restricted API Setu or bilateral government onboarding (`CPGRAMS DARPG`, `NIUA UPYOG PGR`).
- **`portal_only`**: Web portal / state citizen helpline only; no public third-party REST API exposed (`AP CDMA Puraseva`, `Karnataka Janaspandana / iPGRS`, `Telangana Prajavani`, `Tamil Nadu CM Helpline`, `Maharashtra Aaple Sarkar`, `Rajasthan Sampark`, `UP Jansunwai`, `Punjab mSeva`, `NHAI 1033`).
- **`unverified`**: DARPG state/UT third-party integration flags where map transcription conflicts with report headline totals.

## 3. DARPG State Integration Audit Finding (All 36 Jurisdictions)

The supplied DARPG report (`https://www.darpg.gov.in/static/uploads/2026/12/f4c3898d524775cc6ac990b4204942bd.pdf#page=11`) headline reports **16 full, 2 forward, 18 portal**, whereas its state/UT map transcription contains **19 full (`full_map_label`), 2 forward (`forward_map_label`), and 15 CPGRAMS/portal (`cpgrams_map_label`)**. CivicX records this discrepancy explicitly across all 36 jurisdictions and keeps `third_party_access: "unverified"` and `enabled: false` until formal DARPG verification.

## 4. Priority Platforms & Verified Technical Sources

| Platform / Authority | Scope | Adapter / Registry Path | Verified Official Technical Documentation & Contracts | Live Status in Workspace |
|---|---|---|---|---|
| **Swachhata (MoHUA)** | Pan-India Urban Sanitation | `adapters/swachhata/adapter.py` | Official PDF spec: `swachh.city/assets/files/Integrate_With_Swachhata_App_V2.2.pdf` & `old.swachh.city/help` (`data/knowledge/`) | **Credentials not configured** in `.env`; disabled until vendor keys added |
| **DIGIT PGR (eGov Foundation)** | Modular ULB OpenAPI | `adapters/digit_pgr/adapter.py` | OpenAPI YAML: `raw.githubusercontent.com/egovernments/egov-services/master/docs/rainmaker-pgr/contracts/Pgr-V.3.0.yml`; Postman: `getpostman.com/collections/fe735d32265b595074df`; Atlassian Wiki | **Credentials not configured** in `.env`; adapter unit-tested against OpenAPI shape |
| **NIUA UPYOG PGR** | National Urban Digital Mission ULB Stack | `registry/providers/upyog/` | `upyog.niua.in/homepage/` & `upyog.niua.org/` (`data/knowledge/upyog_citizen_guide.md`) | Documentation verified; portal handoff default |
| **CPGRAMS (DARPG) & DPG** | Central Ministries & Escalation | `central_government/cpgrams/` | API Setu collection: `directory.apisetu.gov.in/api-collection/pgportal` & `pgportal.gov.in/` | Restricted G2G; portal handoff active |
| **Karnataka Janaspandana / iPGRS** | Karnataka State PGRS | `providers/karnataka_ipgrs/` | India Stack Local Directory: `negd.gov.in/isl/Directory/statedata/407` & `ipgrs.karnataka.gov.in/` | Portal handoff active; third-party REST `unverified` |
| **NHAI / MoRTH & 8 State Portals** | Highways + AP/KA/TS/TN/MH/RJ/UP/PB | `adapters/future_authorities/*.json` & `adapters/ap_cdma/` | Official citizen portals (`cdma.ap.gov.in`, `nhai.gov.in`, etc.) | Portal handoff & helpline 1033 with honest docket tracking |
