from pathlib import Path

import chromadb
import pytest

from app.core.config import Settings
from app.rag.knowledge_base import ChromaKnowledgeBase, seed_knowledge_base
from app.rag.retriever import AuthorityRagRetriever
from tests.qa_helpers import (
    ROOT_DIR,
    DeterministicEmbeddings,
    InMemoryRepository,
    create_qa_client,
)


@pytest.fixture
def qa_settings(tmp_path: Path) -> Settings:
    return Settings(
        APP_ENV="test",
        JWT_SECRET_KEY="qa-test-jwt-secret-key-with-at-least-32-chars",
        GEMINI_API_KEY="qa-fake-gemini-key",
        GROQ_API_KEY="qa-fake-groq-key",
        MONGODB_URI="mongodb+srv://qauser:QASecretPassword@cluster0.example.mongodb.net/db",
        CLOUDINARY_CLOUD_NAME="qa-cloud",
        CLOUDINARY_API_KEY="qa-cloud-key",
        CLOUDINARY_API_SECRET="qa-cloud-secret",
        SWACHHATA_VENDOR_NAME="qa_vendor",
        SWACHHATA_ACCESS_KEY="qa_swachhata_access_key",
        GOOGLE_CLIENT_ID="",
        GOOGLE_CLIENT_SECRET="",
        GOOGLE_REDIRECT_URI="",
        DEMO_RECIPIENT_EMAIL="",
        DEMO_APPROVED_REPLY_SENDERS="",
        EMAIL_DISPATCH_ENABLED=False,
        SMTP_HOST="",
        SMTP_USERNAME="",
        SMTP_PASSWORD="",
        SMTP_FROM_EMAIL="",
        GMAIL_CLIENT_ID="",
        GMAIL_CLIENT_SECRET="",
        GMAIL_REDIRECT_URI="http://localhost:8000/api/auth/gmail/callback",
        GMAIL_TOKEN_ENCRYPTION_KEY="qa-test-gmail-encryption-key-material",
        GMAIL_REFRESH_TOKEN="",
        GMAIL_MONITORING_ENABLED=False,
        KNOWLEDGE_DIR=str(ROOT_DIR / "data" / "knowledge"),
        CHROMA_PERSIST_DIR=str(tmp_path / "qa_chroma_store"),
    )


@pytest.fixture
def qa_repo() -> InMemoryRepository:
    return InMemoryRepository()


@pytest.fixture
def qa_rag(qa_settings: Settings) -> AuthorityRagRetriever:
    client = chromadb.EphemeralClient()
    kb = ChromaKnowledgeBase(
        persist_directory=qa_settings.CHROMA_PERSIST_DIR,
        embedding_function=DeterministicEmbeddings(),
        collection_name=f"qa_rag_{id(client)}",
        client=client,
    )
    seed_knowledge_base(kb, qa_settings)
    return AuthorityRagRetriever(settings=qa_settings, knowledge_base=kb, auto_seed=False)


@pytest.fixture
def qa_client(qa_settings: Settings, qa_repo: InMemoryRepository, qa_rag: AuthorityRagRetriever):
    with create_qa_client(qa_settings, qa_repo, qa_rag) as client:
        yield client
