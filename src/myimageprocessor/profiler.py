from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from PIL import ExifTags, Image, UnidentifiedImageError

# EXIF tag ids for the fields this tool cares about — kept explicit rather
# than dumping the whole EXIF dict, since the raw dict may carry a GPS IFD
# that must never reach the profile.
_GPS_TAG = ExifTags.Base.GPSInfo
_MODEL_TAG = ExifTags.Base.Model
_DATETIME_TAG = ExifTags.Base.DateTime


@dataclass(frozen=True)
class ProfileResult:
    ok: bool
    # set when ok is False: "unidentified" | "decode_error"
    reason: str = ""
    profile: dict[str, Any] = field(default_factory=dict)


def _histogram_summary(image: Image.Image) -> dict[str, dict[str, float]]:
    rgb = image.convert("RGB")
    summary: dict[str, dict[str, float]] = {}
    for index, channel in enumerate(("r", "g", "b")):
        band = rgb.getchannel(index)
        hist = band.histogram()
        total = sum(hist)
        mean = sum(value * count for value, count in enumerate(hist)) / total
        variance = sum(((value - mean) ** 2) * count for value, count in enumerate(hist)) / total
        summary[channel] = {"mean": round(mean, 2), "std": round(variance**0.5, 2)}
    return summary


def _exif_summary(image: Image.Image) -> dict[str, Any]:
    exif = image.getexif()
    if not exif:
        return {"present": False, "has_gps": False}
    return {
        "present": True,
        "has_gps": _GPS_TAG in exif,
        "camera_model": exif.get(_MODEL_TAG),
        "timestamp": exif.get(_DATETIME_TAG),
    }


def profile_image(path: Path) -> ProfileResult:
    try:
        with Image.open(path) as image:
            image.load()
            width, height = image.size
            profile = {
                "width": width,
                "height": height,
                "format": image.format or "",
                "mode": image.mode,
                "histogram_summary": _histogram_summary(image),
                "exif": _exif_summary(image),
            }
    except (UnidentifiedImageError, OSError, ValueError):
        return ProfileResult(ok=False, reason="unidentified")
    return ProfileResult(ok=True, profile=profile)
