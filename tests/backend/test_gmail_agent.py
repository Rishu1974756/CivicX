from datetime import datetime, timezone
import json
from types import SimpleNamespace
from unittest.mock import MagicMock

from app.agents.gmail_tracking_agent import run_gmail_tracking_cycle
from app.services.gmail_service import ParsedGmailMessage, extract_latest_reply_text
from tests.qa_helpers import InMemoryRepository


def _fake_groq(payload: dict):
    client = MagicMock()
    client.chat.completions.create.return_value = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(payload)))]
    )
    return client


def _seed_complaint(repo: InMemoryRepository, *, cid: str, ref: str, gov_id: str | None = None, internal_status: str = "awaiting_acknowledgement", status: str = "Submitted"):
    now = datetime.now(timezone.utc)
    doc = {
        "internal_complaint_id": cid,
        "reference_number": ref,
        "user_id": "user-1",
        "authority_id": "swachhata_mohua",
        "authority_name": "Swachhata MoHUA",
        "authority_portal_url": "https://swachhata.mohua.gov.in",
        "government_id": gov_id,
        "status": status,
        "internal_status": internal_status,
        "app_mode": "demo",
        "is_demo": True,
        "created_at": now,
        "updated_at": now,
    }
    repo.insert_complaint(doc)
    return doc


def test_extract_latest_reply_strips_quoted_chain():
    raw = (
        "Repair crew has started patching the road.\n\n"
        "On Tue, Dec 15, 2026 at 10:00 AM CivicX wrote:\n"
        "> [CIVICX-2026-0001] Old quoted message\n"
    )
    latest = extract_latest_reply_text(raw)
    assert "Repair crew has started" in latest
    assert "Old quoted message" not in latest


