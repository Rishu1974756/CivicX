# Adding Future Authority Integrations

## Zero-Code Portal Handoff Authority
Drop any `<authority_id>.json` matching `AuthorityMetadata` schema into this directory (`backend/app/authority/adapters/future_authorities/`). It is automatically discovered at startup by `AuthorityRegistry.load_config_only_directory()` and immediately evaluated by `AuthorityResolver`—without modifying Gemini Vision, Groq, GPS, RAG, or core complaint routes.

## Custom API Integration Authority
Create a package under `backend/app/authority/adapters/<authority_id>/` with `config.json` and a subclass of `AuthorityAdapter` implementing `submit_complaint` and `fetch_status`, then register it in `build_default_registry()`.
