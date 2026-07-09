from __future__ import annotations

from pathlib import Path

from PIL import ExifTags, Image

from myimageprocessor.profiler import profile_image


def _save_jpeg(path: Path, *, size=(20, 10), color=(10, 20, 30), exif=None) -> None:
    img = Image.new("RGB", size, color)
    if exif is not None:
        img.save(path, format="JPEG", exif=exif.tobytes())
    else:
        img.save(path, format="JPEG")


def test_profile_image_reports_dimensions_and_format(tmp_path: Path) -> None:
    path = tmp_path / "photo.jpg"
    _save_jpeg(path, size=(20, 10))

    result = profile_image(path)

    assert result.ok
    assert result.profile["width"] == 20
    assert result.profile["height"] == 10
    assert result.profile["format"] == "JPEG"
    assert result.profile["mode"] == "RGB"


def test_profile_image_computes_histogram_summary_per_channel(tmp_path: Path) -> None:
    path = tmp_path / "solid.jpg"
    _save_jpeg(path, size=(20, 10), color=(10, 20, 30))

    result = profile_image(path)

    summary = result.profile["histogram_summary"]
    assert set(summary) == {"r", "g", "b"}
    for channel in ("r", "g", "b"):
        assert "mean" in summary[channel]
        assert "std" in summary[channel]


def test_profile_image_without_exif_reports_absent(tmp_path: Path) -> None:
    path = tmp_path / "no_exif.jpg"
    _save_jpeg(path)

    result = profile_image(path)

    assert result.profile["exif"] == {"present": False, "has_gps": False}


def test_profile_image_with_exif_reports_camera_and_timestamp(tmp_path: Path) -> None:
    path = tmp_path / "with_exif.jpg"
    img = Image.new("RGB", (20, 10), (1, 2, 3))
    exif = img.getexif()
    exif[ExifTags.Base.Model] = "TestCam"
    exif[ExifTags.Base.DateTime] = "2026:01:01 00:00:00"
    img.save(path, format="JPEG", exif=exif.tobytes())

    result = profile_image(path)

    assert result.profile["exif"]["present"] is True
    assert result.profile["exif"]["has_gps"] is False
    assert result.profile["exif"]["camera_model"] == "TestCam"
    assert result.profile["exif"]["timestamp"] == "2026:01:01 00:00:00"


def test_profile_image_with_gps_reports_has_gps_only(tmp_path: Path) -> None:
    path = tmp_path / "with_gps.jpg"
    img = Image.new("RGB", (20, 10), (1, 2, 3))
    exif = img.getexif()
    exif[ExifTags.Base.Model] = "TestCam"
    exif[ExifTags.Base.GPSInfo] = {
        1: "N",
        2: (40, 0, 0),
        3: "W",
        4: (74, 0, 0),
    }
    img.save(path, format="JPEG", exif=exif.tobytes())

    result = profile_image(path)

    exif_summary = result.profile["exif"]
    assert exif_summary["has_gps"] is True
    # No raw coordinate fields must leak into the profile -- only the flag.
    assert "gps" not in exif_summary
    assert "latitude" not in exif_summary
    assert "longitude" not in exif_summary
    for value in exif_summary.values():
        assert not isinstance(value, dict)


def test_profile_image_skips_on_corrupt_file(tmp_path: Path) -> None:
    path = tmp_path / "corrupt.jpg"
    path.write_bytes(b"not an image at all")

    result = profile_image(path)

    assert not result.ok
    assert result.reason == "unidentified"
    assert result.profile == {}


def test_profile_image_skips_on_truncated_file(tmp_path: Path) -> None:
    good = tmp_path / "good.jpg"
    _save_jpeg(good, size=(50, 50))
    data = good.read_bytes()
    truncated = tmp_path / "truncated.jpg"
    truncated.write_bytes(data[: len(data) // 2])

    result = profile_image(truncated)

    assert not result.ok
