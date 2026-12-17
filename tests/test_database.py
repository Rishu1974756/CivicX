from datetime import datetime, timezone
from unittest.mock import MagicMock
import uuid

import pytest
from pymongo.errors import OperationFailure, ServerSelectionTimeoutError

from app.core.config import get_settings
from app.core.exceptions import ConfigurationError, ConflictError, ExternalServiceError
from app.database.mongodb import MongoRepository


@pytest.fixture
def isolated_atlas_repo():
    """Provide a MongoRepository pointed at an isolated test database, never production."""
    base = get_settings()
    if not base.MONGODB_URI.strip():
        pytest.skip("MONGODB_URI is not set in .env")
    test_db_name = f"one_click_report_test_{uuid.uuid4().hex[:8]}"
    test_settings = base.model_copy(update={"MONGODB_DB_NAME": test_db_name})
    repo = MongoRepository(test_settings)
    try:
        yield repo
    finally:
        try:
            repo._get_client().drop_database(test_db_name)
        except Exception:
            pass


def test_real_atlas_connectivity_ping_and_rw_probe(isolated_atlas_repo: MongoRepository):
    ok, err = isolated_atlas_repo.ping()
    assert ok is True
    assert err is None

    report = isolated_atlas_repo.health_check(include_rw_test=True)
    assert report["connected"] is True
    assert report["server_reachable"] is True
    assert report["auth_succeeded"] is True
    assert report["database_accessible"] is True
    assert report["collections_accessible"] is True
    assert report["indexes_ready"] is True
    assert report["read_write_verified"] is True
    assert report["error"] is None


def test_ensure_indexes_succeeds_with_legacy_null_internal_ids(isolated_atlas_repo: MongoRepository):
    # Simulate 2 legacy Streamlit complaints lacking internal_complaint_id
    col = isolated_atlas_repo.db["complaints"]
    col.insert_many(
        [
            {"user_id": "legacy-u1", "category_id": 10, "status": "Open", "created_at": datetime.now(timezone.utc)},
            {"user_id": "legacy-u1", "category_id": 3, "status": "Open", "created_at": datetime.now(timezone.utc)},
        ]
    )

    isolated_atlas_repo.ensure_indexes()
    indexes = col.index_information()
    assert "complaints_internal_id_unique_idx" in indexes


def test_database_failure_error_messages_never_hide_type_or_leak_secrets(qa_settings):
    # Missing URI
    empty_settings = qa_settings.model_copy(update={"MONGODB_URI": ""})
    empty_repo = MongoRepository(empty_settings)
    ok, err = empty_repo.ping()
    assert ok is False
    assert "MONGODB_URI" in (err or "")

    # Auth failure (code 8000)
    auth_client = MagicMock()
    auth_err = OperationFailure("bad auth : mongodb+srv://u:TopSecretPass@host", code=8000)
    auth_client.__getitem__.return_value.__getitem__.return_value.find_one.side_effect = auth_err
    auth_repo = MongoRepository(qa_settings, client=auth_client)
    with pytest.raises(ExternalServiceError) as exc_auth:
        auth_repo.get_user_by_email("citizen@example.com")
    assert "authentication failed" in exc_auth.value.message.lower()
    assert "TopSecretPass" not in exc_auth.value.message

    # Server selection timeout
    timeout_client = MagicMock()
    timeout_client.__getitem__.return_value.__getitem__.return_value.find_one.side_effect = (
        ServerSelectionTimeoutError("connection timed out")
    )
    timeout_repo = MongoRepository(qa_settings, client=timeout_client)
    with pytest.raises(ExternalServiceError) as exc_to:
        timeout_repo.get_user_by_email("citizen@example.com")
    assert exc_to.value.status_code == 503
    assert "unable to reach mongodb" in exc_to.value.message.lower()


