"""Standalone read-only environment & dependency checker for JARVIS."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.core.environment import EnvironmentDetector  # noqa: E402


def main() -> int:
    detector = EnvironmentDetector()
    report = detector.collect()
    print(json.dumps(report.to_dict(), indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
