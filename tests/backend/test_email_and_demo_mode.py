from unittest.mock import MagicMock

import pytest

from app.core.exceptions import ValidationError
from app.core.image_utils import validate_image_bytes
from app.database.models import LocationInfo
from app.services.email_service import (
    build_complaint_email_message,
    dispatch_demo_complaint_email,
    sanitize_header_value,
    validate_email_address,
)
from tests.qa_helpers import make_image_bytes


def test_email_header_injection_and_html_escaping():
    assert "\r" not in sanitize_header_value("Hello\r\nBcc: attacker@evil.com")
    assert "\n" not in sanitize_header_value("Line1\nLine2")
    with pytest.raises(ValidationError):
        validate_email_address("victim@example.com\r\nBcc: evil@example.com")

    loc = LocationInfo(
        latitude=16.5062,
        longitude=80.6480,
        gps_accuracy=12.0,
        formatted_address="MG Road, Vijayawada <script>alert(1)</script>",
        city="Vijayawada",
        state="Andhra Pradesh",
    )
    img = validate_image_bytes(make_image_bytes("JPEG", size=(120, 90)))

    msg, rfc_id = build_complaint_email_message(
        reference_number="CIVICX-2026-000125",
        subject_line="Pothole repair\r\nBcc: hijack@evil.com",
        intended_authority_name="AP CDMA",
        intended_department="roads",
        intended_authority_email="grievance@cdma.ap.gov.in",
        recipient_email="demo-inbox@example.com",
        sender_email="civicx-service@example.com",
        category_name="Road Potholes",
        category_id="POT_01",
        formal_description="<img src=x onerror=alert(1)> Deep pothole observed.",
        public_safety_impact="Motorbike skidding risk",
        action_required="Patch damaged road surface",
        landmark="Near Benz Circle",
        location=loc,
        image_url="https://res.cloudinary.com/demo/image/upload/v1/pothole.jpg",
        attachment_bytes=img.content,
        attachment_mime_type=img.mime_type,
        attachment_ext=img.extension,
        is_demo=True,
    )
    assert msg["Subject"].startswith("[CIVICX-2026-000125]")
    assert "\r" not in msg["Subject"] and "\n" not in msg["Subject"]
    assert msg["To"] == "demo-inbox@example.com"
    assert rfc_id.startswith("<")

    html_part = msg.get_body(preferencelist=("html",)).get_content()
    assert "<script>alert(1)</script>" not in html_part
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html_part
    assert "DEMONSTRATION ONLY" in html_part.upper()
    assert "openstreetmap.org/?mlat=16.506200&amp;mlon=80.648000" in html_part or "openstreetmap.org/?mlat=16.506200" in html_part
    attachments = list(msg.iter_attachments())
    assert len(attachments) == 1
    assert attachments[0].get_filename() == "CIVICX-2026-000125.jpg"


