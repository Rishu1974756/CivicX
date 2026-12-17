from dataclasses import dataclass
import hashlib
from io import BytesIO
from typing import Optional

from PIL import Image, ImageOps, UnidentifiedImageError

from app.core.exceptions import ValidationError


ALLOWED_IMAGE_FORMATS = {
    "JPEG": ("image/jpeg", "jpg"),
    "PNG": ("image/png", "png"),
    "WEBP": ("image/webp", "webp"),
}

_MAX_DIMENSION = 12000


@dataclass(frozen=True)
class ValidatedImage:
    """Validated image payload with verified MIME type, cleaned bytes, perceptual hash, and SHA-256."""

    content: bytes
    mime_type: str
    extension: str
    sha256: str
    width: int
    height: int
    exif_stripped: bool = False
    phash: str = ""
    exif_latitude: Optional[float] = None
    exif_longitude: Optional[float] = None
    compressed: bool = False


def _rational_to_float(val: object) -> Optional[float]:
    try:
        if isinstance(val, tuple) and len(val) == 2:
            num, den = val
            return float(num) / float(den) if float(den) != 0 else None
        return float(val)  # type: ignore[arg-type]
    except (TypeError, ValueError, ZeroDivisionError):
        return None


def _dms_to_decimal(dms: object, ref: object) -> Optional[float]:
    if not isinstance(dms, (list, tuple)) or len(dms) != 3:
        return None
    d = _rational_to_float(dms[0])
    m = _rational_to_float(dms[1])
    s = _rational_to_float(dms[2])
    if d is None or m is None or s is None:
        return None
    dec = d + (m / 60.0) + (s / 3600.0)
    if str(ref or "").upper() in {"S", "W"}:
        dec = -dec
    return round(dec, 6)


def _extract_exif_gps_from_exif(exif: object) -> tuple[Optional[float], Optional[float]]:
    try:
        if not exif:
            return None, None
        gps_ifd = exif.get_ifd(34853) if hasattr(exif, "get_ifd") else exif.get(34853)  # type: ignore[union-attr]
        if not isinstance(gps_ifd, dict):
            return None, None
        lat = _dms_to_decimal(gps_ifd.get(2), gps_ifd.get(1))
        lon = _dms_to_decimal(gps_ifd.get(4), gps_ifd.get(3))
        if lat is not None and lon is not None and -90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0:
            if abs(lat) > 1e-6 or abs(lon) > 1e-6:
                return lat, lon
    except Exception:
        return None, None
    return None, None


def extract_exif_gps(image_bytes: bytes) -> tuple[Optional[float], Optional[float]]:
    """Safely read optional GPS coordinates from EXIF metadata before stripping EXIF tags."""
    try:
        with Image.open(BytesIO(image_bytes)) as img:
            return _extract_exif_gps_from_exif(img.getexif())
    except Exception:
        return None, None


def _dhash_from_pil(img: Image.Image) -> str:
    """Compute 64-bit dHash from an already decoded PIL Image without re-opening buffers."""
    try:
        gray = img.convert("L").resize((9, 8), Image.Resampling.BILINEAR)
        pixels = list(gray.get_flattened_data() if hasattr(gray, "get_flattened_data") else gray.getdata())
        bits = 0
        for row in range(8):
            offset = row * 9
            for col in range(8):
                bits = (bits << 1) | (1 if pixels[offset + col] > pixels[offset + col + 1] else 0)
        return f"{bits:016x}"
    except Exception:
        return ""


def compute_image_dhash(image_bytes: bytes) -> str:
    """Compute a 64-bit difference perceptual hash (16-char hex) for duplicate photo detection."""
    try:
        with Image.open(BytesIO(image_bytes)) as img:
            return _dhash_from_pil(img)
    except Exception:
        return ""


def phash_hamming_distance(h1: str, h2: str) -> Optional[int]:
    """Compute Hamming distance between two 64-bit hex perceptual hashes."""
    if not h1 or not h2 or len(h1) != len(h2):
        return None
    try:
        return (int(h1, 16) ^ int(h2, 16)).bit_count()
    except ValueError:
        return None


def strip_exif_and_optimize(
    image_bytes: bytes,
    img_format: str,
    max_dimension: int = 1600,
    jpeg_quality: int = 85,
    fast_mode: bool = False,
) -> tuple[bytes, int, int, bool, bool]:
    """
    Strip camera/GPS EXIF metadata and downscale oversized images cleanly.
    Leaves clean EXIF-free small images untouched so deterministic hashes stay intact.
    """
    with Image.open(BytesIO(image_bytes)) as img:
        exif_data = img.getexif()
        has_exif = bool(exif_data) or bool(img.info.get("exif"))
        width, height = img.size
        needs_resize = max(width, height) > max_dimension
        if not has_exif and not needs_resize:
            return image_bytes, width, height, False, False

        oriented = ImageOps.exif_transpose(img) if (exif_data and exif_data.get(274, 1) != 1) else img
        if needs_resize:
            resample = Image.Resampling.BILINEAR if fast_mode else Image.Resampling.LANCZOS
            if oriented is img:
                oriented = img.copy()
            oriented.thumbnail((max_dimension, max_dimension), resample)
        if img_format == "JPEG" and oriented.mode not in ("RGB", "L"):
            oriented = oriented.convert("RGB")
        buf = BytesIO()
        save_kwargs = {"format": img_format}
        if img_format == "JPEG":
            save_kwargs["quality"] = jpeg_quality
            if not fast_mode:
                save_kwargs["optimize"] = True
        elif img_format == "WEBP":
            save_kwargs["quality"] = jpeg_quality
        oriented.save(buf, **save_kwargs)
        cleaned = buf.getvalue()
        return cleaned, oriented.width, oriented.height, has_exif, needs_resize


