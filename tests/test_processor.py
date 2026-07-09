from __future__ import annotations

import json
from pathlib import Path

from mythings.engine import EngineRequest, EngineResult, NoopEngine
from mythings.ledger import Ledger
from mythings.policy import Action, Decision, PolicyResult

from conftest import FakeRunner
from myimageprocessor.processor import ImageProcessor
from myimageprocessor.profiler import ProfileResult


class ScriptedEngine:
    def __init__(self, reply: str) -> None:
        self._reply = reply
        self.requests: list[EngineRequest] = []

    def run(self, request: EngineRequest) -> EngineResult:
        self.requests.append(request)
        return EngineResult(text=self._reply)


class DenyPolicy:
    def evaluate(self, action: Action) -> PolicyResult:
        return PolicyResult(Decision.DENY, reason="no", rule="test")


_GOOD_PROFILE = {
    "width": 20,
    "height": 10,
    "format": "JPEG",
    "mode": "RGB",
    "histogram_summary": {
        "r": {"mean": 10.0, "std": 0.0},
        "g": {"mean": 20.0, "std": 0.0},
        "b": {"mean": 30.0, "std": 0.0},
    },
    "exif": {"present": False, "has_gps": False},
}


def _profiler(result: ProfileResult):
    return lambda path: result


def test_analyze_uses_engine_reply(tmp_path: Path) -> None:
    ledger = Ledger(tmp_path / "ledger.jsonl")
    engine = ScriptedEngine(
        json.dumps(
            {
                "interpretation": "The image is a small solid-color swatch.",
                "suggested_step": "Crop to a standard aspect ratio.",
            }
        )
    )
    processor = ImageProcessor(
        ledger=ledger,
        engine=engine,
        profiler=_profiler(ProfileResult(ok=True, profile=_GOOD_PROFILE)),
    )
    result = processor.analyze("photo.jpg")

    assert result.outcome == "success"
    assert result.interpretation == "The image is a small solid-color swatch."
    assert result.suggested_step == "Crop to a standard aspect ratio."
    assert result.profile == _GOOD_PROFILE
    entries = list(ledger)
    assert entries[-1].kind == "image_analysis"
    assert entries[-1].data["file"] == "photo.jpg"
    assert entries[-1].data["width"] == 20
    assert entries[-1].data["has_gps"] is False


def test_analyze_against_noop_engine_returns_empty_interpretation(tmp_path: Path) -> None:
    ledger = Ledger(tmp_path / "ledger.jsonl")
    processor = ImageProcessor(
        ledger=ledger,
        engine=NoopEngine(),
        profiler=_profiler(ProfileResult(ok=True, profile=_GOOD_PROFILE)),
    )
    result = processor.analyze("photo.jpg")

    assert result.outcome == "success"
    assert result.interpretation == ""
    assert result.suggested_step == ""
    assert result.profile == _GOOD_PROFILE


def test_analyze_skips_engine_call_on_corrupt_file(tmp_path: Path) -> None:
    ledger = Ledger(tmp_path / "ledger.jsonl")
    engine = ScriptedEngine("should never be called")
    processor = ImageProcessor(
        ledger=ledger,
        engine=engine,
        profiler=_profiler(ProfileResult(ok=False, reason="unidentified")),
    )
    result = processor.analyze("corrupt.jpg")

    assert result.outcome == "skipped"
    assert "unidentified" in result.detail
    assert engine.requests == []
    entries = list(ledger)
    assert entries[-1].outcome == "skipped"


