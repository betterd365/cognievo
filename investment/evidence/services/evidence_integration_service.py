"""EvidenceIntegrationService — creates and manages evidence from observations.

Sprint 2B: Evidence Integration Layer (EIL).

This service is the bridge between Observations (raw facts) and the Belief
layer (interpreted conviction). It creates Evidence — facts with cognitive
context — but does NOT update Belief objects.

RED LINES (enforced by architecture):
- ❌ Must never call ThemeBeliefStore.update() or .promote()
- ❌ Must never generate numerical scores or ratings
- ❌ Must never recommend stocks or trades
- ❌ Must never create Observation objects
"""

from __future__ import annotations

from typing import Any

from evidence.models.investment_evidence import (
    InvestmentEvidence,
    EvidenceType,
    EvidenceImpact,
    VALID_EVIDENCE_TYPES,
    VALID_IMPACTS,
)
from evidence.stores.evidence_store import EvidenceStore


class EvidenceIntegrationError(Exception):
    """Raised when evidence creation fails validation."""
    pass


class EvidenceIntegrationService:
    """Creates and manages evidence objects from observations.

    Evidence is the bridge between raw facts (Observations) and interpreted
    conviction (Beliefs). It documents WHY a fact matters but does NOT
    draw conclusions.
    """

    def __init__(self, ev_store: EvidenceStore):
        self._store = ev_store

    # ── Creation ──

    def create_evidence(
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
    ) -> InvestmentEvidence:
        """Create and persist a new evidence entry.

        Args:
            evidence_type: One of VALID_EVIDENCE_TYPES
            statement: Human-readable evidence statement
            observation_ids: Source observation IDs backing this evidence
            supports: Theme/belief context this evidence relates to (free text or ID)
            impact: 'positive', 'negative', or 'neutral'
            confidence: 0.0-1.0 — source reliability, NOT belief confidence
            source_quality: 'high', 'medium', or 'low'
            timestamp: When the evidence was observed (ISO date)

        Returns:
            The created InvestmentEvidence object

        Raises:
            EvidenceIntegrationError: if validation fails
        """
        self._validate_input(
            evidence_type=evidence_type,
            impact=impact,
            confidence=confidence,
            source_quality=source_quality,
            statement=statement,
        )

        evidence = InvestmentEvidence(
            evidence_type=evidence_type,
            statement=statement,
            observation_ids=observation_ids,
            supports=supports,
            impact=impact,
            confidence=confidence,
            source_quality=source_quality,
            timestamp=timestamp,
        )

        self._store.save(evidence)
        return evidence

    def create_from_observation(
        self,
        observation: Any,
        evidence_type: str,
        statement: str,
        *,
        supports: str | None = None,
        impact: str = "neutral",
    ) -> InvestmentEvidence:
        """Convenience: create evidence directly from an Observation object.

        The Observation must have .id and .confidence attributes.
        """
        from capital.models.capital_observation import CapitalObservation

        if not isinstance(observation, CapitalObservation):
            raise EvidenceIntegrationError(
                "Observation must be a CapitalObservation instance"
            )

        # Map observation confidence to source quality
        obs_conf = observation.confidence
        if obs_conf >= 0.8:
            source_quality = "high"
        elif obs_conf >= 0.5:
            source_quality = "medium"
        else:
            source_quality = "low"

        return self.create_evidence(
            evidence_type=evidence_type,
            statement=statement,
            observation_ids=[observation.id],
            supports=supports,
            impact=impact,
            confidence=obs_conf,
            source_quality=source_quality,
            timestamp=observation.timestamp[:10],
        )

    # ── Query ──

    def get_evidence(self, ev_id: str) -> InvestmentEvidence | None:
        """Fetch a single evidence by ID."""
        return self._store.get(ev_id)

    def get_evidence_for_theme(self, theme: str) -> list[InvestmentEvidence]:
        """All evidence supporting a specific theme/belief context."""
        return self._store.by_supports(theme)

    def get_evidence_from_observation(self, obs_id: str) -> list[InvestmentEvidence]:
        """All evidence that references a specific observation."""
        return self._store.by_observation(obs_id)

    def list_evidence(
        self, filters: dict[str, Any] | None = None
    ) -> list[InvestmentEvidence]:
        """Flexible evidence query."""
        return self._store.list(filters)

    def summary(self) -> dict[str, Any]:
        """High-level summary of all evidence."""
        all_ev = self._store.list()
        by_type: dict[str, int] = {}
        by_impact: dict[str, int] = {}
        themes: set[str] = set()

        for ev in all_ev:
            by_type[ev.evidence_type] = by_type.get(ev.evidence_type, 0) + 1
            by_impact[ev.impact] = by_impact.get(ev.impact, 0) + 1
            if ev.supports:
                themes.add(ev.supports)

        return {
            "total_count": len(all_ev),
            "by_type": by_type,
            "by_impact": by_impact,
            "themes_covered": len(themes),
            "latest": [
                {
                    "id": e.id,
                    "statement": e.statement[:60],
                    "type": e.type_label(),
                    "impact": e.impact,
                    "supports": e.supports,
                    "date": e.timestamp[:10],
                }
                for e in self._store.latest(5)
            ],
        }

    # ── Validation ──

    def _validate_input(
        self,
        evidence_type: str,
        impact: str,
        confidence: float,
        source_quality: str,
        statement: str,
    ):
        if not statement or len(statement.strip()) == 0:
            raise EvidenceIntegrationError("Evidence statement cannot be empty")

        if evidence_type not in VALID_EVIDENCE_TYPES:
            valid = ", ".join(VALID_EVIDENCE_TYPES)
            raise EvidenceIntegrationError(
                f"Invalid evidence_type '{evidence_type}'. Valid: {valid}"
            )

        if impact not in VALID_IMPACTS:
            valid = ", ".join(VALID_IMPACTS)
            raise EvidenceIntegrationError(
                f"Invalid impact '{impact}'. Valid: {valid}"
            )

        if not 0.0 <= confidence <= 1.0:
            raise EvidenceIntegrationError(
                f"Confidence must be 0.0-1.0, got {confidence}"
            )