def strip_exif_metadata(image_bytes: bytes, img_format: str) -> tuple[bytes, int, int, bool]:
    """Backward-compatible EXIF stripping helper."""
    cleaned, w, h, stripped, _ = strip_exif_and_optimize(image_bytes, img_format, max_dimension=_MAX_DIMENSION)
    return cleaned, w, h, stripped


def validate_image_bytes(
    image_bytes: bytes,
    max_bytes: int = 10 * 1024 * 1024,
    max_dimension_for_ai: int = 1600,
    jpeg_quality: int = 85,
    fast_mode: bool = False,
) -> ValidatedImage:
    """
    Verify image bytes in a single decode pass (ignoring untrusted filename extensions),
    enforce byte size & dimension limits, extract optional EXIF GPS safely before stripping EXIF,
    downscale oversized photos for AI/storage efficiency, compute perceptual hash and SHA-256.
    """
    if not image_bytes:
        raise ValidationError("Uploaded image is empty.")

    if len(image_bytes) > max_bytes:
        max_mb = max_bytes / (1024 * 1024)
        raise ValidationError(f"Image exceeds maximum allowed size of {max_mb:.1f} MB.")

    try:
        with Image.open(BytesIO(image_bytes)) as img:
            img_format = (img.format or "").upper()
            width, height = img.size
            if img_format not in ALLOWED_IMAGE_FORMATS:
                raise ValidationError(
                    f"Unsupported image format '{img_format or 'unknown'}'. Allowed formats: JPEG, PNG, WEBP."
                )
            if width < 16 or height < 16:
                raise ValidationError("Image dimensions are too small to identify a civic issue.")
            if width > _MAX_DIMENSION or height > _MAX_DIMENSION:
                raise ValidationError("Image resolution exceeds safe dimensions.")

            # Force full pixel decode once to catch truncated/corrupted image streams cleanly
            img.load()
            exif_data = img.getexif()
            has_exif = bool(exif_data) or bool(img.info.get("exif"))
            exif_lat, exif_lon = _extract_exif_gps_from_exif(exif_data)
            needs_resize = max(width, height) > max_dimension_for_ai

            if not has_exif and not needs_resize:
                cleaned_bytes = image_bytes
                final_w, final_h = width, height
                stripped = False
                compressed = False
                phash = _dhash_from_pil(img)
            else:
                oriented = (
                    ImageOps.exif_transpose(img)
                    if (exif_data and exif_data.get(274, 1) != 1)
                    else img
                )
                if needs_resize:
                    resample = Image.Resampling.BILINEAR if fast_mode else Image.Resampling.LANCZOS
                    if oriented is img:
                        oriented = img.copy()
                    oriented.thumbnail((max_dimension_for_ai, max_dimension_for_ai), resample)
                if img_format == "JPEG" and oriented.mode not in ("RGB", "L"):
                    oriented = oriented.convert("RGB")
                buf = BytesIO()
                save_kwargs = {"format": img_format}
                if img_format == "JPEG":
                    save_kwargs["quality"] = jpeg_quality
                    if not fast_mode:
                        save_kwargs["optimize"] = True
                elif img_format == "WEBP":
                    save_kwargs["quality"] = jpeg_quality
                oriented.save(buf, **save_kwargs)
                cleaned_bytes = buf.getvalue()
                final_w, final_h = oriented.width, oriented.height
                stripped = has_exif
                compressed = needs_resize
                phash = _dhash_from_pil(oriented)
    except ValidationError:
        raise
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError, Image.DecompressionBombError) as exc:
        raise ValidationError("Invalid or corrupted image file. Please upload a valid JPEG, PNG, or WEBP photo.") from exc

    mime_type, extension = ALLOWED_IMAGE_FORMATS[img_format]
    sha256 = hashlib.sha256(cleaned_bytes).hexdigest()

    return ValidatedImage(
        content=cleaned_bytes,
        mime_type=mime_type,
        extension=extension,
        sha256=sha256,
        width=final_w,
        height=final_h,
        exif_stripped=stripped,
        phash=phash,
        exif_latitude=exif_lat,
        exif_longitude=exif_lon,
        compressed=compressed,
    )
