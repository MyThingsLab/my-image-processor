from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from mythings.engine import Engine, EngineRequest, NoopEngine
from mythings.github import Runner, _gh
from mythings.isolation import in_github_actions
from mythings.ledger import Ledger
from mythings.policy import ALLOW, Action, Decision, Policy, PolicyResult

from myimageprocessor.profiler import ProfileResult, profile_image

_ENGINE_SYSTEM = (
    "You interpret a deterministic image profile (dimensions, color histogram "
    "summary, EXIF presence). Reply with only a JSON object: "
    '{"interpretation": str, "suggested_step": str}. interpretation is 2-3 '
    "sentences; suggested_step is exactly one concrete follow-up processing step."
)


class _AllowPolicy:
    def evaluate(self, action: Action) -> PolicyResult:
        return ALLOW


@dataclass(frozen=True)
class Result:
    outcome: str  # success | skipped
    file: str
    profile: dict[str, Any] = field(default_factory=dict)
    interpretation: str = ""
    suggested_step: str = ""
    detail: str = ""
    comment_url: str | None = None


class ImageProcessor:
    def __init__(
        self,
        *,
        ledger: Ledger,
        repo: str | None = None,
        runner: Runner = _gh,
        engine: Engine | None = None,
        policy: Policy | None = None,
        profiler: Any = profile_image,
    ) -> None:
        self.ledger = ledger
        self.repo = repo
        self.runner = runner
        self.engine: Engine = engine or NoopEngine()
        self.policy: Policy = policy or _AllowPolicy()
        self._profile_image = profiler

    def analyze(
        self,
        file: str,
        *,
        issue: int | None = None,
        comment: bool = False,
    ) -> Result:
        profiled: ProfileResult = self._profile_image(Path(file))
        if not profiled.ok:
            result = Result(
                outcome="skipped",
                file=file,
                detail=f"skipped: {profiled.reason}",
            )
            self._record(result)
            return result

        profile = profiled.profile
        reply = self._interpret(profile, file)
        comment_url = self._comment(issue, file, profile, reply) if comment else None

        result = Result(
            outcome="success",
            file=file,
            profile=profile,
            interpretation=reply["interpretation"],
            suggested_step=reply["suggested_step"],
            detail=f"analyzed {file} ({profile['width']}x{profile['height']} {profile['format']})",
            comment_url=comment_url,
        )
        self._record(result)
        return result

    def _interpret(self, profile: dict[str, Any], file: str) -> dict[str, Any]:
        # exif already carries only has_gps (never raw coordinates) — see profiler.
        context = {
            "file": file,
            "width": profile["width"],
            "height": profile["height"],
            "format": profile["format"],
            "histogram_summary": profile["histogram_summary"],
            "exif": profile["exif"],
        }
        reply = self.engine.run(
            EngineRequest(
                prompt=json.dumps(context),
                system=_ENGINE_SYSTEM,
                context=context,
            )
        )
        parsed = _parse_reply(reply.text)
        if parsed is not None:
            return parsed
        return {"interpretation": "", "suggested_step": ""}

    def _comment(
        self, issue: int | None, file: str, profile: dict[str, Any], reply: dict[str, Any]
    ) -> str | None:
        if self.repo is None or issue is None:
            return None
        body = (
            f"Analyzed `{file}`:\n\n```json\n"
            f"{json.dumps({**profile, **reply}, indent=2)}\n```"
        )
        argv = ["issue", "comment", str(issue), "--repo", self.repo, "--body", body]
        action = Action(kind="bash", payload={"command": "gh " + " ".join(argv[:3])})
        decision = self.policy.evaluate(action).under(unattended=in_github_actions())
        if decision is not Decision.ALLOW:
            return None
        return self.runner(argv).strip() or None

    def _record(self, result: Result) -> None:
        exif = result.profile.get("exif", {})
        self.ledger.record(
            tool="myimageprocessor",
            kind="image_analysis",
            outcome=result.outcome,
            detail=result.detail,
            file=result.file,
            width=result.profile.get("width"),
            height=result.profile.get("height"),
            format=result.profile.get("format"),
            has_exif=exif.get("present", False),
            has_gps=exif.get("has_gps", False),
            comment_url=result.comment_url,
        )


def _parse_reply(text: str) -> dict[str, Any] | None:
    if not text:
        return None
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        return None
    if not isinstance(obj, dict):
        return None

    interpretation = obj.get("interpretation")
    interpretation = interpretation if isinstance(interpretation, str) else ""
    suggested_step = obj.get("suggested_step")
    suggested_step = suggested_step if isinstance(suggested_step, str) else ""
    return {"interpretation": interpretation, "suggested_step": suggested_step}
