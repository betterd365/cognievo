"""ThemeTruth — a structured assessment of what market evidence collectively indicates.

Sprint 3A: Theme Truth Assembly Layer.

Truth sits between Evidence (facts with context) and Belief (interpreted conviction).
It answers: "Does the available evidence support this market-state claim?"

Key distinction from Belief:
  Truth = "Is the market fact established?" (evidence support strength)
  Belief = "What do we believe about it?" (conviction, lifecycled)

Constraint C1: Truth confidence measures EVIDENCE SUPPORT STRENGTH,
NOT objective truth probability or investment conviction.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

# ── Lifecycle ──

TRUTH_STATUSES = ("insufficient_evidence", "truth_candidate", "established_truth", "invalidated")


class TruthStatus:
    INSUFFICIENT = "insufficient_evidence"
    CANDIDATE = "truth_candidate"
    ESTABLISHED = "established_truth"
    INVALIDATED = "invalidated"

    @classmethod
    def is_valid(cls, status: str) -> bool:
        return status in TRUTH_STATUSES


class ThemeTruth:
    """A structured claim about market state, supported by evidence.

    Every truth MUST have a statement (C2).
    Lifecycle is simpler than Belief: insufficient → candidate → established → invalidated (C3).
    """

    __slots__ = (
        "_id", "_theme", "_statement", "_status", "_confidence",
        "_supporting_evidence", "_contradicting_evidence",
        "_evidence_count", "_source_diversity", "_last_assessed",
        "_created_at",
    )

    def __init__(
        self,
        theme: str,
        statement: str,
        *,
        status: str = "insufficient_evidence",
        confidence: float = 0.0,
        supporting_evidence: list[str] | None = None,
        contradicting_evidence: list[str] | None = None,
        evidence_count: int = 0,
        source_diversity: int = 0,
        last_assessed: str | None = None,
        truth_id: str | None = None,
    ):
        if not statement or not statement.strip():
            raise ValueError("ThemeTruth must have a non-empty statement (C2)")

        if status not in TRUTH_STATUSES:
            raise ValueError(f"Invalid status '{status}'. Valid: {TRUTH_STATUSES}")

        if not 0.0 <= confidence <= 1.0:
            raise ValueError(f"Confidence must be 0.0-1.0, got {confidence}")

        now = _now_iso()

        object.__setattr__(self, "_id", truth_id or _generate_truth_id())
        object.__setattr__(self, "_theme", theme)
        object.__setattr__(self, "_statement", statement)
        object.__setattr__(self, "_status", status)
        object.__setattr__(self, "_confidence", confidence)
        object.__setattr__(self, "_supporting_evidence", list(supporting_evidence or []))
        object.__setattr__(self, "_contradicting_evidence", list(contradicting_evidence or []))
        object.__setattr__(self, "_evidence_count", evidence_count)
        object.__setattr__(self, "_source_diversity", source_diversity)
        object.__setattr__(self, "_last_assessed", last_assessed or now)
        object.__setattr__(self, "_created_at", now)

    # ── Read-only properties ──

    @property
    def id(self) -> str: return self._id
    @property
    def theme(self) -> str: return self._theme
    @property
    def statement(self) -> str: return self._statement
    @property
    def status(self) -> str: return self._status
    @property
    def confidence(self) -> float: return self._confidence
    @property
    def supporting_evidence(self) -> list[str]: return list(self._supporting_evidence)
    @property
    def contradicting_evidence(self) -> list[str]: return list(self._contradicting_evidence)
    @property
    def evidence_count(self) -> int: return self._evidence_count
    @property
    def source_diversity(self) -> int: return self._source_diversity
    @property
    def last_assessed(self) -> str: return self._last_assessed
    @property
    def created_at(self) -> str: return self._created_at

    def status_label(self) -> str:
        labels = {
            "insufficient_evidence": "🔴 证据不足",
            "truth_candidate": "🟡 事实候选",
            "established_truth": "🟢 事实确立",
            "invalidated": "⚫ 事实失效",
        }
        return labels.get(self._status, self._status)

    def summary(self) -> str:
        return (
            f"[{self.status_label()}] {self._statement[:60]} "
            f"(confidence {self._confidence:.2f}, "
            f"{self._evidence_count} ev, {self._source_diversity} sources)"
        )

    def __setattr__(self, name, value):
        raise AttributeError(f"ThemeTruth is immutable. Cannot set '{name}'.")

    def __delattr__(self, name):
        raise AttributeError("ThemeTruth is immutable.")

    def __repr__(self) -> str:
        return f"<ThemeTruth {self._id}: {self.summary()}>"

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self._id,
            "theme": self._theme,
            "statement": self._statement,
            "status": self._status,
            "confidence": round(self._confidence, 4),
            "supporting_evidence": list(self._supporting_evidence),
            "contradicting_evidence": list(self._contradicting_evidence),
            "evidence_count": self._evidence_count,
            "source_diversity": self._source_diversity,
            "last_assessed": self._last_assessed,
            "created_at": self._created_at,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "ThemeTruth":
        return cls(
            theme=data["theme"],
            statement=data["statement"],
            status=data.get("status", "insufficient_evidence"),
            confidence=data.get("confidence", 0.0),
            supporting_evidence=data.get("supporting_evidence", []),
            contradicting_evidence=data.get("contradicting_evidence", []),
            evidence_count=data.get("evidence_count", 0),
            source_diversity=data.get("source_diversity", 0),
            last_assessed=data.get("last_assessed"),
            truth_id=data.get("id"),
        )


def _generate_truth_id() -> str:
    short = uuid.uuid4().hex[:8]
    return f"T{short}"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()