def test_analyze_never_sends_raw_gps_to_engine_prompt_or_ledger(tmp_path: Path) -> None:
    ledger = Ledger(tmp_path / "ledger.jsonl")
    engine = ScriptedEngine(json.dumps({"interpretation": "x", "suggested_step": "y"}))
    profile_with_gps = {
        **_GOOD_PROFILE,
        "exif": {
            "present": True,
            "has_gps": True,
            "camera_model": "TestCam",
            "timestamp": "2026:01:01 00:00:00",
        },
    }
    processor = ImageProcessor(
        ledger=ledger,
        engine=engine,
        profiler=_profiler(ProfileResult(ok=True, profile=profile_with_gps)),
    )
    processor.analyze("gps.jpg")

    sent_context = engine.requests[0].context
    assert sent_context["exif"]["has_gps"] is True
    assert "gps" not in sent_context["exif"]
    assert "latitude" not in sent_context["exif"]
    assert "longitude" not in sent_context["exif"]
    sent_json = engine.requests[0].prompt
    assert "40" not in sent_json  # no raw coordinate values leaked into the prompt
    assert "74" not in sent_json

    entries = list(ledger)
    data = entries[-1].data
    assert data["has_gps"] is True
    assert "exif" not in data
    assert "camera_model" not in data
    assert "40" not in json.dumps(data)  # no raw coordinate values leaked into the ledger
    assert "74" not in json.dumps(data)


def test_comment_posts_profile_and_interpretation_when_requested(tmp_path: Path) -> None:
    ledger = Ledger(tmp_path / "ledger.jsonl")
    fake = FakeRunner()
    processor = ImageProcessor(
        ledger=ledger,
        repo="owner/name",
        runner=fake,
        engine=NoopEngine(),
        profiler=_profiler(ProfileResult(ok=True, profile=_GOOD_PROFILE)),
    )
    result = processor.analyze("photo.jpg", issue=5, comment=True)

    assert result.comment_url is not None
    assert fake.calls[0][:2] == ["issue", "comment"]


def test_comment_skipped_without_issue(tmp_path: Path) -> None:
    ledger = Ledger(tmp_path / "ledger.jsonl")
    processor = ImageProcessor(
        ledger=ledger,
        repo="owner/name",
        engine=NoopEngine(),
        profiler=_profiler(ProfileResult(ok=True, profile=_GOOD_PROFILE)),
    )
    result = processor.analyze("photo.jpg", comment=True)
    assert result.comment_url is None


def test_comment_skipped_without_repo(tmp_path: Path) -> None:
    ledger = Ledger(tmp_path / "ledger.jsonl")
    processor = ImageProcessor(
        ledger=ledger,
        engine=NoopEngine(),
        profiler=_profiler(ProfileResult(ok=True, profile=_GOOD_PROFILE)),
    )
    result = processor.analyze("photo.jpg", issue=5, comment=True)
    assert result.comment_url is None


def test_comment_denied_by_policy_is_not_posted(tmp_path: Path) -> None:
    ledger = Ledger(tmp_path / "ledger.jsonl")
    fake = FakeRunner()
    processor = ImageProcessor(
        ledger=ledger,
        repo="owner/name",
        runner=fake,
        engine=NoopEngine(),
        policy=DenyPolicy(),
        profiler=_profiler(ProfileResult(ok=True, profile=_GOOD_PROFILE)),
    )
    result = processor.analyze("photo.jpg", issue=5, comment=True)
    assert result.comment_url is None
    assert fake.calls == []


def test_json_but_non_dict_engine_reply_falls_back_to_empty(tmp_path: Path) -> None:
    ledger = Ledger(tmp_path / "ledger.jsonl")
    processor = ImageProcessor(
        ledger=ledger,
        engine=ScriptedEngine(json.dumps(["not", "a", "dict"])),
        profiler=_profiler(ProfileResult(ok=True, profile=_GOOD_PROFILE)),
    )
    result = processor.analyze("photo.jpg")
    assert result.interpretation == ""
    assert result.suggested_step == ""


def test_non_json_engine_reply_falls_back_to_empty(tmp_path: Path) -> None:
    ledger = Ledger(tmp_path / "ledger.jsonl")
    processor = ImageProcessor(
        ledger=ledger,
        engine=ScriptedEngine("not json"),
        profiler=_profiler(ProfileResult(ok=True, profile=_GOOD_PROFILE)),
    )
    result = processor.analyze("photo.jpg")
    assert result.interpretation == ""
    assert result.suggested_step == ""
