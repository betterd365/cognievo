"""BeliefProposal — a cognitive boundary object between Truth and Belief.

Sprint 3B: Theme Belief Formation Layer.

A BeliefProposal is NOT a message queue item. It is a cognitive boundary:
a "request for cognitive interpretation" that the system may accept or reject.

Constraint 1: Proposal = Cognitive Boundary Object, not a data processing task.
Constraint 3: truth_derived proposals carry invalidation_conditions.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

# ── Proposal lifecycle (Constraint 1) ──

PROPOSAL_STATUSES = ("pending", "reviewable", "accepted", "rejected", "expired")


class ProposalStatus:
    PENDING = "pending"
    REVIEWABLE = "reviewable"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    EXPIRED = "expired"

    @classmethod
    def is_valid(cls, status: str) -> bool:
        return status in PROPOSAL_STATUSES


class BeliefProposal:
    """A proposed cognitive interpretation of a market truth.

    This is the boundary object between Truth Assessment (what's happening)
    and Belief Formation (what it means). Each proposal is a unique cognitive
    artifact — not a data processing job.
    """

    __slots__ = (
        "_id", "_truth_id", "_truth_statement", "_truth_confidence",
        "_proposed_belief_statement", "_proposed_confidence",
        "_evidence_ids", "_source_diversity",
        "_status", "_rejection_reason",
        "_invalidation_conditions",
        "_created_at", "_reviewed_at",
    )

    def __init__(
        self,
        truth_id: str,
        truth_statement: str,
        truth_confidence: float,
        proposed_belief_statement: str,
        proposed_confidence: float,
        evidence_ids: list[str] | None = None,
        source_diversity: int = 0,
        invalidation_conditions: list[str] | None = None,
        status: str = "pending",
        rejection_reason: str | None = None,
        proposal_id: str | None = None,
        reviewed_at: str | None = None,
    ):
        now = _now_iso()

        object.__setattr__(self, "_id", proposal_id or _generate_proposal_id())
        object.__setattr__(self, "_truth_id", truth_id)
        object.__setattr__(self, "_truth_statement", truth_statement)
        object.__setattr__(self, "_truth_confidence", truth_confidence)
        object.__setattr__(self, "_proposed_belief_statement", proposed_belief_statement)
        object.__setattr__(self, "_proposed_confidence", proposed_confidence)
        object.__setattr__(self, "_evidence_ids", list(evidence_ids or []))
        object.__setattr__(self, "_source_diversity", source_diversity)
        object.__setattr__(self, "_status", status)
        object.__setattr__(self, "_rejection_reason", rejection_reason)
        object.__setattr__(self, "_invalidation_conditions", list(invalidation_conditions or []))
        object.__setattr__(self, "_created_at", now)
        object.__setattr__(self, "_reviewed_at", reviewed_at)

    # ── Read-only properties ──

    @property
    def id(self) -> str: return self._id
    @property
    def truth_id(self) -> str: return self._truth_id
    @property
    def truth_statement(self) -> str: return self._truth_statement
    @property
    def truth_confidence(self) -> float: return self._truth_confidence
    @property
    def proposed_belief_statement(self) -> str: return self._proposed_belief_statement
    @property
    def proposed_confidence(self) -> float: return self._proposed_confidence
    @property
    def evidence_ids(self) -> list[str]: return list(self._evidence_ids)
    @property
    def source_diversity(self) -> int: return self._source_diversity
    @property
    def status(self) -> str: return self._status
    @property
    def rejection_reason(self) -> str | None: return self._rejection_reason
    @property
    def invalidation_conditions(self) -> list[str]: return list(self._invalidation_conditions)
    @property
    def created_at(self) -> str: return self._created_at
    @property
    def reviewed_at(self) -> str | None: return self._reviewed_at

    def status_label(self) -> str:
        labels = {
            "pending": "⏳ 等待评审",
            "reviewable": "🔍 可审阅",
            "accepted": "✅ 已接受",
            "rejected": "❌ 已拒绝",
            "expired": "⌛ 已过期",
        }
        return labels.get(self._status, self._status)

    def short_summary(self) -> str:
        return (
            f"[{self.status_label()}] {self._proposed_belief_statement[:50]} "
            f"(truth: {self._truth_confidence:.2f} → belief: {self._proposed_confidence:.2f})"
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self._id,
            "truth_id": self._truth_id,
            "truth_statement": self._truth_statement,
            "truth_confidence": round(self._truth_confidence, 4),
            "proposed_belief_statement": self._proposed_belief_statement,
            "proposed_confidence": round(self._proposed_confidence, 4),
            "evidence_ids": list(self._evidence_ids),
            "source_diversity": self._source_diversity,
            "status": self._status,
            "rejection_reason": self._rejection_reason,
            "invalidation_conditions": list(self._invalidation_conditions),
            "created_at": self._created_at,
            "reviewed_at": self._reviewed_at,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "BeliefProposal":
        return cls(
            truth_id=data["truth_id"],
            truth_statement=data["truth_statement"],
            truth_confidence=data.get("truth_confidence", 0.0),
            proposed_belief_statement=data["proposed_belief_statement"],
            proposed_confidence=data.get("proposed_confidence", 0.0),
            evidence_ids=data.get("evidence_ids", []),
            source_diversity=data.get("source_diversity", 0),
            invalidation_conditions=data.get("invalidation_conditions", []),
            status=data.get("status", "pending"),
            rejection_reason=data.get("rejection_reason"),
            proposal_id=data.get("id"),
            reviewed_at=data.get("reviewed_at"),
        )

    def __repr__(self) -> str:
        return f"<BeliefProposal {self._id}: {self.short_summary()}>"

    def __setattr__(self, name, value):
        raise AttributeError(f"BeliefProposal is immutable. Cannot set '{name}'.")

    def __delattr__(self, name):
        raise AttributeError("BeliefProposal is immutable.")


def _generate_proposal_id() -> str:
    short = uuid.uuid4().hex[:8]
    return f"BP{short}"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()
