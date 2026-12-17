import uuid

import chromadb
from fastapi.testclient import TestClient
import pytest

from app.core.config import get_settings
from app.database.mongodb import MongoRepository
from app.main import create_app
from app.rag.knowledge_base import ChromaKnowledgeBase, seed_knowledge_base
from app.rag.retriever import AuthorityRagRetriever
from tests.qa_helpers import ROOT_DIR, DeterministicEmbeddings


@pytest.fixture
def live_db_auth_client(tmp_path):
    base = get_settings()
    if not base.MONGODB_URI.strip():
        pytest.skip("MONGODB_URI is not set in .env")
    test_db_name = f"one_click_report_test_auth_{uuid.uuid4().hex[:8]}"
    test_settings = base.model_copy(
        update={
            "MONGODB_DB_NAME": test_db_name,
            "JWT_SECRET_KEY": "live-auth-test-jwt-secret-key-at-least-32-chars",
            "KNOWLEDGE_DIR": str(ROOT_DIR / "data" / "knowledge"),
            "CHROMA_PERSIST_DIR": str(tmp_path / "chroma"),
        }
    )
    repo = MongoRepository(test_settings)
    chroma_client = chromadb.EphemeralClient()
    kb = ChromaKnowledgeBase(
        persist_directory=test_settings.CHROMA_PERSIST_DIR,
        embedding_function=DeterministicEmbeddings(),
        collection_name=f"live_auth_{uuid.uuid4().hex[:6]}",
        client=chroma_client,
    )
    seed_knowledge_base(kb, test_settings)
    rag = AuthorityRagRetriever(settings=test_settings, knowledge_base=kb, auto_seed=False)
    app = create_app(settings_override=test_settings, repo_override=repo, rag_retriever_override=rag)
    try:
        with TestClient(app) as client:
            yield client, repo
    finally:
        try:
            repo._get_client().drop_database(test_db_name)
        except Exception:
            pass


def test_real_atlas_registration_login_invalid_login_and_session(live_db_auth_client):
    client, repo = live_db_auth_client

    # 1. Register new citizen
    reg = client.post(
        "/api/auth/register",
        json={
            "full_name": "Atlas Test Citizen",
            "mobile_number": "9876543210",
            "email": "atlas_citizen@example.com",
            "password": "AtlasStrongPassword@2026",
        },
    )
    assert reg.status_code == 201, reg.text
    reg_body = reg.json()
    assert reg_body["access_token"]
    assert reg_body["user"]["email"] == "atlas_citizen@example.com"

    # Verify stored password in Atlas is bcrypt-hashed, never plaintext
    stored = repo.get_user_by_email("atlas_citizen@example.com")
    assert stored is not None
    assert stored["password_hash"].startswith("$2")
    assert stored["password_hash"] != "AtlasStrongPassword@2026"

    # 2. Duplicate registration rejected with 409
    dup = client.post(
        "/api/auth/register",
        json={
            "full_name": "Atlas Test Citizen",
            "mobile_number": "9876543210",
            "email": "atlas_citizen@example.com",
            "password": "AtlasStrongPassword@2026",
        },
    )
    assert dup.status_code == 409

    # 3. Invalid login rejected cleanly
    bad_pw = client.post(
        "/api/auth/login",
        json={"email": "atlas_citizen@example.com", "password": "WrongPassword!"},
    )
    assert bad_pw.status_code == 401

    bad_email = client.post(
        "/api/auth/login",
        json={"email": "missing_user@example.com", "password": "AtlasStrongPassword@2026"},
    )
    assert bad_email.status_code == 401

    # 4. Valid login succeeds, records login history, and authenticates /me
    login = client.post(
        "/api/auth/login",
        json={"email": "atlas_citizen@example.com", "password": "AtlasStrongPassword@2026"},
    )
    assert login.status_code == 200
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["user"]["full_name"] == "Atlas Test Citizen"
    assert len(me.json()["login_history"]) == 1
