from datetime import datetime, timezone
from unittest.mock import MagicMock

from pymongo.errors import PyMongoError

from app.database.mongodb import MongoRepository


def test_mongo_repository_ping_handles_auth_failure_safely(test_settings):
    mock_client = MagicMock()
    mock_client.admin.command.side_effect = PyMongoError("bad auth : mongodb+srv://user:Secret123@cluster")

    repo = MongoRepository(settings=test_settings, client=mock_client)
    ok, err = repo.ping()
    assert ok is False
    assert err is not None
    assert "Secret123" not in err


def test_mongo_repository_insert_complaint_preserves_image_and_tracking_fields(test_settings):
    mock_collection = MagicMock()
    mock_collection.insert_one.return_value = MagicMock(inserted_id="507f1f77bcf86cd799439011")

    mock_db = MagicMock()
    mock_db.__getitem__.return_value = mock_collection

    mock_client = MagicMock()
    mock_client.__getitem__.return_value = mock_db

    repo = MongoRepository(settings=test_settings, client=mock_client)
    repo._indexes_ready = True

    record = {
        "internal_complaint_id": "OCR-20261211-TEST0001",
        "user_id": "user-1",
        "government_id": "W03000C28597596",
        "authority_id": "swachhata_mohua",
        "authority_name": "Swachhata (MoHUA)",
        "sector": "drainage_sewerage",
        "category_id": "10",
        "category_name": "Open Manholes or Drains",
        "submission_method": "official_api",
        "submission_result": {"success": True, "message": "Submitted"},
        "status": "Submitted",
        "image_url": "https://res.cloudinary.com/demo/image/upload/v1/manhole.jpg",
        "image_hash": "hash123",
        "image_evidence_status": "SAVED",
        "latitude": 16.5,
        "longitude": 80.6,
        "address": "Patamata, Vijayawada",
        "severity": "CRITICAL",
        "confidence": 0.98,
        "formal_description": "Open manhole.",
        "public_safety_impact": "Fall risk.",
        "action_required": "Restore cover.",
        "rag_sources": [{"authority_id": "swachhata_mohua", "source_name": "Integrate_With_Swachhata_App_V2.2.pdf"}],
        "created_at": datetime.now(timezone.utc),
        "updated_at": datetime.now(timezone.utc),
    }

    saved = repo.insert_complaint(record)
    inserted_doc = mock_collection.insert_one.call_args.args[0]
    assert inserted_doc["image_url"] == "https://res.cloudinary.com/demo/image/upload/v1/manhole.jpg"
    assert inserted_doc["image_hash"] == "hash123"
    assert inserted_doc["government_id"] == "W03000C28597596"
    assert inserted_doc["rag_sources"][0]["source_name"] == "Integrate_With_Swachhata_App_V2.2.pdf"
    assert saved["id"] == "507f1f77bcf86cd799439011"
