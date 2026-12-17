from contextlib import contextmanager
import os
from pathlib import Path
import socket
import subprocess
import threading
import time
from unittest.mock import patch

import chromadb
from playwright.sync_api import sync_playwright
import pytest
import requests
import uvicorn

from app.authority.schemas import IntegrationMethod, StatusSyncOutcome, SubmissionOutcome
from app.core.config import Settings
from app.database.models import ComplaintStatus, LocationInfo
from app.main import create_app
from app.rag.knowledge_base import ChromaKnowledgeBase, seed_knowledge_base
from app.rag.retriever import AuthorityRagRetriever
from tests.qa_helpers import ROOT_DIR, DeterministicEmbeddings, InMemoryRepository, make_image_bytes


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


@pytest.fixture(scope="session")
def e2e_servers(tmp_path_factory):
    """Launch real Uvicorn FastAPI backend + Vite React frontend for Playwright browser tests."""
    tmp_dir = tmp_path_factory.mktemp("e2e_env")
    backend_port = _free_port()
    frontend_port = _free_port()

    e2e_settings = Settings(
        APP_ENV="test",
        JWT_SECRET_KEY="e2e-test-secret-key-with-at-least-32-chars",
        GEMINI_API_KEY="e2e-fake-gemini",
        GROQ_API_KEY="e2e-fake-groq",
        MONGODB_URI="mongodb://localhost:27017",
        CLOUDINARY_CLOUD_NAME="e2e-cloud",
        CLOUDINARY_API_KEY="e2e-key",
        CLOUDINARY_API_SECRET="e2e-secret",
        SWACHHATA_VENDOR_NAME="e2e_vendor",
        SWACHHATA_ACCESS_KEY="e2e_access_key",
        GOOGLE_CLIENT_ID="",
        GOOGLE_CLIENT_SECRET="",
        GOOGLE_REDIRECT_URI="",
        DEMO_RECIPIENT_EMAIL="",
        DEMO_APPROVED_REPLY_SENDERS="",
        EMAIL_DISPATCH_ENABLED=False,
        SMTP_HOST="",
        GMAIL_CLIENT_ID="",
        GMAIL_CLIENT_SECRET="",
        GMAIL_REDIRECT_URI="http://localhost:8000/api/auth/gmail/callback",
        GMAIL_TOKEN_ENCRYPTION_KEY="e2e-test-gmail-encryption-key-material",
        GMAIL_REFRESH_TOKEN="",
        GMAIL_MONITORING_ENABLED=False,
        CORS_ORIGINS=f"http://127.0.0.1:{frontend_port},http://localhost:{frontend_port}",
        KNOWLEDGE_DIR=str(ROOT_DIR / "data" / "knowledge"),
        CHROMA_PERSIST_DIR=str(tmp_dir / "chroma"),
    )

    repo = InMemoryRepository()
    chroma_client = chromadb.EphemeralClient()
    kb = ChromaKnowledgeBase(
        persist_directory=e2e_settings.CHROMA_PERSIST_DIR,
        embedding_function=DeterministicEmbeddings(),
        collection_name="e2e_rag_docs",
        client=chroma_client,
    )
    seed_knowledge_base(kb, e2e_settings)
    retriever = AuthorityRagRetriever(settings=e2e_settings, knowledge_base=kb, auto_seed=False)

    mock_location = LocationInfo(
        latitude=16.501066,
        longitude=80.672676,
        gps_accuracy=18.0,
        formatted_address="MG Road, Patamata, Vijayawada, 520010, Andhra Pradesh",
        city="Vijayawada",
        state="Andhra Pradesh",
        postcode="520010",
    )
    mock_vision = {
        "issue_type": "open_manhole_or_drain",
        "issue_label": "Open Manholes or Drains",
        "sector": "drainage_sewerage",
        "sector_label": "Drainage & Sewerage",
        "severity": "CRITICAL",
        "confidence": 0.97,
        "description": "Open circular manhole with displaced cover on concrete pavement.",
        "visual_evidence": ["Open manhole pit", "Displaced metal lid"],
    }

    def fake_generate(vision_data, location, authority_name, category_id, category_name, required_fields, rag_docs=None, settings=None, groq_client=None, language="en", **kwargs):
        return {
            "issue_type": vision_data["issue_type"],
            "issue_label": vision_data["issue_label"],
            "sector": vision_data["sector"],
            "sector_label": vision_data["sector_label"],
            "severity": vision_data["severity"],
            "confidence": vision_data["confidence"],
            "visual_evidence": vision_data["visual_evidence"],
            "category_id": str(category_id),
            "category_name": str(category_name),
            "latitude": location.latitude,
            "longitude": location.longitude,
            "gps_accuracy": location.gps_accuracy,
            "address": location.formatted_address,
            "formal_description": f"Open manhole hazard reported for {authority_name} along MG Road, Vijayawada.",
            "public_safety_impact": "Immediate fall risk for pedestrians and two-wheelers.",
            "action_required": "Barricade opening and secure manhole cover.",
            "suggested_landmark": "Near MG Road Junction",
        }

    # Tiny inline data-URI PNG so browser <img> loads cleanly offline without external internet dependency
    inline_png_data_url = (
        "data:image/png;base64,"
        "iVBORw0KGgoAAAANSUhEUgAAAAoAAAAKCAYAAACNMs+9AAAAFUlEQVR42mNk+M9Qz0AEYBxVSF+FAAhKDveksOjmAAAAAElFTkSuQmCC"
    )

    sw_submit_outcome = SubmissionOutcome(
        success=True,
        status=ComplaintStatus.SUBMITTED,
        government_id="W03000C55544433",
        government_status="Open on Swachhata",
        submission_method=IntegrationMethod.OFFICIAL_API,
        portal_url="https://swachh.city/",
        message="Complaint submitted to Swachhata successfully.",
        raw_summary={"generic_id": "W03000C55544433"},
    )
    sw_sync_outcome = StatusSyncOutcome(
        supported=True,
        status=ComplaintStatus.GOV_RESOLVED,
        government_status="Resolved on Swachhata",
        message="Synced live status from Swachhata: Resolved on Swachhata.",
        details={"wardName": "Patamata Ward 7"},
    )

    app = create_app(
        settings_override=e2e_settings,
        repo_override=repo,
        rag_retriever_override=retriever,
    )

    config = uvicorn.Config(app, host="127.0.0.1", port=backend_port, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)

    with (
        patch("app.api.complaints.reverse_geocode", return_value=mock_location),
        patch("app.api.complaints.analyze_civic_issue", return_value=mock_vision),
        patch("app.api.complaints.generate_formal_complaint", side_effect=fake_generate),
        patch("app.api.complaints.upload_complaint_image", return_value=inline_png_data_url),
        patch("app.authority.adapters.swachhata.adapter.SwachhataAdapter.submit_complaint", return_value=sw_submit_outcome),
        patch("app.authority.adapters.swachhata.adapter.SwachhataAdapter.fetch_status", return_value=sw_sync_outcome),
    ):
        thread.start()
        for _ in range(40):
            if server.started:
                break
            time.sleep(0.1)

        env = dict(os.environ)
        env["VITE_PROXY_TARGET"] = f"http://127.0.0.1:{backend_port}"
        vite_cmd = "npm.cmd" if os.name == "nt" else "npm"
        vite_proc = subprocess.Popen(
            [vite_cmd, "run", "dev", "--", "--host", "127.0.0.1", "--port", str(frontend_port), "--strictPort"],
            cwd=str(ROOT_DIR / "frontend"),
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

        base_url = f"http://127.0.0.1:{frontend_port}"
        try:
            for _ in range(60):
                try:
                    r = requests.get(base_url, timeout=1.5)
                    if r.status_code == 200:
                        break
                except requests.RequestException:
                    time.sleep(0.25)
            else:
                raise RuntimeError("Vite dev server did not start in time for E2E tests.")

            yield {
                "base_url": base_url,
                "backend_url": f"http://127.0.0.1:{backend_port}",
                "repo": repo,
                "sample_image_path": str(_write_sample_jpg(tmp_dir)),
            }
        finally:
            vite_proc.terminate()
            try:
                vite_proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                vite_proc.kill()
            server.should_exit = True
            thread.join(timeout=5)


def _write_sample_jpg(tmp_dir: Path) -> Path:
    img_path = tmp_dir / "e2e_sample.jpg"
    img_path.write_bytes(make_image_bytes("JPEG", size=(120, 120)))
    return img_path


@pytest.fixture(scope="session")
def chrome_browser():
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        yield browser
        browser.close()


@contextmanager
def open_tracked_page(browser, base_url: str, viewport=None, permissions=None, geolocation=None):
    ctx_kwargs = {"viewport": viewport or {"width": 1280, "height": 800}}
    if permissions is not None:
        ctx_kwargs["permissions"] = permissions
    if geolocation is not None:
        ctx_kwargs["geolocation"] = geolocation
    context = browser.new_context(**ctx_kwargs)
    # Keep automated Playwright browser tests hermetic from external Google Fonts CDN resets
    context.route("https://fonts.googleapis.com/**", lambda route: route.fulfill(status=200, content_type="text/css", body=""))
    context.route("https://fonts.gstatic.com/**", lambda route: route.fulfill(status=200, body=b""))
    page = context.new_page()
    page_errors = []
    console_errors = []
    page.on("pageerror", lambda err: page_errors.append(str(err)))
    page.on(
        "console",
        lambda msg: console_errors.append(msg.text)
        if msg.type == "error" and "status of 4" not in msg.text and "status of 5" not in msg.text
        else None,
    )
    try:
        yield page, page_errors, console_errors
    finally:
        context.close()