def test_demo_dispatch_uses_citizen_gmail_blocks_central_smtp_and_demo_self_send(qa_settings, qa_repo):
    from app.core.security import encrypt_oauth_token
    from app.services.email_service import dispatch_citizen_gmail_complaint
    from app.services.gmail_service import GMAIL_READONLY_SCOPE, GMAIL_SEND_SCOPE

    settings = qa_settings.model_copy(
        update={
            "APP_MODE": "demo",
            "EMAIL_PROVIDER": "gmail_api",
            "EMAIL_DISPATCH_ENABLED": True,
            "DEMO_RECIPIENT_EMAIL": "rishu1974756@gmail.com",
            "DEMO_APPROVED_REPLY_SENDERS": "rishu1974756@gmail.com",
            "GMAIL_CLIENT_ID": "cid",
            "GMAIL_CLIENT_SECRET": "csecret",
            "GMAIL_REDIRECT_URI": "http://localhost:8000/api/auth/gmail/callback",
        }
    )
    loc = LocationInfo(
        latitude=16.5062,
        longitude=80.6480,
        formatted_address="Benz Circle, Vijayawada, Andhra Pradesh",
        city="Vijayawada",
        state="Andhra Pradesh",
    )

    # Centralized SMTP without per-user Gmail connection is rejected
    with pytest.raises(ValidationError):
        dispatch_demo_complaint_email(
            settings=settings,
            reference_number="CIVICX-2026-99",
            subject_line="Broken drain",
            intended_authority_name="AP CDMA",
            intended_department="drainage_sewerage",
            intended_authority_email="commissioner@ap.gov.in",
            category_name="Open Drain",
            category_id="DRN_1",
            formal_description="Open drain near street.",
            public_safety_impact="Pedestrian hazard",
            action_required="Cover drain",
            landmark="Main junction",
            location=loc,
        )

    u1 = qa_repo.create_user("citizen.sender@gmail.com", "pw", "Citizen Sender", "9876543210")
    qa_repo.upsert_gmail_connection(
        {
            "user_id": u1["id"],
            "gmail_email": "citizen.sender@gmail.com",
            "encrypted_access_token": encrypt_oauth_token("access-tok-1", settings),
            "encrypted_refresh_token": encrypt_oauth_token("refresh-tok-1", settings),
            "granted_scopes": [GMAIL_SEND_SCOPE, GMAIL_READONLY_SCOPE],
            "connection_status": "connected",
        }
    )

    # Attempt to divert recipient to an official government inbox in demo mode MUST raise ValidationError
    with pytest.raises(ValidationError):
        dispatch_citizen_gmail_complaint(
            settings=settings,
            repo=qa_repo,
            user_id=u1["id"],
            reference_number="CIVICX-2026-99",
            subject_line="Broken drain",
            intended_authority_name="AP CDMA",
            intended_department="drainage_sewerage",
            intended_authority_email="commissioner@ap.gov.in",
            category_name="Open Drain",
            category_id="DRN_1",
            formal_description="Open drain near street.",
            public_safety_impact="Pedestrian hazard",
            action_required="Cover drain",
            landmark="Main junction",
            location=loc,
            requested_recipient="commissioner@ap.gov.in",
            is_demo=True,
        )

    # Citizen connected Gmail matching DEMO_RECIPIENT_EMAIL MUST be rejected for realistic demo
    u_same = qa_repo.create_user("rishu1974756@gmail.com", "pw", "Authority Account", "9876543211")
    qa_repo.upsert_gmail_connection(
        {
            "user_id": u_same["id"],
            "gmail_email": "rishu1974756@gmail.com",
            "encrypted_access_token": encrypt_oauth_token("access-tok-same", settings),
            "encrypted_refresh_token": encrypt_oauth_token("refresh-tok-same", settings),
            "granted_scopes": [GMAIL_SEND_SCOPE, GMAIL_READONLY_SCOPE],
            "connection_status": "connected",
        }
    )
    with pytest.raises(ValidationError):
        dispatch_citizen_gmail_complaint(
            settings=settings,
            repo=qa_repo,
            user_id=u_same["id"],
            reference_number="CIVICX-2026-100",
            subject_line="Broken drain",
            intended_authority_name="AP CDMA",
            intended_department="drainage_sewerage",
            intended_authority_email="commissioner@ap.gov.in",
            category_name="Open Drain",
            category_id="DRN_1",
            formal_description="Open drain near street.",
            public_safety_impact="Pedestrian hazard",
            action_required="Cover drain",
            landmark="Main junction",
            location=loc,
            is_demo=True,
        )

    # Valid citizen Gmail sends strictly to DEMO_RECIPIENT_EMAIL via user's Gmail API token
    sent_payloads = []
    fake_gm = MagicMock()
    fake_gm.refresh_user_access_token.return_value = "valid-user-access-tok"

    def _capture_send(access_token, msg, **kwargs):
        sent_payloads.append((access_token, msg))
        return {"id": "gm-msg-1", "threadId": "gm-thread-1"}

    fake_gm.send_mime_message.side_effect = _capture_send
    gm_result = dispatch_demo_complaint_email(
        settings=settings,
        repo=qa_repo,
        user_id=u1["id"],
        reference_number="CIVICX-2026-101",
        subject_line="Garbage dump",
        intended_authority_name="Swachhata MoHUA",
        intended_department="garbage",
        intended_authority_email="commissioner@ap.gov.in",
        category_name="Garbage Dump",
        category_id="3",
        formal_description="Garbage pile at corner.",
        public_safety_impact="Odor and vector hazard",
        action_required="Clear waste pile",
        landmark="Market Gate",
        location=loc,
        gmail_service=fake_gm,
    )
    assert gm_result["delivered"] is True
    assert gm_result["channel"] == "gmail_api"
    assert gm_result["sender"] == "citizen.sender@gmail.com"
    assert gm_result["recipient"] == "rishu1974756@gmail.com"
    assert gm_result["gmail_thread_id"] == "gm-thread-1"
    assert len(sent_payloads) == 1
    assert "citizen.sender@gmail.com" in sent_payloads[0][1]["From"]
    assert sent_payloads[0][1]["To"] == "rishu1974756@gmail.com"
    assert "commissioner@ap.gov.in" not in (sent_payloads[0][1]["Cc"] or "")
    assert "commissioner@ap.gov.in" not in (sent_payloads[0][1]["Bcc"] or "")
