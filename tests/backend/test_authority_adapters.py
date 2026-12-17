from pathlib import Path
from unittest.mock import MagicMock

import pytest
import requests

from app.authority.adapters.swachhata.adapter import SwachhataAdapter
from app.authority.base_adapter import ConfigDrivenPortalHandoffAdapter
from app.authority.schemas import IntegrationMethod, SubmissionContext
from app.database.models import ComplaintStatus, LocationInfo


def _ctx(image_url="https://res.cloudinary.com/qa/issue.jpg", mobile="9876543210") -> SubmissionContext:
    return SubmissionContext(
        internal_complaint_id="OCR-20261211-QA01",
        category_id="10",
        category_name="Open Manholes or Drains",
        sector="drainage_sewerage",
        formal_description="Open manhole with displaced iron cover on public concrete surface.",
        public_safety_impact="Severe risk of falls to pedestrians and motorists.",
        action_required="Barricade opening and restore cover immediately.",
        landmark="Near Central Market",
        location=LocationInfo(
            latitude=16.501066,
            longitude=80.672676,
            gps_accuracy=12.0,
            formatted_address="MG Road, Vijayawada, 520010, Andhra Pradesh",
            city="Vijayawada",
            state="Andhra Pradesh",
        ),
        image_url=image_url,
        user_id="user-qa",
        full_name="QA Citizen",
        mobile_number=mobile,
        email="qa@example.com",
    )


def test_swachhata_20_categories_and_param_formatting(qa_settings):
    adapter = SwachhataAdapter()
    assert len(adapter.metadata.category_mappings) == 20
    params = adapter.build_post_complaint_params(_ctx(mobile="+91 98765-43210"), qa_settings)
    assert params["vendor_name"] == "qa_vendor"
    assert params["access_key"] == "qa_swachhata_access_key"
    assert params["mobileNumber"] == "9876543210"
    assert params["categoryId"] == 10
    assert params["deviceOs"] == "external"
    assert params["file"] == "https://res.cloudinary.com/qa/issue.jpg"
    assert "Open manhole with displaced iron cover" in params["complaintLandmark"]

    with pytest.raises(ValueError):
        adapter.build_post_complaint_params(_ctx(image_url=None), qa_settings)
    with pytest.raises(ValueError):
        adapter.build_post_complaint_params(_ctx(mobile="123"), qa_settings)


def test_swachhata_submission_success_422_500_and_missing_creds(qa_settings):
    mock_http = MagicMock()

    # 1. Success 201
    ok_resp = MagicMock(ok=True, status_code=201)
    ok_resp.json.return_value = {
        "httpCode": 201,
        "code": 2001,
        "message": "Complaint saved successfully",
        "complaint": {"generic_id": "W03000C28597596"},
    }
    mock_http.post.return_value = ok_resp
    adapter = SwachhataAdapter(http_client=mock_http)
    res = adapter.submit_complaint(_ctx(), qa_settings)
    assert res.success is True
    assert res.status == ComplaintStatus.SUBMITTED
    assert res.government_id == "W03000C28597596"

    # 2. Validation failure 422
    bad_resp = MagicMock(ok=False, status_code=422)
    bad_resp.json.return_value = {"message": "Invalid categoryId"}
    mock_http.post.return_value = bad_resp
    fail_res = adapter.submit_complaint(_ctx(), qa_settings)
    assert fail_res.success is False
    assert fail_res.status == ComplaintStatus.SUBMISSION_FAILED
    assert "422" in fail_res.message

    # 3. 500 Server Error retries once then fails cleanly
    err_resp = MagicMock(ok=False, status_code=500)
    err_resp.json.return_value = {"error": "Internal Server Error"}
    mock_http.post.reset_mock()
    mock_http.post.return_value = err_resp
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr("app.authority.adapters.swachhata.adapter.time.sleep", lambda *_: None)
        s500 = adapter.submit_complaint(_ctx(), qa_settings)
    assert s500.success is False
    assert mock_http.post.call_count == 2

    # 4. Missing credentials never fake success
    no_creds = qa_settings.model_copy(update={"SWACHHATA_VENDOR_NAME": ""})
    blocked = adapter.submit_complaint(_ctx(), no_creds)
    assert blocked.success is False
    assert blocked.status == ComplaintStatus.SUBMISSION_FAILED


@pytest.mark.parametrize(
    "sw_status,expected_status,expected_label",
    [
        (1, ComplaintStatus.SUBMITTED, "Open on Swachhata"),
        (3, ComplaintStatus.GOV_ASSIGNED, "Assigned to Engineer"),
        (4, ComplaintStatus.GOV_RESOLVED, "Resolved on Swachhata"),
        (6, ComplaintStatus.GOV_REJECTED, "Rejected on Swachhata"),
    ],
)
def test_swachhata_status_sync_mappings(qa_settings, sw_status, expected_status, expected_label):
    def fake_get(url, params=None, headers=None, timeout=None):
        r = MagicMock(ok=True)
        if params["status"] == sw_status:
            r.json.return_value = {
                "httpCode": 200,
                "complaints": [{"complaintGenericId": "W03000C28597596", "complaintId": 28597596, "status": sw_status}],
            }
        else:
            r.json.return_value = {"httpCode": 200, "complaints": []}
        return r

    mock_http = MagicMock()
    mock_http.get.side_effect = fake_get
    adapter = SwachhataAdapter(http_client=mock_http)
    outcome = adapter.fetch_status("W03000C28597596", {"id": "u1"}, qa_settings)
    assert outcome.status == expected_status
    assert outcome.government_status == expected_label


def test_swachhata_status_unavailable_on_network_error_or_not_found(qa_settings):
    mock_http = MagicMock()
    mock_http.get.side_effect = requests.ConnectionError("DNS error")
    adapter = SwachhataAdapter(http_client=mock_http)
    outcome = adapter.fetch_status("W03000C28597596", {"id": "u1"}, qa_settings)
    assert outcome.status == ComplaintStatus.GOV_STATUS_UNAVAILABLE


def test_portal_handoff_adapters_never_fake_api_submission(qa_settings):
    cfg = Path("backend/app/authority/adapters/ap_cdma/config.json")
    adapter = ConfigDrivenPortalHandoffAdapter(cfg)
    outcome = adapter.submit_complaint(_ctx(), qa_settings)
    assert outcome.success is True
    assert outcome.status == ComplaintStatus.AWAITING_CITIZEN_ACTION
    assert outcome.government_id is None
    assert outcome.submission_method == IntegrationMethod.OFFICIAL_PORTAL_HANDOFF
    assert outcome.portal_url == "https://cdma.ap.gov.in/"
    assert outcome.handoff_payload is not None

    sync = adapter.fetch_status("", {}, qa_settings)
    assert sync.supported is False
    assert sync.status == ComplaintStatus.GOV_STATUS_UNAVAILABLE
