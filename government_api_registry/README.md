# CivicX All-India Government API & Portal Registry

Verified Date: 2026-12-16 (merged with supplied `CivicX_Government_API_Registry` source dossier)

This registry tracks **all 28 Indian States**, **all 8 Union Territories**, **5 Central Government grievance platforms**, **4 provider reference folders** (`digit_pgr`, `upyog`, `karnataka_ipgrs`, `shared_platforms`), and **verified major Municipal Corporations**.

## DARPG State/UT Integration Audit Note

Per DARPG CPGRAMS documentation (`https://www.darpg.gov.in/static/uploads/2026/12/f4c3898d524775cc6ac990b4204942bd.pdf#page=11`), the report headline cites **16 full, 2 forward, 18 portal** while the state/UT map transcription lists **19 full (`full_map_label`), 2 forward (`forward_map_label`), 15 CPGRAMS/portal (`cpgrams_map_label`)**. All map-derived state labels in `states/` and `union_territories/` carry `darpg_third_party_access: "unverified"` and `darpg_enabled: false` pending direct DARPG confirmation.

## Honesty & Classification Policy

Every entry is strictly classified without fabricating unavailable endpoints or impersonating public access:

- `authorized_and_live_tested`: Live credentials provisioned & verified.
- `sandbox_tested`: Tested against authorized sandbox deployment.
- `documentation_available`: Official technical/OpenAPI/PDF contract verified (credentials still required before live calls).
- `government_to_government`: Platform exists for authorized ULB/state integrations (not open public API).
- `authorization_required`: Requires formal partner onboarding / IP whitelisting / OAuth client credentials.
- `portal_only`: Official citizen web/app portal exists; CivicX provides structured **Portal Handoff** without bypassing login/CAPTCHA.
- `unverified`: No official public documentation verified.
