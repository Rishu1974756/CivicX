import hashlib
from unittest.mock import MagicMock

import pytest
import requests

from app.core.exceptions import ConfigurationError, ExternalServiceError, ValidationError
from app.core.image_utils import validate_image_bytes
from app.services.cloudinary_service import upload_complaint_image
from tests.qa_helpers import make_image_bytes


def test_image_validation_formats_and_spoof_rejection():
    for fmt, mime, ext in [("JPEG", "image/jpeg", "jpg"), ("PNG", "image/png", "png"), ("WEBP", "image/webp", "webp")]:
        v = validate_image_bytes(make_image_bytes(fmt))
        assert v.mime_type == mime
        assert v.extension == ext

    with pytest.raises(ValidationError):
        validate_image_bytes(b"<html><script>alert(1)</script></html>")
    with pytest.raises(ValidationError):
        validate_image_bytes(make_image_bytes("GIF"))
    with pytest.raises(ValidationError):
        validate_image_bytes(make_image_bytes("JPEG", size=(10, 10)))


def test_cloudinary_signature_retry_and_missing_creds(qa_settings):
    img = validate_image_bytes(make_image_bytes("PNG"))

    # Missing config fails with ConfigurationError
    no_cfg = qa_settings.model_copy(update={"CLOUDINARY_CLOUD_NAME": ""})
    with pytest.raises(ConfigurationError):
        upload_complaint_image(img, "user1", no_cfg)

    # 502 retry then success
    captured = {}
    calls = {"n": 0}

    def fake_post(url, data=None, files=None, timeout=None):
        calls["n"] += 1
        captured["url"] = url
        captured["data"] = data
        captured["files"] = files
        if calls["n"] == 1:
            r = MagicMock(ok=False, status_code=502)
            r.json.return_value = {}
            return r
        r = MagicMock(ok=True, status_code=200)
        r.json.return_value = {"secure_url": "https://res.cloudinary.com/qa-cloud/image/upload/v1/ok.png"}
        return r

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr("app.services.cloudinary_service.time.sleep", lambda *_: None)
        url = upload_complaint_image(img, "user-123!", qa_settings, http_post=fake_post)

    assert calls["n"] == 2
    assert url.endswith("/ok.png")
    expected_sig = hashlib.sha1(
        f"public_id={captured['data']['public_id']}&timestamp={captured['data']['timestamp']}{qa_settings.CLOUDINARY_API_SECRET}".encode("utf-8")
    ).hexdigest()
    assert captured["data"]["signature"] == expected_sig
    assert captured["files"]["file"][2] == "image/png"

    # Network timeout raises ExternalServiceError
    def timeout_post(*args, **kwargs):
        raise requests.Timeout("Upload timed out")

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr("app.services.cloudinary_service.time.sleep", lambda *_: None)
        with pytest.raises(ExternalServiceError):
            upload_complaint_image(img, "user1", qa_settings, http_post=timeout_post)