def test_real_atlas_local_and_google_user_storage_and_partial_index(isolated_atlas_repo: MongoRepository):
    u1 = isolated_atlas_repo.create_user(
        email="local1@example.com",
        password_hash="hashed_pw_1",
        full_name="Local One",
        mobile_number="9876543210",
    )
    u2 = isolated_atlas_repo.create_user(
        email="local2@example.com",
        password_hash="hashed_pw_2",
        full_name="Local Two",
        mobile_number="9876543211",
    )
    assert u1["auth_provider"] == "local"
    assert u1["mobile"] == "9876543210"
    assert u2["google_id"] is None

    indexes = isolated_atlas_repo.db["users"].index_information()
    assert "users_email_unique_idx" in indexes
    assert "users_google_id_unique_idx" in indexes

    g_user = isolated_atlas_repo.create_google_user(
        google_id="sub-atlas-test-001",
        email="googleatlas@example.com",
        full_name="Google Atlas Citizen",
        profile_picture="https://example.com/avatar.png",
        email_verified=True,
    )
    assert g_user["auth_provider"] == "google"
    assert g_user["mobile"] is None
    assert "password_hash" not in g_user

    fetched = isolated_atlas_repo.get_user_by_google_id("sub-atlas-test-001")
    assert fetched is not None
    assert fetched["id"] == g_user["id"]

    with pytest.raises(ConflictError):
        isolated_atlas_repo.create_google_user(
            google_id="sub-atlas-test-001",
            email="different_email@example.com",
            full_name="Duplicate Google Sub",
        )


def test_real_atlas_migrations_populate_all_15_collections_and_preserve_legacy_data(isolated_atlas_repo: MongoRepository):
    # Insert legacy records before running migrations
    legacy_user_res = isolated_atlas_repo.db["users"].insert_one(
        {
            "email": "legacy_atlas@example.com",
            "password_hash": "legacy_hash",
            "full_name": "Legacy Citizen",
            "mobile_number": "9876543210",
            "created_at": datetime.now(timezone.utc),
        }
    )
    isolated_atlas_repo.db["complaints"].insert_one(
        {
            "user_id": str(legacy_user_res.inserted_id),
            "category_id": 10,
            "status": "Open",
            "latitude": 16.5062,
            "longitude": 80.648,
            "address": "Vijayawada",
            "created_at": datetime.now(timezone.utc),
        }
    )

    first_run = isolated_atlas_repo.run_migrations()
    assert len(first_run["executed"]) == 4

    # Verify legacy records preserved & non-destructively enriched
    migrated_user = isolated_atlas_repo.db["users"].find_one({"_id": legacy_user_res.inserted_id})
    assert migrated_user["full_name"] == "Legacy Citizen"
    assert migrated_user["profile_completed"] is True
    assert migrated_user["is_active"] is True
    assert migrated_user["auth_providers"] == ["local"]
    assert migrated_user["password_hash"] == "legacy_hash"

    # Link Google atomically on real Atlas while preserving _id and password_hash
    linked = isolated_atlas_repo.link_google_account(
        user_id=str(legacy_user_res.inserted_id),
        google_id="atlas-google-sub-1",
        profile_picture="https://lh3.googleusercontent.com/a/atlas",
        email_verified=True,
    )
    assert linked["id"] == str(legacy_user_res.inserted_id)
    assert linked["auth_providers"] == ["local", "google"]
    assert linked["google_id"] == "atlas-google-sub-1"
    raw_after = isolated_atlas_repo.db["users"].find_one({"_id": legacy_user_res.inserted_id})
    assert raw_after["password_hash"] == "legacy_hash"
    assert raw_after["full_name"] == "Legacy Citizen"

    migrated_comp = isolated_atlas_repo.db["complaints"].find_one({"user_id": str(legacy_user_res.inserted_id)})
    assert migrated_comp["reference_number"].startswith("CIVICX-LEGACY-")
    assert migrated_comp["location"]["geo"]["type"] == "Point"

    # Verify seed collections and indexes
    assert isolated_atlas_repo.db["states"].count_documents({}) == 36
    assert isolated_atlas_repo.db["sectors"].count_documents({}) >= 9
    assert isolated_atlas_repo.db["integrations"].count_documents({}) >= 4
    assert "complaints_geo_2dsphere_idx" in isolated_atlas_repo.db["complaints"].index_information()
    assert "submissions_idempotency_unique_idx" in isolated_atlas_repo.db["submissions"].index_information()

    # Second run is completely idempotent
    second_run = isolated_atlas_repo.run_migrations()
    assert second_run["executed"] == []