def test_gmail_agent_matching_classifications_dedup_and_anti_hallucination(qa_settings, qa_repo: InMemoryRepository):
    settings = qa_settings.model_copy(
        update={
            "APP_MODE": "demo",
            "DEMO_APPROVED_REPLY_SENDERS": "authority-demo@example.com",
        }
    )
    _seed_complaint(qa_repo, cid="OCR-20261216-AAAA1111", ref="CIVICX-20261216-AAAA1111")
    qa_repo.record_email_message(
        {
            "gmail_message_id": "outbound-1",
            "gmail_thread_id": "thread-1",
            "rfc_message_id": "<out-1@civicx.local>",
            "complaint_id": "OCR-20261216-AAAA1111",
            "user_id": "user-1",
            "direction": "outbound",
            "created_at": datetime.now(timezone.utc),
        }
    )
    qa_repo.upsert_email_thread(
        {
            "thread_id": "thread-1",
            "complaint_id": "OCR-20261216-AAAA1111",
            "reference_number": "CIVICX-20261216-AAAA1111",
            "user_id": "user-1",
        }
    )

    # 1. Work progress WITH hallucinated %, ticket ID, and ETA not in source text -> anti-hallucination strips them!
    msg1 = ParsedGmailMessage(
        gmail_message_id="in-msg-1",
        gmail_thread_id="thread-1",
        rfc_message_id="<in-1@example.com>",
        in_reply_to="<out-1@civicx.local>",
        sender="Demo Officer <authority-demo@example.com>",
        recipient="service@civicx.local",
        subject="Re: [CIVICX-20261216-AAAA1111] Work started on road",
        body_text="Inspection completed and repair work has started on site.",
        latest_reply_text="Inspection completed and repair work has started on site.",
        authentication_results="spf=pass dkim=pass dmarc=pass",
    )
    fake_groq_hallucinating = _fake_groq(
        {
            "civicx_reference": "CIVICX-20261216-AAAA1111",
            "official_complaint_id": "FAKE-INVENTED-999",
            "email_type": "work_started",
            "proposed_status": "in_progress",
            "work_completion_percentage": 80,
            "summary": "Inspection completed and repair work has started.",
            "evidence_quotes": ["repair work has started", "not in email"],
            "expected_completion_date": "2026-12-31",
            "requires_manual_review": False,
        }
    )
    res1 = run_gmail_tracking_cycle(
        settings=settings,
        repo=qa_repo,
        groq_client=fake_groq_hallucinating,
        injected_messages=[msg1],
        trigger="pytest",
    )
    assert res1["updates_applied"] == 1
    comp = qa_repo.get_complaint_by_internal_id("OCR-20261216-AAAA1111", "user-1")
    assert comp is not None
    assert comp["status"] == "Government Assigned"
    assert comp["internal_status"] == "in_progress"
    # Anti-hallucination stripped fabricated percentage, ETA, and invented official ID:
    assert comp.get("work_completion_percentage") is None
    assert comp.get("expected_completion_date") is None
    assert comp.get("government_id") is None

    # 2. Duplicate message ignored cleanly
    res_dup = run_gmail_tracking_cycle(
        settings=settings,
        repo=qa_repo,
        groq_client=fake_groq_hallucinating,
        injected_messages=[msg1],
        trigger="pytest_dup",
    )
    assert res_dup["duplicates_skipped"] == 1
    assert res_dup["updates_applied"] == 0

    # 3. Explicit percentage & ETA present in email ARE extracted and stored
    msg2 = ParsedGmailMessage(
        gmail_message_id="in-msg-2",
        gmail_thread_id="thread-1",
        rfc_message_id="<in-2@example.com>",
        sender="authority-demo@example.com",
        recipient="service@civicx.local",
        subject="Re: [CIVICX-20261216-AAAA1111] Progress 65% completed",
        body_text="Ticket SWC-445566: 65% of surfacing complete. Expected completion 2026-12-25.",
        latest_reply_text="Ticket SWC-445566: 65% of surfacing complete. Expected completion 2026-12-25.",
        authentication_results="spf=pass dkim=pass",
    )
    fake_groq_explicit = _fake_groq(
        {
            "civicx_reference": "CIVICX-20261216-AAAA1111",
            "official_complaint_id": "SWC-445566",
            "email_type": "work_progress",
            "proposed_status": "in_progress",
            "work_completion_percentage": 65,
            "summary": "Surfacing work at 65% completion.",
            "evidence_quotes": ["65% of surfacing complete."],
            "expected_completion_date": "2026-12-25",
            "requires_manual_review": False,
        }
    )
    res2 = run_gmail_tracking_cycle(
        settings=settings,
        repo=qa_repo,
        groq_client=fake_groq_explicit,
        injected_messages=[msg2],
        trigger="pytest",
    )
    assert res2["updates_applied"] == 1
    comp2 = qa_repo.get_complaint_by_internal_id("OCR-20261216-AAAA1111", "user-1")
    assert comp2["work_completion_percentage"] == 65
    assert comp2["expected_completion_date"] == "2026-12-25"
    assert comp2["government_id"] == "SWC-445566"

    # 4. Authority-reported resolution -> Out-of-order older automatic_acknowledgement CANNOT downgrade resolution!
    msg_res = ParsedGmailMessage(
        gmail_message_id="in-msg-3",
        gmail_thread_id="thread-1",
        sender="authority-demo@example.com",
        subject="Re: Ticket SWC-445566 Resolved",
        body_text="Issue under SWC-445566 has been resolved and closed by engineering team.",
        latest_reply_text="Issue under SWC-445566 has been resolved and closed by engineering team.",
        authentication_results="spf=pass dkim=pass",
    )
    res3 = run_gmail_tracking_cycle(
        settings=settings,
        repo=qa_repo,
        groq_client=_fake_groq(
            {
                "civicx_reference": None,
                "official_complaint_id": "SWC-445566",
                "email_type": "authority_reported_resolution",
                "proposed_status": "authority_reports_resolution",
                "work_completion_percentage": None,
                "summary": "Engineering team reports issue resolved.",
                "evidence_quotes": ["resolved and closed"],
                "expected_completion_date": None,
                "requires_manual_review": False,
            }
        ),
        injected_messages=[msg_res],
        trigger="pytest",
    )
    assert res3["updates_applied"] == 1
    assert qa_repo.get_complaint_by_internal_id("OCR-20261216-AAAA1111", "user-1")["status"] == "Government Resolved"

    # Out-of-order late acknowledgement (matched by RFC reply header without CIVICX ref in text) must NOT downgrade
    msg_late_ack = ParsedGmailMessage(
        gmail_message_id="in-msg-4",
        gmail_thread_id="",
        in_reply_to="<out-1@civicx.local>",
        sender="authority-demo@example.com",
        subject="Auto-Ack",
        body_text="We received your grievance.",
        latest_reply_text="We received your grievance.",
        authentication_results="spf=pass dkim=pass",
    )
    run_gmail_tracking_cycle(
        settings=settings,
        repo=qa_repo,
        groq_client=_fake_groq(
            {
                "civicx_reference": None,
                "official_complaint_id": None,
                "email_type": "automatic_acknowledgement",
                "proposed_status": "acknowledged",
                "work_completion_percentage": None,
                "summary": "Automatic acknowledgement received.",
                "evidence_quotes": ["We received your grievance."],
                "expected_completion_date": None,
                "requires_manual_review": False,
            }
        ),
        injected_messages=[msg_late_ack],
        trigger="pytest_out_of_order",
    )
    comp_final = qa_repo.get_complaint_by_internal_id("OCR-20261216-AAAA1111", "user-1")
    assert comp_final["status"] == "Government Resolved"
    assert comp_final["internal_status"] == "authority_reports_resolution"


