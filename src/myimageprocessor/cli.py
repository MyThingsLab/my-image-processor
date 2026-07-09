from __future__ import annotations

import argparse
import json
from pathlib import Path

from mythings.engine import ClaudeCLIEngine, Engine, NoopEngine
from mythings.ledger import Ledger

from myimageprocessor.processor import ImageProcessor

_ENGINE_NAMES = ("noop", "claude-cli")


def build_engine(name: str, *, model: str | None = None) -> Engine:
    if name == "claude-cli":
        return ClaudeCLIEngine(model=model)
    return NoopEngine()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="myimageprocessor",
        description=(
            "Given a local image, deterministically extract a profile and "
            "interpret it with one Engine call."
        ),
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    analyze = sub.add_parser("analyze", help="analyze one local image file")
    analyze.add_argument("--file", required=True)
    analyze.add_argument("--repo", help="GitHub slug owner/name, needed for --comment")
    analyze.add_argument("--issue", type=int, help="issue to comment on with --comment")
    analyze.add_argument(
        "--comment", action="store_true", help="also post the profile + interpretation to the issue"
    )
    analyze.add_argument("--json", action="store_true")
    analyze.add_argument("--ledger", type=Path, default=Path(".mythings/ledger.jsonl"))
    analyze.add_argument("--engine", choices=sorted(_ENGINE_NAMES), default="noop")
    analyze.add_argument("--engine-model", help="model for --engine claude-cli")

    args = parser.parse_args(argv)
    engine = build_engine(args.engine, model=args.engine_model)

    processor = ImageProcessor(
        ledger=Ledger(args.ledger),
        repo=args.repo,
        engine=engine,
    )
    result = processor.analyze(args.file, issue=args.issue, comment=args.comment)

    if args.json:
        print(
            json.dumps(
                {
                    "outcome": result.outcome,
                    "file": result.file,
                    "profile": result.profile,
                    "interpretation": result.interpretation,
                    "suggested_step": result.suggested_step,
                    "detail": result.detail,
                    "comment_url": result.comment_url,
                }
            )
        )
    else:
        print(result.interpretation or result.detail)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
