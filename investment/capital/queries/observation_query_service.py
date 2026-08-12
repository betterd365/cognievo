"""ObservationQueryService — read-only query for capital observations.

Answers the question: "What capital market facts happened?"
Does NOT answer: "What does this mean for investments?"
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from capital.models.capital_observation import CapitalObservation
from capital.stores.capital_observation_store import CapitalObservationStore


class ObservationQueryService:
    """Read-only query layer for capital observations.

    Sprint 2A constraint: Observation ≠ Evidence ≠ Belief.
    This service never creates, modifies, or interprets observations.
    """

    def __init__(self, store: CapitalObservationStore):
        self._store = store

    # ── Time-window queries ──

    def recent(self, days: int = 3) -> list[CapitalObservation]:
        """Observations from the last N days."""
        cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()[:10]
        return self._store.list({"timestamp_gte": cutoff})

    def today(self) -> list[CapitalObservation]:
        """Observations from today."""
        today = datetime.now(timezone.utc).isoformat()[:10]
        return self._store.list({"timestamp_gte": today})

    def between(
        self, start: str, end: str
    ) -> list[CapitalObservation]:
        """Observations between two ISO dates (inclusive)."""
        return self._store.list({
            "timestamp_gte": start,
            "timestamp_lte": end,
        })

    # ── Entity queries ──

    def by_entity(self, entity_name: str) -> list[CapitalObservation]:
        """All observations about a specific entity."""
        return self._store.list({"entity": entity_name})

    def by_source(self, source: str) -> list[CapitalObservation]:
        """All observations from a specific source."""
        return self._store.list({"source": source})

    def by_type(self, obs_type: str) -> list[CapitalObservation]:
        """All observations of a specific type."""
        return self._store.list({"observation_type": obs_type})

    # ── Aggregation ──

    def summary(self) -> dict[str, Any]:
        """High-level summary of all observations."""
        all_obs = self._store.list()
        return {
            "total_count": len(all_obs),
            "by_source": self._store.summary_by_source(),
            "by_type": self._store.summary_by_type(),
            "latest": [
                {
                    "id": o.id,
                    "type": o.type_label(),
                    "entity": o.entity,
                    "value": o.value,
                    "source": o.source,
                    "date": o.timestamp[:10],
                }
                for o in self._store.latest(5)
            ],
        }

    # ── Formatting ──

    def format_recent(self, days: int = 3) -> str:
        """Human-readable summary of recent observations."""
        obs = self.recent(days)

        if not obs:
            return f"No observations in the last {days} day(s)."

        lines = [
            "╔═══════════════════════════════════════════════╗",
            f"║     Capital Facts ({days}d)                          ║",
            "╚═══════════════════════════════════════════════╝",
            "",
        ]

        # Group by source
        sources: dict[str, list[CapitalObservation]] = {}
        for o in obs:
            sources.setdefault(o.source, []).append(o)

        source_labels = {
            "longhu": "🏛  龙虎榜",
            "etf_flow": "📊 ETF资金",
            "northbound": "🌊 北向资金",
        }

        for source_name in ["longhu", "etf_flow", "northbound"]:
            entries = sources.get(source_name, [])
            if not entries:
                continue
            label = source_labels.get(source_name, source_name)
            lines.append(f"{label}:")
            for o in entries:
                date_str = o.timestamp[:10]
                value_str = _format_value(o.value)
                lines.append(
                    f"  • [{date_str}] {o.entity:<12} "
                    f"{o.type_label():<12} {value_str:>10}"
                )
            lines.append("")

        lines.append(f"─── Summary ───")
        lines.append(f"  Total observations: {len(obs)}")
        lines.append(f"  Sources: {', '.join(sources.keys())}")
        lines.append(f"  Entities involved: {len(set(o.entity for o in obs))}")
        lines.append("")

        return "\n".join(lines)

    def format_entity(self, entity_name: str) -> str:
        """Human-readable summary for a specific entity."""
        obs = self.by_entity(entity_name)
        if not obs:
            return f"No observations for '{entity_name}'."

        lines = [
            f"📌 Capital Facts: {entity_name}",
            f"   Total observations: {len(obs)}",
            "",
        ]
        for o in obs:
            date_str = o.timestamp[:10]
            value_str = _format_value(o.value)
            lines.append(
                f"   [{date_str}] {o.type_label():<20} "
                f"{value_str:>10} ({o.source})"
            )
        lines.append("")
        return "\n".join(lines)


def _format_value(value: float) -> str:
    """Format a monetary value in human-readable form."""
    if abs(value) >= 1_000_000_000:
        return f"{value / 1_000_000_000:.1f}B"
    elif abs(value) >= 1_000_000:
        return f"{value / 1_000_000:.1f}M"
    elif abs(value) >= 1_000:
        return f"{value / 1_000:.0f}K"
    return f"{value:.0f}"