def test_gmail_agent_multi_complaint_ambiguity_and_unrelated_emails(qa_settings, qa_repo: InMemoryRepository):
    settings = qa_settings.model_copy(
        update={
            "APP_MODE": "demo",
            "DEMO_APPROVED_REPLY_SENDERS": "authority-demo@example.com",
        }
    )
    _seed_complaint(qa_repo, cid="OCR-20261216-ONE11111", ref="CIVICX-20261216-ONE11111")
    _seed_complaint(qa_repo, cid="OCR-20261216-TWO22222", ref="CIVICX-20261216-TWO22222")

    # Multiple CivicX references -> MUST queue for review, NOT auto-update either complaint!
    msg_multi = ParsedGmailMessage(
        gmail_message_id="multi-1",
        sender="authority-demo@example.com",
        subject="Batch update CIVICX-20261216-ONE11111 and CIVICX-20261216-TWO22222",
        body_text="Both CIVICX-20261216-ONE11111 and CIVICX-20261216-TWO22222 forwarded.",
        latest_reply_text="Both CIVICX-20261216-ONE11111 and CIVICX-20261216-TWO22222 forwarded.",
    )
    # Unrelated newsletter ignored by deterministic filter without calling Groq
    msg_unrelated = ParsedGmailMessage(
        gmail_message_id="unrel-1",
        sender="newsletter@example.com",
        subject="Weekly Civic Digest",
        body_text="Read top city news today.",
        latest_reply_text="Read top city news today.",
    )
    fake_groq = _fake_groq({"email_type": "department_assignment"})
    res = run_gmail_tracking_cycle(
        settings=settings,
        repo=qa_repo,
        groq_client=fake_groq,
        injected_messages=[msg_multi, msg_unrelated],
        trigger="pytest_ambig",
    )
    assert res["relevant_count"] == 1
    assert res["queued_for_review"] == 1
    assert res["updates_applied"] == 0
    assert fake_groq.chat.completions.create.call_count == 0
    assert qa_repo.get_complaint_by_internal_id("OCR-20261216-ONE11111", "user-1")["internal_status"] == "awaiting_acknowledgement"


def test_gmail_agent_handles_revoked_token_gracefully(qa_settings, qa_repo: InMemoryRepository):
    from app.core.security import encrypt_oauth_token

    settings = qa_settings.model_copy(
        update={
            "APP_MODE": "demo",
            "GMAIL_CLIENT_ID": "cid",
            "GMAIL_CLIENT_SECRET": "csecret",
            "GMAIL_REDIRECT_URI": "http://localhost:8000/api/auth/gmail/callback",
        }
    )
    _seed_complaint(qa_repo, cid="OCR-20261216-REV11111", ref="CIVICX-20261216-REV11111")
    qa_repo.upsert_gmail_connection(
        {
            "user_id": "user-1",
            "gmail_email": "revoked.user@gmail.com",
            "encrypted_access_token": encrypt_oauth_token("expired-acc", settings),
            "encrypted_refresh_token": encrypt_oauth_token("revoked-refresh-secret-token", settings),
            "granted_scopes": ["https://www.googleapis.com/auth/gmail.send", "https://www.googleapis.com/auth/gmail.readonly"],
            "connection_status": "connected",
        }
    )
    broken_gm = MagicMock()
    broken_gm.refresh_user_access_token.side_effect = RuntimeError("invalid_grant: Token has been expired or revoked: revoked-refresh-secret-token")

    res = run_gmail_tracking_cycle(
        settings=settings,
        repo=qa_repo,
        gmail_service=broken_gm,
        trigger="pytest_revoked",
    )
    assert res["status"] == "completed_with_warnings"
    assert len(res["errors"]) == 1
    assert "revoked-refresh-secret-token" not in res["errors"][0]
