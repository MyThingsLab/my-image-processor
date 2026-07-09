# my-image-processor

[![CI](https://github.com/MyThingsLab/my-image-processor/actions/workflows/ci.yml/badge.svg)](https://github.com/MyThingsLab/my-image-processor/actions/workflows/ci.yml) [![codecov](https://codecov.io/gh/MyThingsLab/my-image-processor/branch/main/graph/badge.svg)](https://codecov.io/gh/MyThingsLab/my-image-processor) ![Python](https://img.shields.io/badge/python-3.11%2B-blue) [![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

Given a local image file, deterministically extract dimensions, format, a
coarse color histogram summary, and EXIF metadata, then run one Engine call
to interpret the findings and suggest one concrete follow-up processing step.

A [MyThingsLab](https://github.com/MyThingsLab/my-things-core) `My[X]` tool —
one Engine call, no `Workspace`, no PR: a read-only analysis utility.

## Usage

```bash
myimageprocessor analyze --file photo.jpg [--repo owner/name] [--issue N] [--comment] \
                          [--json] [--engine noop|claude-cli] [--engine-model ...] \
                          [--ledger path]
```

Privacy: raw GPS coordinates read from EXIF never reach the Engine prompt and
are never written to the ledger — only `has_gps: bool`. A corrupt or
undecodable image skips the Engine call (`outcome=skipped`).

## Install (development)

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ../my-things-core -e ".[dev]"
pytest
```

## License

MIT — see [`LICENSE`](LICENSE).
