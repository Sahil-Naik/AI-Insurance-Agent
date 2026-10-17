"""Entry point: build the synthetic motor-claim document corpus.

    python data/vehicle/build_motor_corpus.py --customers 60 --clean
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "motor_corpus"))

from build import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
