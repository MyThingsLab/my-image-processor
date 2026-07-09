# my-image-processor — agent instructions

You are developing **my-image-processor**, a MyThingsLab My[X] tool.

**Inherited rules:** obey [`./HARNESS.md`](./HARNESS.md) in full — the vendored
MyThingsLab build-harness rules. Do not restate or override them. Anything not
covered here defers to `HARNESS.md`, then `my-things-core/docs/CONVENTIONS.md`.

## This tool

- **Purpose:** given a local image file, deterministically extract dimensions,
  format, a coarse color histogram summary, and EXIF metadata, then run one
  Engine call to interpret the findings and suggest one concrete follow-up
  processing step (`myimageprocessor analyze`).
- **The single Engine call:** "given this deterministic image profile,
  interpret the findings in 2-3 sentences and suggest exactly one concrete
  follow-up processing step" — replies with `{"interpretation": str,
  "suggested_step": str}`. Against `NoopEngine`: no interpretation —
  `interpretation` and `suggested_step` are both empty strings; only the raw
  deterministic profile is returned.
- **Invariants / rules:**
  - All image decoding is deterministic (Pillow, no model call) — stays
    outside the one-Engine-call contract.
  - **Privacy discipline:** raw GPS coordinates from EXIF never reach the
    Engine prompt and are never written to the ledger — only `has_gps: bool`.
    This is the tool's one hard invariant, not a style preference.
  - Corrupt/undecodable file (or malformed EXIF) → skip the Engine call,
    outcome `skipped`, failure reason recorded.
  - **No `Workspace`, no PR.** Read-only utility: output to stdout (`--json`)
    and, if `--issue`+`--repo`+`--comment` are given, an optional issue
    comment via `Action(kind="bash", ...)` routed through `Policy.evaluate()`.
    Never commits to a repo.
  - Stateless: each run is independent, one file per invocation, no cross-run
    corpus, writes exactly one `kind=image_analysis` ledger entry per run.
- **Backlog label:** `my-image-processor`.

See the design plan for full detail:
[`my-things-core/docs/tools/my-image-processor.md`](../my-things-core/docs/tools/my-image-processor.md).
