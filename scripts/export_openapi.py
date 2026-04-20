#!/usr/bin/env python
"""Dump the FastAPI app's OpenAPI spec to `docs/openapi.json`.

Run via:
    poetry run python scripts/export_openapi.py

The live spec is also served at `GET /openapi.json` when the backend is
running, and Swagger UI is at `GET /docs`. This script exists so the
committed spec stays authoritative (reviewable in PRs, diffable) even
when no backend is running.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
# Import path is `app.*`, same convention as alembic/pytest — see
# `pyproject.toml::[tool.pytest.ini_options].pythonpath`.
sys.path.insert(0, str(REPO_ROOT / "backend"))

from app.main import create_app  # noqa: E402

OUTPUT_PATH = REPO_ROOT / "docs" / "openapi.json"


def main() -> None:
    app = create_app()
    spec = app.openapi()
    OUTPUT_PATH.write_text(json.dumps(spec, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {OUTPUT_PATH.relative_to(REPO_ROOT)}")  # noqa: T201


if __name__ == "__main__":
    main()
