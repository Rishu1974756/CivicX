import json
import logging
import threading
import time
from typing import Any, Dict, Optional, Tuple

from app.ai.taxonomy import CANONICAL_ISSUES, CANONICAL_SECTORS, get_taxonomy_for_prompt
from app.core.config import Settings
from app.core.exceptions import ConfigurationError, ExternalServiceError, ValidationError
from app.core.image_utils import ValidatedImage


logger = logging.getLogger(__name__)

VALID_SEVERITIES = {"LOW", "MEDIUM", "HIGH", "CRITICAL"}
MAX_RETRIES = 3

_CLIENT_LOCK = threading.Lock()
_GEMINI_CLIENTS: Dict[Tuple[str, int], Any] = {}

_VISION_CACHE_LOCK = threading.Lock()
_VISION_CACHE: Dict[Tuple[str, str, bool], Dict[str, Any]] = {}
_MAX_VISION_CACHE = 128


def _get_cached_gemini_client(api_key: str, timeout_ms: int) -> Any:
    """Reuse initialized Gemini SDK client and underlying HTTP connection pool across requests."""
    key = (api_key, timeout_ms)
    with _CLIENT_LOCK:
        client = _GEMINI_CLIENTS.get(key)
        if client is None:
            from google import genai
            from google.genai import types

            client = genai.Client(
                api_key=api_key,
                http_options=types.HttpOptions(timeout=timeout_ms),
            )
            if len(_GEMINI_CLIENTS) >= 4:
                _GEMINI_CLIENTS.clear()
            _GEMINI_CLIENTS[key] = client
        return client


def clear_vision_cache() -> None:
    """Clear in-memory vision cache cleanly between isolated tests or admin maintenance."""
    with _VISION_CACHE_LOCK:
        _VISION_CACHE.clear()


def _build_vision_prompt(fast_mode: bool) -> str:
    if fast_mode:
        compact_taxonomy = "; ".join(f"{item.id}({item.sector})" for item in CANONICAL_ISSUES.values())
        return (
            "Indian civic issue classifier. Inspect image, pick ONE exact issue_type & matching sector from: "
            f"[{compact_taxonomy}]. "
            "Rules: set is_civic_issue=false if not a public infrastructure/sanitation/utility/environment hazard; "
            "describe only visible evidence; never identify faces/plates. "
            'Return JSON only: {"is_civic_issue":bool,"issue_type":"str","sector":"str",'
            '"severity":"LOW|MEDIUM|HIGH|CRITICAL","confidence":float,'
            '"description":"1 concise sentence","safety_concern":"brief visible risk",'
            '"visual_evidence":["1-3 short items"],"needs_more_info":false,"additional_info_prompt":null}'
        )

    taxonomy_json = json.dumps(get_taxonomy_for_prompt(), indent=2)
    return f"""
You are an automated civic infrastructure detection system for Indian cities and towns.

Inspect the provided image carefully and identify the PRIMARY visible civic problem.

You MUST classify the problem into EXACTLY ONE entry from this canonical issue taxonomy:
{taxonomy_json}

STRICT RULES:
1. First verify whether the photograph actually depicts a recognizable public civic infrastructure, sanitation, utility, road, or environmental problem (set "is_civic_issue": true or false).
2. If "is_civic_issue" is true, select exactly ONE issue_type from the taxonomy above and copy its matching sector.
3. Do NOT invent new issue_type or sector identifiers.
4. Determine severity as exactly one of: LOW, MEDIUM, HIGH, CRITICAL.
5. Confidence must be a float between 0.0 and 1.0.
6. Describe only what is directly visible in the image; never invent facts, addresses, or authorities.
7. Never identify people, faces, license plates, or personal details.
8. visual_evidence must contain 1 to 3 concise observations visible in the image.
9. Provide "safety_concern" (brief visible hazard/risk) and "needs_more_info" (boolean) with optional "additional_info_prompt".
10. Return valid JSON only matching this schema:

{{
  "is_civic_issue": true,
  "issue_type": "string",
  "sector": "string",
  "severity": "LOW | MEDIUM | HIGH | CRITICAL",
  "confidence": float,
  "description": "string",
  "safety_concern": "string",
  "visual_evidence": ["string"],
  "needs_more_info": false,
  "additional_info_prompt": null
}}
""".strip()


