"""CapitalObservation — A single atomic fact about capital markets.

Sprint 2A: Capital Evidence Acquisition Layer.

This is the fundamental unit of external-world input. Every piece of capital
market data enters CogniEvo as a CapitalObservation. It is NOT a Belief, NOT
an Evidence, NOT a Recommendation — it is a raw fact.

Three-layer hierarchy enforced by architecture:
  Observation ≠ Evidence ≠ Belief

- Observation: raw fact from the world (this file)
- Evidence: observation cited in a Belief context (Sprint 2B)
- Belief: interpreted conviction that guides action (Sprint 1B)
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any


OBSERVATION_TYPES = {
    # 龙虎榜
    "institution_net_buy": "机构净买入",
    "institution_net_sell": "机构净卖出",
    "institution_gross_buy": "机构总买入",
    "institution_gross_sell": "机构总卖出",
    "institution_win_rate": "机构胜率",
    # ETF资金
    "etf_net_inflow": "ETF净流入",
    "etf_net_outflow": "ETF净流出",
    "etf_total_flow": "ETF总成交额",
    "etf_premium_rate": "ETF溢价率",
    # 北向资金
    "northbound_net_buy": "北向净买入",
    "northbound_gross_buy": "北向总买入",
    "northbound_gross_sell": "北向总卖出",
    "northbound_position_change": "北向持仓变动",
    # 通用
    "price_change": "价格变动",
    "volume_change": "成交量变动",
    "capital_flow": "资金流向",
}

VALID_SOURCES = {"longhu", "etf_flow", "northbound", "market_data", "manual"}


class CapitalObservation:
    """A single atomic fact about capital markets.

    Immutable after creation. This is not a dataclass to enforce
    immutability at runtime — use .to_dict() for serialization.
    """

    __slots__ = (
        "_id", "_source", "_observation_type", "_entity", "_entity_type",
        "_value", "_value_unit", "_confidence", "_timestamp", "_collected_at",
        "_raw",
    )

    def __init__(
        self,
        source: str,
        observation_type: str,
        entity: str,
        value: float,
        *,
        entity_type: str = "stock",
        value_unit: str = "CNY",
        confidence: float = 0.7,
        timestamp: str | None = None,
        raw: dict[str, Any] | None = None,
        obs_id: str | None = None,
    ):
        # Validate source
        if source not in VALID_SOURCES:
            valid = ", ".join(sorted(VALID_SOURCES))
            raise ValueError(f"Invalid source '{source}'. Valid: {valid}")

        # Validate type
        if observation_type not in OBSERVATION_TYPES:
            valid = ", ".join(sorted(OBSERVATION_TYPES))
            raise ValueError(
                f"Invalid observation_type '{observation_type}'. Valid: {valid}"
            )

        # Validate confidence
        if not 0.0 <= confidence <= 1.0:
            raise ValueError(f"Confidence must be 0.0-1.0, got {confidence}")

        object.__setattr__(self, "_id", obs_id or _generate_id(source))
        object.__setattr__(self, "_source", source)
        object.__setattr__(self, "_observation_type", observation_type)
        object.__setattr__(self, "_entity", entity)
        object.__setattr__(self, "_entity_type", entity_type)
        object.__setattr__(self, "_value", value)
        object.__setattr__(self, "_value_unit", value_unit)
        object.__setattr__(self, "_confidence", confidence)
        object.__setattr__(self, "_timestamp", timestamp or _now_iso())
        object.__setattr__(self, "_collected_at", _now_iso())
        object.__setattr__(self, "_raw", raw or {})

    # ── Read-only properties ──

    @property
    def id(self) -> str: return self._id
    @property
    def source(self) -> str: return self._source
    @property
    def observation_type(self) -> str: return self._observation_type
    @property
    def entity(self) -> str: return self._entity
    @property
    def entity_type(self) -> str: return self._entity_type
    @property
    def value(self) -> float: return self._value
    @property
    def value_unit(self) -> str: return self._value_unit
    @property
    def confidence(self) -> float: return self._confidence
    @property
    def timestamp(self) -> str: return self._timestamp
    @property
    def collected_at(self) -> str: return self._collected_at
    @property
    def raw(self) -> dict: return dict(self._raw)

    def type_label(self) -> str:
        """Human-readable label for observation type."""
        return OBSERVATION_TYPES.get(self._observation_type, self._observation_type)

    def __setattr__(self, name, value):
        raise AttributeError(
            f"CapitalObservation is immutable. Cannot set '{name}'."
        )

    def __delattr__(self, name):
        raise AttributeError("CapitalObservation is immutable.")

    def __repr__(self) -> str:
        return (
            f"<CapitalObservation {self._id}: "
            f"{self.type_label()} {self._entity} "
            f"{self._value:,.0f}{self._value_unit} "
            f"[{self._source}]>"
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self._id,
            "source": self._source,
            "observation_type": self._observation_type,
            "entity": self._entity,
            "entity_type": self._entity_type,
            "value": self._value,
            "value_unit": self._value_unit,
            "confidence": self._confidence,
            "timestamp": self._timestamp,
            "collected_at": self._collected_at,
            "raw": self._raw,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "CapitalObservation":
        return cls(
            source=data["source"],
            observation_type=data["observation_type"],
            entity=data["entity"],
            value=data["value"],
            entity_type=data.get("entity_type", "stock"),
            value_unit=data.get("value_unit", "CNY"),
            confidence=data.get("confidence", 0.7),
            timestamp=data.get("timestamp"),
            raw=data.get("raw"),
            obs_id=data.get("id"),
        )

    def fingerprint(self) -> str:
        """Deterministic hash for deduplication.

        Two observations with the same source, type, entity, value (rounded),
        and timestamp are considered identical.
        """
        raw_string = (
            f"{self._source}|{self._observation_type}|"
            f"{self._entity}|{round(self._value, 2)}|{self._timestamp[:10]}"
        )
        return str(hash(raw_string))


def _generate_id(source: str) -> str:
    """Generate a unique observation ID."""
    prefix = source[:3]
    short_id = uuid.uuid4().hex[:8]
    return f"obs_{prefix}_{short_id}"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()
