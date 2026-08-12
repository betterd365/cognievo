"""TruthBeliefProposal — interface contract between Truth and Belief layers.

Sprint 3A defines this interface but does NOT consume it.
Sprint 3B will implement the consumer side.

This prevents Truth Assessment Service from directly calling
Belief Lifecycle Service, maintaining the layer boundary.
"""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from typing import Any


@dataclass
class TruthBeliefProposal:
    """A proposal that a truth is strong enough to warrant a belief.

    Created by Truth Assessment Service when a truth transitions to
    `established_truth`. Consumed by Belief Lifecycle Service in Sprint 3B.

    Sprint 3A: Create only, never consume.
    """

    truth_id: str
    proposed_belief_statement: str
    supporting_truth_id: str
    evidence_ids: list[str] = field(default_factory=list)
    confidence: float = 0.0
    source_diversity: int = 0
    status: str = "pending"  # pending | accepted | rejected | consumed
    created_at: str = field(default_factory=lambda: _now_iso())

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def short_summary(self) -> str:
        return (
            f"Proposal [{self.status}]: {self.proposed_belief_statement[:50]} "
            f"(from {self.supporting_truth_id}, {len(self.evidence_ids)} ev)"
        )


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()
