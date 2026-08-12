"""InvestmentEvidence — a fact with cognitive context.

Three-layer invariant enforced by architecture:
  Observation ≠ Evidence ≠ Belief

Observation: "what happened?" (raw fact, in capital/)
Evidence:    "why does this matter?" (contextual fact, in evidence/)
Belief:      "what do we believe?" (interpreted conviction, in knowledge/)

Evidence does NOT:
- Score or rate anything
- Update Belief objects
- Make recommendations

Evidence documents that a set of observations supports or contradicts
a cognitive theme. The impact is directional (positive/negative/neutral),
NOT a numerical magnitude.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Any


class EvidenceType(str, Enum):
    """Taxonomy of evidence sources."""
    CAPITAL_FLOW = "capital_flow"
    POLICY_CHANGE = "policy_change"
    FINANCIAL_RESULT = "financial_result"
    INDUSTRY_SIGNAL = "industry_signal"
    COMPANY_EVENT = "company_event"
    MARKET_STRUCTURE = "market_structure"


class EvidenceImpact(str, Enum):
    """Directional signal — NOT a magnitude or score."""
    POSITIVE = "positive"      # Supports the theme hypothesis
    NEGATIVE = "negative"      # Contradicts the theme hypothesis
    NEUTRAL = "neutral"       # Relevant but direction unclear


class EvidenceSourceQuality(str, Enum):
    """Source reliability tier."""
    HIGH = "high"       # Official data, verified filings
    MEDIUM = "medium"   # Reliable media, secondary sources
    LOW = "low"         # Unverified, speculative


VALID_EVIDENCE_TYPES = [t.value for t in EvidenceType]
VALID_IMPACTS = [i.value for i in EvidenceImpact]


class InvestmentEvidence:
    """A fact with cognitive context.

    Immutable after creation. References Observations by ID.
    Optionally names a theme/belief context it supports.
    """

    __slots__ = (
        "_id", "_evidence_type", "_statement", "_observation_ids",
        "_supports", "_impact", "_confidence", "_timestamp",
        "_created_at", "_source_quality",
    )

    def __init__(
        self,
        evidence_type: str,
        statement: str,
        *,
        observation_ids: list[str] | None = None,
        supports: str | None = None,
        impact: str = "neutral",
        confidence: float = 0.5,
        source_quality: str = "medium",
        timestamp: str | None = None,
        ev_id: str | None = None,
    ):
        # Validate type
        if evidence_type not in VALID_EVIDENCE_TYPES:
            valid = ", ".join(VALID_EVIDENCE_TYPES)
            raise ValueError(
                f"Invalid evidence_type '{evidence_type}'. Valid: {valid}"
            )

        # Validate impact
        if impact not in VALID_IMPACTS:
            valid = ", ".join(VALID_IMPACTS)
            raise ValueError(
                f"Invalid impact '{impact}'. Valid: {valid}"
            )

        # Validate confidence
        if not 0.0 <= confidence <= 1.0:
            raise ValueError(f"Confidence must be 0.0-1.0, got {confidence}")

        # Validate source quality
        if source_quality not in ("high", "medium", "low"):
            raise ValueError(
                f"Invalid source_quality '{source_quality}'. Valid: high, medium, low"
            )

        now = _now_iso()

        object.__setattr__(self, "_id", ev_id or _generate_ev_id())
        object.__setattr__(self, "_evidence_type", evidence_type)
        object.__setattr__(self, "_statement", statement)
        object.__setattr__(self, "_observation_ids", list(observation_ids or []))
        object.__setattr__(self, "_supports", supports)
        object.__setattr__(self, "_impact", impact)
        object.__setattr__(self, "_confidence", confidence)
        object.__setattr__(self, "_source_quality", source_quality)
        object.__setattr__(self, "_timestamp", timestamp or now)
        object.__setattr__(self, "_created_at", now)

    # ── Read-only properties ──

    @property
    def id(self) -> str: return self._id
    @property
    def evidence_type(self) -> str: return self._evidence_type
    @property
    def statement(self) -> str: return self._statement
    @property
    def observation_ids(self) -> list[str]: return list(self._observation_ids)
    @property
    def supports(self) -> str | None: return self._supports
    @property
    def impact(self) -> str: return self._impact
    @property
    def confidence(self) -> float: return self._confidence
    @property
    def source_quality(self) -> str: return self._source_quality
    @property
    def timestamp(self) -> str: return self._timestamp
    @property
    def created_at(self) -> str: return self._created_at

    def impact_label(self) -> str:
        """Human-readable impact indicator."""
        labels = {"positive": "✅ Supports", "negative": "❌ Contradicts", "neutral": "⚪ Relevant"}
        return labels.get(self._impact, self._impact)

    def type_label(self) -> str:
        """Human-readable type label."""
        labels = {
            "capital_flow": "资金流向",
            "policy_change": "政策变化",
            "financial_result": "财务表现",
            "industry_signal": "行业信号",
            "company_event": "公司事件",
            "market_structure": "市场结构",
        }
        return labels.get(self._evidence_type, self._evidence_type)

    def __setattr__(self, name, value):
        raise AttributeError(
            f"InvestmentEvidence is immutable. Cannot set '{name}'."
        )

    def __delattr__(self, name):
        raise AttributeError("InvestmentEvidence is immutable.")

    def __repr__(self) -> str:
        context = f" → {self._supports}" if self._supports else ""
        return (
            f"<InvestmentEvidence {self._id}: "
            f"[{self.impact_label()}] {self._statement[:50]}"
            f"{context}>"
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self._id,
            "evidence_type": self._evidence_type,
            "statement": self._statement,
            "observation_ids": list(self._observation_ids),
            "supports": self._supports,
            "impact": self._impact,
            "confidence": self._confidence,
            "source_quality": self._source_quality,
            "timestamp": self._timestamp,
            "created_at": self._created_at,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "InvestmentEvidence":
        return cls(
            evidence_type=data["evidence_type"],
            statement=data["statement"],
            observation_ids=data.get("observation_ids", []),
            supports=data.get("supports"),
            impact=data.get("impact", "neutral"),
            confidence=data.get("confidence", 0.5),
            source_quality=data.get("source_quality", "medium"),
            timestamp=data.get("timestamp"),
            ev_id=data.get("id"),
        )


def _generate_ev_id() -> str:
    short_id = uuid.uuid4().hex[:8]
    return f"ev_{short_id}"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()
