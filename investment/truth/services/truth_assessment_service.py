"""TruthAssessmentService — aggregates evidence into ThemeTruth assessments.

Sprint 3A: Theme Truth Assembly Layer.

Core capability: Given evidence for a theme, determine:
1. Is there enough evidence to make a claim?
2. How strong is the support?
3. What claim does the evidence support?

RED LINES:
- ❌ Must never create or modify Belief objects
- ❌ Must never recommend stocks or trades
- ❌ Must never assign weighted scores to evidence types
- ❌ Must never predict future outcomes
"""

from __future__ import annotations

from typing import Any
from datetime import datetime, timezone, timedelta

from truth.models.theme_truth import ThemeTruth, TruthStatus
from truth.stores.truth_store import TruthStore
from truth.proposals.truth_belief_proposal import TruthBeliefProposal


# Thresholds for status transitions (C3)
MIN_EVIDENCE_FOR_CANDIDATE = 2
MIN_EVIDENCE_FOR_ESTABLISHED = 3
CANDIDATE_CONFIDENCE_THRESHOLD = 0.3
ESTABLISHED_CONFIDENCE_THRESHOLD = 0.7
STALE_DAYS = 14  # after which an established truth may be reconsidered


class TruthAssessmentError(Exception):
    pass


class TruthAssessmentService:
    """Assembles evidence into structured truth assessments.

    The service evaluates all evidence for a theme and produces
    a ThemeTruth with:
    - A statement describing what the evidence indicates
    - Confidence = evidence support strength (C1)
    - Status reflecting sufficiency
    """

    def __init__(self, truth_store: TruthStore):
        self._store = truth_store

    # ── Assessment ──

    def assess_theme(self, theme: str, evidence_list: list[Any]) -> ThemeTruth:
        """Assess a theme by aggregating all available evidence.

        Args:
            theme: The theme name/ID to assess
            evidence_list: List of InvestmentEvidence objects or dicts

        Returns:
            A new ThemeTruth with current assessment

        Raises:
            TruthAssessmentError: if no evidence provided
        """
        if not evidence_list:
            raise TruthAssessmentError(
                f"Cannot assess theme '{theme}': no evidence provided"
            )

        # Extract evidence attributes
        ev_data = self._extract_evidence_data(evidence_list)

        # Calculate support metrics
        metrics = self._calculate_support_metrics(ev_data)

        # Determine status
        status = self._determine_status(metrics)

        # Generate statement
        statement = self._generate_statement(theme, metrics, status)

        # Build truth
        truth = ThemeTruth(
            theme=theme,
            statement=statement,
            status=status,
            confidence=metrics["confidence"],
            supporting_evidence=metrics["supporting_ids"],
            contradicting_evidence=metrics["contradicting_ids"],
            evidence_count=metrics["total_count"],
            source_diversity=metrics["source_diversity"],
        )

        # Store
        self._store.save(truth)

        return truth

    def reassess_existing(self, theme: str, evidence_list: list[Any]) -> ThemeTruth:
        """Re-assess a previously assessed theme.

        Creates a NEW truth object (immutable), does not mutate the old one.
        If evidence support has dropped below threshold, may invalidate.
        """
        # Get previous assessment
        prev = self._store.latest_for_theme(theme)

        # New assessment
        new_truth = self.assess_theme(theme, evidence_list)

        # Check if previous was established but now insufficient
        if prev and prev.status == "established_truth":
            if new_truth.status in ("insufficient_evidence", "truth_candidate"):
                # Invalidate (C3) — create invalidation record
                invalidated = ThemeTruth(
                    theme=theme,
                    statement=f"[INVALIDATED] {prev.statement}",
                    status="invalidated",
                    confidence=0.0,
                    supporting_evidence=[],
                    contradicting_evidence=new_truth.supporting_evidence,
                    evidence_count=0,
                    source_diversity=0,
                )
                self._store.save(invalidated)
                return invalidated

        return new_truth

    # ── Evidence aggregation ──

    def _extract_evidence_data(self, evidence_list: list[Any]) -> dict[str, Any]:
        """Extract structured attributes from evidence list."""
        items = []
        for ev in evidence_list:
            # Support both objects and dicts
            if hasattr(ev, "to_dict"):
                d = ev.to_dict()
            elif isinstance(ev, dict):
                d = ev
            else:
                continue

            items.append({
                "id": d.get("id", "?")
                    if hasattr(d, "get") else getattr(d, "id", "?"),
                "impact": d.get("impact", "neutral")
                    if hasattr(d, "get") else getattr(d, "impact", "neutral"),
                "evidence_type": d.get("evidence_type", "unknown")
                    if hasattr(d, "get") else getattr(d, "evidence_type", "unknown"),
                "source_quality": d.get("source_quality", "medium")
                    if hasattr(d, "get") else getattr(d, "source_quality", "medium"),
                "timestamp": d.get("timestamp", "")
                    if hasattr(d, "get") else getattr(d, "timestamp", ""),
            })

        return {"items": items}

    def _calculate_support_metrics(self, ev_data: dict) -> dict[str, Any]:
        """Calculate evidence support strength (C1)."""
        items = ev_data["items"]
        total = len(items)

        # Count by impact
        positive = sum(1 for i in items if i["impact"] == "positive")
        negative = sum(1 for i in items if i["impact"] == "negative")
        neutral = total - positive - negative

        # Supporting vs contradicting
        supporting_ids = [i["id"] for i in items if i["impact"] == "positive"]
        contradicting_ids = [i["id"] for i in items if i["impact"] == "negative"]

        # Source diversity — unique evidence types
        types_used = set(i["evidence_type"] for i in items)
        source_diversity = len(types_used)

        # Temporal distribution — spread in days
        dates = sorted(set(i["timestamp"][:10] for i in items if i["timestamp"]))
        temporal_span = 0
        if len(dates) >= 2:
            try:
                d0 = datetime.strptime(dates[0], "%Y-%m-%d")
                d1 = datetime.strptime(dates[-1], "%Y-%m-%d")
                temporal_span = (d1 - d0).days
            except ValueError:
                pass

        # ── Confidence calculation (Evidence Support Strength) ──
        # Quantities remain — no weighted scores by evidence type (ADR-009 C1)

        # Component 1: Evidence count (0 → 0.45)
        ev_count_factor = _sigmoid_scale(total, mid=2.0, steepness=0.8) * 0.45

        # Component 2: Source diversity (0 → 0.25)
        div_factor = min(source_diversity / 4.0, 1.0) * 0.25

        # Component 3: Impact consistency (0 → 0.20)
        # Needs at least 3+ evidence to reach full ratio (prevents single-evidence inflation)
        divisor = max(total, 3)
        net_ratio = (positive - negative) / divisor
        consistency_factor = max(0, net_ratio) * 0.20

        # Component 4: Temporal spread (0 → 0.10)
        temp_factor = min(temporal_span / 30.0, 1.0) * 0.10

        # Composite confidence
        confidence = round(min(ev_count_factor + div_factor + consistency_factor + temp_factor, 1.0), 4)

        return {
            "total_count": total,
            "positive_count": positive,
            "negative_count": negative,
            "neutral_count": neutral,
            "supporting_ids": supporting_ids,
            "contradicting_ids": contradicting_ids,
            "source_diversity": source_diversity,
            "temporal_span_days": temporal_span,
            "confidence": confidence,
        }

    def _determine_status(self, metrics: dict) -> str:
        """Determine truth status from metrics (C3)."""
        if metrics["total_count"] >= MIN_EVIDENCE_FOR_ESTABLISHED and metrics["confidence"] >= ESTABLISHED_CONFIDENCE_THRESHOLD:
            return "established_truth"
        elif metrics["total_count"] >= MIN_EVIDENCE_FOR_CANDIDATE and metrics["confidence"] >= CANDIDATE_CONFIDENCE_THRESHOLD:
            return "truth_candidate"
        else:
            return "insufficient_evidence"

    def _generate_statement(self, theme: str, metrics: dict, status: str) -> str:
        """Generate a human-readable statement about what the evidence indicates."""
        if status == "insufficient_evidence":
            return f"{theme}: 当前证据不足，仅 {metrics['total_count']} 条，来源 {metrics['source_diversity']} 个"

        if metrics["positive_count"] > metrics["negative_count"]:
            direction = "积极信号"
        elif metrics["negative_count"] > metrics["positive_count"]:
            direction = "消极信号"
        else:
            direction = "中性"

        return (
            f"{theme}: {direction} — "
            f"{metrics['total_count']} 条证据，"
            f"{metrics['source_diversity']} 个来源，"
            f"覆盖 {metrics['temporal_span_days']} 天"
        )

    # ── Proposal (C4: defined now, consumed Sprint 3B) ──

    def create_belief_proposal(self, truth: ThemeTruth) -> TruthBeliefProposal | None:
        """Create a TruthBeliefProposal if truth is established.

        Sprint 3A: Creates but does NOT consume. Sprint 3B will
        implement the consumer that passes this to Belief Lifecycle Service.
        """
        if truth.status != "established_truth":
            return None

        proposal = TruthBeliefProposal(
            truth_id=truth.id,
            proposed_belief_statement=f"{truth.theme} 可能进入新阶段 ({truth.statement})",
            supporting_truth_id=truth.id,
            evidence_ids=list(truth.supporting_evidence),
            confidence=truth.confidence,
            source_diversity=truth.source_diversity,
            status="pending",
        )
        return proposal

    # ── Query helpers ──

    def get_current_truth(self, theme: str) -> ThemeTruth | None:
        """Get the most recent truth assessment for a theme."""
        return self._store.latest_for_theme(theme)

    def get_truth_by_id(self, truth_id: str) -> ThemeTruth | None:
        return self._store.get(truth_id)

    def list_active_truths(self) -> list[ThemeTruth]:
        """All truths that are currently active (not insufficient or invalidated)."""
        return [
            t for t in self._store.list()
            if t.status in ("truth_candidate", "established_truth")
        ]

    def summary(self) -> dict[str, Any]:
        all_t = self._store.list()
        by_status = {}
        for t in all_t:
            by_status[t.status] = by_status.get(t.status, 0) + 1
        return {
            "total": len(all_t),
            "by_status": by_status,
            "active": len(self.list_active_truths()),
        }


def _sigmoid_scale(x: float, mid: float = 3.0, steepness: float = 0.6) -> float:
    """Sigmoid function that maps evidence count to 0-1 scale."""
    import math
    return 1.0 / (1.0 + math.exp(-steepness * (x - mid)))
