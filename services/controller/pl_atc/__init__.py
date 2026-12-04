"""PL-ATC (Pixel Lane Adaptive Traffic Control) — geometry-aware, multi-factor adaptive controller."""

from .config import PLATCConfig, Variant
from .controller import PLATCController
from .models import (
    DataProvenance,
    DynamicTrafficState,
    IntersectionGeometry,
    LaneGeometry,
    MeasurementValue,
    PhaseDefinition,
    PhaseExplanation,
    SignalPlanResult,
)

__all__ = [
    "DataProvenance",
    "DynamicTrafficState",
    "IntersectionGeometry",
    "LaneGeometry",
    "MeasurementValue",
    "PLATCConfig",
    "PLATCController",
    "PhaseDefinition",
    "PhaseExplanation",
    "SignalPlanResult",
    "Variant",
]
