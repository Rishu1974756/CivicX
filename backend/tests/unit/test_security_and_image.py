import pytest

from app.core.exceptions import AuthenticationError, ValidationError, redact_secrets
from app.core.image_utils import validate_image_bytes
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    normalize_email,
    normalize_mobile_number,
    verify_password,
)
from backend_helpers import make_test_image_bytes


def test_password_hashing_and_72_byte_guard():
    pw = "StrongCitizen@2026"
    hashed = hash_password(pw)
    assert hashed != pw
    assert verify_password(pw, hashed) is True
    assert verify_password("WrongPass@2026", hashed) is False

    with pytest.raises(ValidationError):
        hash_password("short")
    with pytest.raises(ValidationError):
        hash_password("a" * 73)


def test_jwt_roundtrip_and_invalid_token(test_settings):
    token = create_access_token("user-123", "citizen@example.com", test_settings)
    claims = decode_access_token(token, test_settings)
    assert claims["sub"] == "user-123"
    assert claims["email"] == "citizen@example.com"

    with pytest.raises(AuthenticationError):
        decode_access_token("tampered.token.value", test_settings)


def test_email_and_indian_mobile_normalization():
    assert normalize_email("  Citizen@Example.COM ") == "citizen@example.com"
    with pytest.raises(ValidationError):
        normalize_email("not-an-email")

    assert normalize_mobile_number("+91 98765-43210") == "9876543210"
    assert normalize_mobile_number("09876543210") == "9876543210"
    with pytest.raises(ValidationError):
        normalize_mobile_number("12345")


def test_image_magic_byte_validation():
    jpeg_bytes = make_test_image_bytes("JPEG")
    validated = validate_image_bytes(jpeg_bytes)
    assert validated.mime_type == "image/jpeg"
    assert validated.extension == "jpg"
    assert len(validated.sha256) == 64

    png_bytes = make_test_image_bytes("PNG")
    validated_png = validate_image_bytes(png_bytes)
    assert validated_png.mime_type == "image/png"
    assert validated_png.extension == "png"

    with pytest.raises(ValidationError):
        validate_image_bytes(b"")
    with pytest.raises(ValidationError):
        validate_image_bytes(b"not really an image at all")
    with pytest.raises(ValidationError):
        validate_image_bytes(make_test_image_bytes("JPEG", size=(8, 8)))
    with pytest.raises(ValidationError):
        validate_image_bytes(jpeg_bytes, max_bytes=10)


def test_secret_redaction():
    raw = "POST http://api.swachh.city/sbm/v1/post-complaint?vendor_name=v&access_key=SUPERSECRET&mobileNumber=9876543210"
    masked = redact_secrets(raw)
    assert "SUPERSECRET" not in masked
    assert "***REDACTED***" in masked

    mongo = "mongodb+srv://user:MySecretPassword@cluster0.mongodb.net/db"
    masked_mongo = redact_secrets(mongo)
    assert "MySecretPassword" not in masked_mongo
