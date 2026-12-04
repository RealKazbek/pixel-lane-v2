"""Frozen dataset splits for Calibration, Validation, and Final Evaluation."""

from __future__ import annotations

import hashlib
import json
from typing import Dict, List

DATASET_SPLITS: Dict[str, Dict[str, List]] = {
    "calibration": {
        "scenarios": [("single", "S02"), ("single", "S04"), ("corridor", "S11")],
        "seeds": [1, 2],
    },
    "validation": {
        "scenarios": [("single", "S01"), ("single", "S05"), ("single", "S10"), ("grid3x3", "S12")],
        "seeds": [3, 4, 5],
    },
    "final_evaluation": {
        "scenarios": [("single", "S03"), ("single", "S06"), ("single", "S07"), ("single", "S08"), ("single", "S09")],
        "seeds": [101, 102, 103, 104, 105],
    },
}


def splits_hash() -> str:
    payload = json.dumps(DATASET_SPLITS, sort_keys=True).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()
