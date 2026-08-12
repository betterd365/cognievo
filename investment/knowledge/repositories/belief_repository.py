"""BeliefRepository — cross-entity queries across the Knowledge Persistence Layer.

The Repository composes data from multiple stores without producing analysis.
It is query-only at the output boundary (Invariant 5).

Invariants:
- Repository serves data, does NOT generate decisions
- No scoring, ranking, or recommendations
- No evidence→belief mapping (that's Engine work, Sprint 2+)
- No confidence correlation analysis (Sprint 3+)
"""

from typing import Any

from knowledge.models.theme_belief import ThemeBelief
from knowledge.models.evidence import BeliefEvidence


class BeliefRepository:
    """Cross-entity queries. Composes data from multiple stores.

    Stores are injected (dependency injection) to keep the Repository
    decoupled from persistence details.
    """

    def __init__(self, theme_store=None, evidence_store=None,
                 company_store=None, thesis_store=None):
        self._theme_store = theme_store
        self._evidence_store = evidence_store
        self._company_store = company_store
        self._thesis_store = thesis_store

    # ── Theme + Evidence ──

    def get_theme_with_evidence(self, theme_id: str) -> dict | None:
        """Theme belief + its full evidence chain."""
        if not self._theme_store:
            return None
        theme = self._theme_store.get(theme_id)
        if not theme:
            return None
        return {
            "theme": theme,
            "evidence": self._get_evidence_list(theme.evidence_ids),
        }

    def get_all_active_beliefs(self, min_confidence: float = 0.6) -> list[dict]:
        """All validated beliefs with confidence above threshold.

        Does NOT rank or score. Returns data only.
        """
        if not self._theme_store:
            return []
        active = self._theme_store.list_by_status("validated_belief")
        return [
            {
                "theme": t,
                "evidence": self._get_evidence_list(t.evidence_ids),
            }
            for t in active
            if t.confidence >= min_confidence
        ]

    # ── Timeline ──

    def get_belief_timeline(self, theme_id: str) -> list[dict] | None:
        """Full timeline: what changed, when, why."""
        if not self._theme_store:
            return None
        theme = self._theme_store.get(theme_id)
        if not theme:
            return None
        return [
            {
                "version": v.version,
                "date": v.timestamp[:10],
                "summary": v.summary(),
                "change_reason": v.change_reason,
                "evidence_added": v.evidence_added,
                "evidence_removed": v.evidence_removed,
            }
            for v in theme.history
        ]

    # ── Company + Themes ──

    def get_company_with_themes(self, company_id: str) -> list[dict]:
        """All themes that mention a specific company."""
        if not self._theme_store:
            return []
        all_themes = self._theme_store.list({})
        results = []
        for theme in all_themes:
            for entity in theme.related_entities:
                if entity.get("id") == company_id:
                    results.append({
                        "theme": theme,
                        "relevance": entity.get("relevance", 0.0),
                    })
                    break
        return results

    # ── Evidence queries ──

    def get_evidence(self, evidence_id: str) -> BeliefEvidence | None:
        """Get a single evidence entry."""
        if not self._evidence_store:
            return None
        return self._evidence_store.get(evidence_id)

    def get_evidence_for_theme(self, theme_id: str) -> list[BeliefEvidence]:
        """All evidence linked to a theme."""
        if not self._evidence_store:
            return []
        return self._evidence_store.list_by_target("theme", theme_id)

    # ── Internal helpers ──

    def _get_evidence_list(self, evidence_ids: list[str]) -> list[BeliefEvidence]:
        if not self._evidence_store or not evidence_ids:
            return []
        results = []
        for eid in evidence_ids:
            ev = self._evidence_store.get(eid)
            if ev:
                results.append(ev)
        return results