def analyze_civic_issue(
    image: ValidatedImage,
    settings: Settings,
    gemini_client: Optional[Any] = None,
) -> Dict[str, Any]:
    """
    Analyze a civic issue image using Gemini Vision and classify it into
    our authority-independent canonical taxonomy.
    """
    fast_mode = bool(getattr(settings, "fast_demo_enabled", False))
    model_name = (
        settings.effective_gemini_model
        if hasattr(settings, "effective_gemini_model")
        else settings.GEMINI_MODEL
    )
    use_cache = gemini_client is None and bool(image.sha256)

    if use_cache:
        cache_key = (image.sha256, model_name, fast_mode)
        with _VISION_CACHE_LOCK:
            cached = _VISION_CACHE.get(cache_key)
            if cached is not None:
                return dict(cached)

    if gemini_client is None:
        api_key = settings.GEMINI_API_KEY.strip()
        if not api_key:
            raise ConfigurationError("GEMINI_API_KEY is not configured.")
        timeout_sec = (
            min(float(getattr(settings, "GEMINI_TIMEOUT_SECONDS", 20.0)), 25.0)
            if fast_mode
            else max(settings.HTTP_TIMEOUT_SECONDS, 65.0)
        )
        gemini_client = _get_cached_gemini_client(api_key, int(timeout_sec * 1000))

    from google.genai import types

    prompt = _build_vision_prompt(fast_mode=fast_mode)
    gen_config_kwargs: Dict[str, Any] = {
        "response_mime_type": "application/json",
        "temperature": 0.1,
    }
    if hasattr(types, "AutomaticFunctionCallingConfig"):
        gen_config_kwargs["automatic_function_calling"] = types.AutomaticFunctionCallingConfig(disable=True)
    if fast_mode:
        gen_config_kwargs["max_output_tokens"] = 320

    last_error: Optional[Exception] = None

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            response = gemini_client.models.generate_content(
                model=model_name,
                contents=[
                    types.Part.from_bytes(data=image.content, mime_type=image.mime_type),
                    prompt,
                ],
                config=types.GenerateContentConfig(**gen_config_kwargs),
            )

            if not response or not getattr(response, "text", None):
                raise ValueError("Gemini Vision returned an empty response.")

            clean_text = (
                response.text.strip()
                .removeprefix("```json")
                .removeprefix("```")
                .removesuffix("```")
                .strip()
            )
            result = json.loads(clean_text)
            validated = _validate_vision_result(result)
            if use_cache:
                cache_key = (image.sha256, model_name, fast_mode)
                with _VISION_CACHE_LOCK:
                    if len(_VISION_CACHE) >= _MAX_VISION_CACHE:
                        _VISION_CACHE.clear()
                    _VISION_CACHE[cache_key] = dict(validated)
            return validated

        except ValidationError:
            raise
        except Exception as exc:
            last_error = exc
            status_code = getattr(exc, "code", None) or getattr(exc, "status_code", None)
            err_upper = str(exc).upper()
            temporary = (
                status_code in {429, 500, 502, 503, 504}
                or any(
                    tok in err_upper
                    for tok in (
                        "503",
                        "504",
                        "UNAVAILABLE",
                        "HIGH DEMAND",
                        "GATEWAY TIMEOUT",
                        "DEADLINE EXCEEDED",
                        "TIMED OUT",
                        "429",
                        "RESOURCE EXHAUSTED",
                    )
                )
            )
            if temporary and attempt < MAX_RETRIES:
                wait_seconds = (0.4 * attempt) if fast_mode else (2 ** attempt)
                logger.warning("Gemini temporary failure (attempt %d/%d); retrying in %.1fs", attempt, MAX_RETRIES, wait_seconds)
                time.sleep(wait_seconds)
                continue
            break

    # Safe live backup attempt when FAST_DEMO_MODE hits a transient upstream 503/504
    backup_model = "gemini-3-flash-preview" if (fast_mode and model_name != "gemini-3-flash-preview") else None
    err_upper = str(last_error).upper()
    if (
        backup_model
        and use_cache
        and any(tok in err_upper for tok in ("503", "504", "UNAVAILABLE", "HIGH DEMAND", "TIMEOUT", "TIMED OUT"))
    ):
        try:
            logger.info("Trying fast live fallback Gemini model %s after transient error.", backup_model)
            backup_resp = gemini_client.models.generate_content(
                model=backup_model,
                contents=[
                    types.Part.from_bytes(data=image.content, mime_type=image.mime_type),
                    prompt,
                ],
                config=types.GenerateContentConfig(**gen_config_kwargs),
            )
            if backup_resp and getattr(backup_resp, "text", None):
                clean_text = (
                    backup_resp.text.strip()
                    .removeprefix("```json")
                    .removeprefix("```")
                    .removesuffix("```")
                    .strip()
                )
                validated = _validate_vision_result(json.loads(clean_text))
                cache_key = (image.sha256, model_name, fast_mode)
                with _VISION_CACHE_LOCK:
                    _VISION_CACHE[cache_key] = dict(validated)
                return validated
        except ValidationError:
            raise
        except Exception as backup_exc:
            last_error = backup_exc
            err_upper = str(last_error).upper()

    if any(tok in err_upper for tok in ("503", "504", "UNAVAILABLE", "HIGH DEMAND", "TIMEOUT", "TIMED OUT")):
        raise ExternalServiceError(
            "AI vision service is temporarily busy. Please try again in a few moments.",
            status_code=503,
        )
    if any(tok in err_upper for tok in ("429", "RESOURCE EXHAUSTED")):
        raise ExternalServiceError(
            "AI vision rate limit reached. Please wait a moment and try again.",
            status_code=429,
        )
    raise ExternalServiceError(f"AI vision analysis failed: {last_error}")


