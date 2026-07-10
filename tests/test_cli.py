from __future__ import annotations

import json
from pathlib import Path

from mythings.engine import ClaudeCLIEngine, NoopEngine

from myimageprocessor import cli
from myimageprocessor.processor import Result


def test_build_engine_noop_by_default() -> None:
    assert isinstance(cli.build_engine("noop"), NoopEngine)


def test_build_engine_claude_cli() -> None:
    assert isinstance(cli.build_engine("claude-cli"), ClaudeCLIEngine)


def test_analyze_prints_json(monkeypatch, tmp_path: Path, capsys) -> None:
    result = Result(
        outcome="success",
        file="photo.jpg",
        profile={"width": 20, "height": 10, "format": "JPEG"},
        interpretation="a small swatch",
        suggested_step="crop it",
        detail="analyzed photo.jpg (20x10 JPEG)",
    )

    class _StubProcessor:
        def __init__(self, **kwargs: object) -> None:
            pass

        def analyze(self, file: str, *, issue=None, comment=False) -> Result:
            return result

    monkeypatch.setattr(cli, "ImageProcessor", _StubProcessor)
    code = cli.main(
        [
            "analyze",
            "--file",
            "photo.jpg",
            "--ledger",
            str(tmp_path / "ledger.jsonl"),
            "--json",
        ]
    )
    assert code == 0
    out = json.loads(capsys.readouterr().out)
    assert out["profile"] == {"width": 20, "height": 10, "format": "JPEG"}
    assert out["interpretation"] == "a small swatch"
    assert out["suggested_step"] == "crop it"


def test_analyze_prints_interpretation_without_json_flag(
    monkeypatch, tmp_path: Path, capsys
) -> None:
    result = Result(
        outcome="success",
        file="photo.jpg",
        interpretation="the interpretation",
        detail="d",
    )

    class _StubProcessor:
        def __init__(self, **kwargs: object) -> None:
            pass

        def analyze(self, file: str, *, issue=None, comment=False) -> Result:
            return result

    monkeypatch.setattr(cli, "ImageProcessor", _StubProcessor)
    cli.main(
        [
            "analyze",
            "--file",
            "photo.jpg",
            "--ledger",
            str(tmp_path / "ledger.jsonl"),
        ]
    )
    assert capsys.readouterr().out.strip() == "the interpretation"


def test_analyze_prints_detail_when_no_interpretation(monkeypatch, tmp_path: Path, capsys) -> None:
    result = Result(
        outcome="skipped",
        file="corrupt.jpg",
        detail="skipped: unidentified",
    )

    class _StubProcessor:
        def __init__(self, **kwargs: object) -> None:
            pass

        def analyze(self, file: str, *, issue=None, comment=False) -> Result:
            return result

    monkeypatch.setattr(cli, "ImageProcessor", _StubProcessor)
    cli.main(
        [
            "analyze",
            "--file",
            "corrupt.jpg",
            "--ledger",
            str(tmp_path / "ledger.jsonl"),
        ]
    )
    assert capsys.readouterr().out.strip() == "skipped: unidentified"
