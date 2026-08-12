"""BeliefVersion — immutable version history record for any Belief object.

Every change to a Belief creates a new BeliefVersion. The version trail is
append-only and never modified. This is the foundation for:
- Point-in-time belief reconstruction (get_at_date)
- Audit trail (what changed, when, why)
- Future Learning Engine (pattern recognition across belief evolution)

Invariants (from SPRINT_1A_DESIGN.md I3):
- Version history is IMMUTABLE. No rewrite, no purge.
- Full snapshot per version enables point-in-time queries at O(1).
"""

from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from typing import Any


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class BeliefVersion:
    """A single version record capturing one change to a Belief.

    Attributes match SPRINT_1A_DESIGN.md Section 3.
    """

    # Version identity
    version: int = 1                      # Monotonic, auto-incremented by Store
    timestamp: str = field(default_factory=_now)

    # Who/what triggered this change
    changed_by: str = "manual"            # "manual" | "evidence_added" | "decay" | "invalidation" | "promotion"

    # What changed — confidence
    previous_confidence: float | None = None
    new_confidence: float | None = None

    # What changed — status
    previous_status: str | None = None
    new_status: str | None = None

    # Why it changed
    change_reason: str = ""               # Human-readable: "新增机构资金证据"
    evidence_added: list[str] = field(default_factory=list)    # Evidence IDs added
    evidence_removed: list[str] = field(default_factory=list)  # Evidence IDs removed (decay)

    # Full snapshot for point-in-time queries
    snapshot: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "BeliefVersion":
        return cls(**data)

    def summary(self) -> str:
        """Human-readable one-liner for this version."""
        parts = []
        if self.new_confidence is not None and self.previous_confidence is not None:
            delta = self.new_confidence - self.previous_confidence
            arrow = "↑" if delta > 0 else ("↓" if delta < 0 else "→")
            parts.append(f"confidence {self.previous_confidence:.2f} → {self.new_confidence:.2f} {arrow}")
        if self.new_status and self.previous_status and self.new_status != self.previous_status:
            parts.append(f"status {self.previous_status} → {self.new_status}")
        if self.change_reason:
            parts.append(f"reason: {self.change_reason}")
        return f"v{self.version} [{self.timestamp[:10]}] " + " | ".join(parts)