def _validate_vision_result(result: Dict[str, Any]) -> Dict[str, Any]:
    if result.get("is_civic_issue") is False:
        reason = str(result.get("description") or "").strip()
        raise ValidationError(
            "The uploaded photo does not appear to show a recognizable public civic issue."
            + (f" ({reason})" if reason else " Please upload a clear photograph of the civic problem.")
        )

    required = ["issue_type", "sector", "severity", "description", "visual_evidence"]
    missing = [field for field in required if field not in result]
    if missing:
        raise ValueError(f"Vision response missing fields: {', '.join(missing)}")

    issue_type = str(result["issue_type"]).strip()
    if issue_type not in CANONICAL_ISSUES:
        # Handle occasional compact "issue_type(sector)" echo gracefully
        cleaned_issue = issue_type.split("(", 1)[0].strip()
        if cleaned_issue in CANONICAL_ISSUES:
            issue_type = cleaned_issue
        else:
            raise ValueError(f"Vision returned unknown issue_type '{issue_type}'.")

    issue_def = CANONICAL_ISSUES[issue_type]
    # Reconcile sector deterministically from canonical taxonomy so Gemini cannot mismatch sector/issue
    sector = issue_def.sector
    if sector not in CANONICAL_SECTORS:
        raise ValueError(f"Canonical issue '{issue_type}' mapped to unknown sector '{sector}'.")

    severity = str(result["severity"]).upper().strip()
    if severity not in VALID_SEVERITIES:
        raise ValueError(f"Invalid severity '{severity}'.")

    raw_conf = result.get("confidence")
    if raw_conf is None:
        confidence: Optional[float] = None
    else:
        confidence = float(raw_conf)
        if not (0.0 <= confidence <= 1.0):
            raise ValueError("Confidence must be between 0.0 and 1.0.")

    description = str(result["description"]).strip()
    if not description:
        raise ValueError("Vision description cannot be empty.")

    evidence_raw = result["visual_evidence"]
    if not isinstance(evidence_raw, list):
        raise ValueError("visual_evidence must be a list.")
    evidence = [str(item).strip() for item in evidence_raw if str(item).strip()][:3]
    if not evidence:
        raise ValueError("visual_evidence must contain at least one observation.")

    safety_concern = str(result.get("safety_concern") or "").strip() or (
        f"Potential {severity.lower()} public safety or sanitation concern based on visible {issue_def.label.lower()}."
    )
    needs_more_info = bool(result.get("needs_more_info", False))
    additional_info_raw = result.get("additional_info_prompt")
    additional_info_prompt = (
        str(additional_info_raw).strip()
        if isinstance(additional_info_raw, str) and additional_info_raw.strip()
        else None
    )

    return {
        "is_civic_issue": True,
        "issue_type": issue_type,
        "issue_label": issue_def.label,
        "sector": sector,
        "sector_label": CANONICAL_SECTORS[sector].label,
        "severity": severity,
        "confidence": confidence,
        "description": description,
        "safety_concern": safety_concern,
        "visual_evidence": evidence,
        "needs_more_info": needs_more_info,
        "additional_info_prompt": additional_info_prompt,
    }
