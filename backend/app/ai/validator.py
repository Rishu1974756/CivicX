from typing import Any, Dict

from app.ai.taxonomy import CANONICAL_ISSUES, CANONICAL_SECTORS
from app.core.exceptions import ValidationError


VALID_SEVERITIES = {"LOW", "MEDIUM", "HIGH", "CRITICAL"}


def validate_prepared_complaint(
    complaint: Dict[str, Any],
    original_vision_data: Dict[str, Any],
    latitude: float,
    longitude: float,
    gps_accuracy: float | None,
    address: str,
) -> Dict[str, Any]:
    """
    Validate generated complaint integrity before saving draft or allowing submission.
    Fixes legacy None-comparison bug on optional gps_accuracy.
    """
    errors: list[str] = []

    required_fields = [
        "issue_type",
        "sector",
        "category_id",
        "category_name",
        "severity",
        "latitude",
        "longitude",
        "address",
        "formal_description",
        "public_safety_impact",
        "action_required",
        "confidence",
    ]
    missing = [f for f in required_fields if f not in complaint]
    if missing:
        raise ValidationError(f"Complaint validation failed: missing {', '.join(missing)}")

    if complaint["issue_type"] not in CANONICAL_ISSUES:
        errors.append("Unknown canonical issue_type.")
    if complaint["sector"] not in CANONICAL_SECTORS:
        errors.append("Unknown canonical sector.")

    if complaint["issue_type"] != original_vision_data.get("issue_type"):
        errors.append("Issue type mismatch with vision analysis.")
    if complaint["severity"] != original_vision_data.get("severity"):
        errors.append("Severity mismatch with vision analysis.")
    if complaint["severity"] not in VALID_SEVERITIES:
        errors.append(f"Invalid severity: {complaint['severity']}")

    if abs(float(complaint["latitude"]) - float(latitude)) > 1e-7:
        errors.append("Latitude mismatch with verified GPS.")
    if abs(float(complaint["longitude"]) - float(longitude)) > 1e-7:
        errors.append("Longitude mismatch with verified GPS.")

    if not (-90.0 <= float(complaint["latitude"]) <= 90.0):
        errors.append("Latitude out of valid range.")
    if not (-180.0 <= float(complaint["longitude"]) <= 180.0):
        errors.append("Longitude out of valid range.")

    actual_accuracy = complaint.get("gps_accuracy")
    if actual_accuracy != gps_accuracy:
        errors.append("GPS accuracy mismatch with verified GPS.")
    if actual_accuracy is not None and float(actual_accuracy) < 0:
        errors.append("GPS accuracy cannot be negative.")

    if str(complaint.get("address", "")).strip() != str(address).strip():
        errors.append("Address mismatch with verified reverse geocode.")
    if not str(complaint.get("address", "")).strip():
        errors.append("Address cannot be empty.")

    comp_conf = complaint.get("confidence")
    orig_conf = original_vision_data.get("confidence")
    if comp_conf is None or orig_conf is None:
        if comp_conf != orig_conf:
            errors.append("Confidence mismatch with vision analysis.")
    else:
        if abs(float(comp_conf) - float(orig_conf)) > 1e-6:
            errors.append("Confidence mismatch with vision analysis.")
        if not (0.0 <= float(comp_conf) <= 1.0):
            errors.append("Confidence must be between 0 and 1.")

    for field in ("category_id", "category_name", "formal_description", "public_safety_impact", "action_required"):
        val = complaint.get(field)
        if not isinstance(val, str) or not val.strip():
            errors.append(f"{field} must be a non-empty string.")

    if errors:
        raise ValidationError("Complaint validation failed: " + "; ".join(errors))

    return {
        "valid": True,
        "message": "Complaint passed all validation checks.",
        "complaint": complaint,
    }
