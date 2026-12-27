"""Įtraukia anomaly-detector/ į sys.path, kad testai galėtų importuoti detektoriaus modulius."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
