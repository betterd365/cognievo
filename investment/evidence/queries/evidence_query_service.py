"""EvidenceQueryService — read-only query for evidence layer.

Answers: "what evidence supports this belief/theme?"
Does NOT answer: "what should I believe?"
"""

from __future__ import annotations

from typing import Any

from evidence.models.investment_evidence import InvestmentEvidence
from evidence.stores.evidence_store import EvidenceStore


class EvidenceQueryService:
    """Read-only query layer for evidence.

    Sprint 2B constraint: Query only. No creation, no modification,
    no belief updates, no recommendations.
    """

    def __init__(self, ev_store: EvidenceStore):
        self._store = ev_store

    # ── Theme queries ──

    def for_theme(self, theme: str) -> list[InvestmentEvidence]:
        """All evidence supporting a specific theme."""
        return self._store.by_supports(theme)

    def themes_with_evidence(self) -> list[tuple[str, int]]:
        """List all themes that have evidence, with count, sorted by count desc."""
        all_ev = self._store.list()
        theme_counts: dict[str, int] = {}
        for ev in all_ev:
            if ev.supports:
                theme_counts[ev.supports] = theme_counts.get(ev.supports, 0) + 1
        return sorted(theme_counts.items(), key=lambda x: -x[1])

    # ── Observation trace ──

    def from_observation(self, obs_id: str) -> list[InvestmentEvidence]:
        """Evidence that references a specific observation."""
        return self._store.by_observation(obs_id)

    def observation_trace(self, obs_id: str) -> dict[str, Any]:
        """Full trace: observation → evidence → theme.

        Returns a structured trace showing how an observation
        becomes evidence for a cognitive context.
        """
        evidences = self._store.by_observation(obs_id)
        if not evidences:
            return {"observation_id": obs_id, "evidence_count": 0, "evidence": []}

        return {
            "observation_id": obs_id,
            "evidence_count": len(evidences),
            "evidence": [
                {
                    "id": e.id,
                    "statement": e.statement,
                    "type": e.type_label(),
                    "impact": e.impact,
                    "supports": e.supports,
                    "date": e.timestamp[:10],
                }
                for e in evidences
            ],
        }

    # ── Time queries ──

    def recent(self, days: int = 7) -> list[InvestmentEvidence]:
        """Evidence from the last N days."""
        from datetime import datetime, timedelta, timezone
        cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()[:10]
        return self._store.list({"timestamp_gte": cutoff})

    def between(self, start: str, end: str) -> list[InvestmentEvidence]:
        return self._store.list({"timestamp_gte": start, "timestamp_lte": end})

    # ── Summary ──

    def summary(self) -> dict[str, Any]:
        """High-level evidence landscape."""
        all_ev = self._store.list()

        positive = sum(1 for e in all_ev if e.impact == "positive")
        negative = sum(1 for e in all_ev if e.impact == "negative")
        neutral = sum(1 for e in all_ev if e.impact == "neutral")

        by_type: dict[str, int] = {}
        for e in all_ev:
            by_type[e.evidence_type] = by_type.get(e.evidence_type, 0) + 1

        return {
            "total": len(all_ev),
            "by_impact": {"positive": positive, "negative": negative, "neutral": neutral},
            "by_type": by_type,
            "unique_themes": len(set(e.supports for e in all_ev if e.supports)),
        }

    # ── Formatting ──

    def format_theme_evidence(self, theme: str) -> str:
        """Human-readable summary of all evidence for a theme."""
        evidences = self._store.by_supports(theme)
        if not evidences:
            return f"No evidence for「{theme}」"

        lines = [
            f"📋 证据摘要: {theme}",
            f"   共 {len(evidences)} 条证据",
            "",
        ]

        for ev in sorted(evidences, key=lambda e: e.timestamp):
            date_str = ev.timestamp[:10]
            impact_icon = {"positive": "✅", "negative": "❌", "neutral": "⚪"}
            icon = impact_icon.get(ev.impact, "⚪")
            lines.append(
                f"  {icon} [{date_str}] {ev.type_label():<8} "
                f"| {ev.statement[:60]}"
            )
            if ev.observation_ids:
                lines.append(
                    f"     📎 来源观测: {', '.join(ev.observation_ids)}"
                )
            lines.append("")

        return "\n".join(lines)

    def format_timeline(self, theme: str) -> str:
        """Chronological timeline of evidence accumulation for a theme."""
        evidences = self._store.by_supports(theme)
        if not evidences:
            return f"No evidence timeline for「{theme}」"

        sorted_ev = sorted(evidences, key=lambda e: e.timestamp)

        lines = [
            f"⏳ 证据时间线: {theme}",
            f"   从 {sorted_ev[0].timestamp[:10]} 到 {sorted_ev[-1].timestamp[:10]}",
            f"   共 {len(sorted_ev)} 条证据",
            "",
        ]

        for i, ev in enumerate(sorted_ev, 1):
            date_str = ev.timestamp[:10]
            icon = {"positive": "📈", "negative": "📉", "neutral": "📊"}
            lines.append(
                f"  {i:2d}. {icon.get(ev.impact, '📊')} [{date_str}] "
                f"{ev.type_label()}"
            )
            lines.append(f"      {ev.statement[:70]}")
            lines.append("")

        return "\n".join(lines)
