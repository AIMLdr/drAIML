"""In-memory shim for v1 memory.py: drAIML 2.0 stores no consultation data."""
from dataclasses import dataclass, field
from typing import Any, Dict


@dataclass
class MedicalDecision:
    data: Dict[str, Any] = field(default_factory=dict)


def store_medical_decision(decision: MedicalDecision) -> bool:  # noqa: ARG001
    return True
