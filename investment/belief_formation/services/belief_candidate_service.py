"""BeliefCandidateService — manages the Truth → Belief proposal pipeline.

Sprint 3B: Theme Belief Formation Layer.

Constraint 2: This service generates candidates, not beliefs.
Actual belief creation delegates to BeliefLifecycleService.

Constraint 3: All truth_derived beliefs carry source_truth_id and
invalidation_conditions.
"""

from __future__ import annotations

from datetime import datetime, timezone, timedelta
from typing import Any

from belief_formation.models.belief_proposal import BeliefProposal, ProposalStatus
from belief_formation.queues.truth_belief_boundary import TruthBeliefBoundary
from knowledge.models.theme_belief import ThemeBelief
from knowledge.services.belief_lifecycle_service import BeliefLifecycleService

# ── Gap penalty: missing evidence dimensions (ADR-010 §5) ──

GAP_SINGLE_DIMENSION = 0.10      # only capital_flow, no industry/earnings
GAP_MISSING_INDUSTRY = 0.15      # no industry-level data
GAP_MISSING_COMPANY = 0.10       # no company-level validation
GAP_MISSING_EARNINGS = 0.10      # no earnings confirmation
GAP_RECENT_ONLY = 0.05           # evidence span < 7 days

# ── Thresholds ──

MIN_TRUTH_CONFIDENCE_FOR_PROPOSAL = 0.60  # need at least candidate-level truth
MIN_EVIDENCE_FOR_PROPOSAL = 2             # at least 2 evidence entries
ACCEPTED_CONFIDENCE_FLOOR = 0.30          # below this, proposal is auto-rejected


class BeliefCandidateError(Exception):
    pass


class BeliefCandidateService:
    """Generates and manages belief proposals from truths.

    This service does NOT form beliefs. It proposes cognitive
    interpretations that must be accepted and passed through
    BeliefLifecycleService.
    """

    def __init__(
        self,
        boundary: TruthBeliefBoundary,
        lifecycle_service: BeliefLifecycleService,
    ):
        self._boundary = boundary
        self._lifecycle = lifecycle_service

    # ── Proposal creation ──

    def create_proposal_from_truth(self, truth: Any) -> BeliefProposal | None:
        """Create a cognitive boundary proposal from an established truth.

        Returns None if the truth does not meet minimum thresholds.
        """
        # Extract truth attributes
        if hasattr(truth, "to_dict"):
            t_data = truth.to_dict()
        elif isinstance(truth, dict):
            t_data = truth
        else:
            raise BeliefCandidateError(f"Unsupported truth type: {type(truth)}")

        truth_id = t_data.get("id", "?")
        truth_status = t_data.get("status", "")
        truth_conf = t_data.get("confidence", 0.0)
        ev_count = t_data.get("evidence_count", 0)
        source_div = t_data.get("source_diversity", 0)
        ev_ids = t_data.get("supporting_evidence", [])
        theme = t_data.get("theme", "unknown")
        truth_statement = t_data.get("statement", "")

        # Threshold gate: only established truths generate proposals
        if truth_status != "established_truth":
            return None

        if truth_conf < MIN_TRUTH_CONFIDENCE_FOR_PROPOSAL:
            return None

        if ev_count < MIN_EVIDENCE_FOR_PROPOSAL:
            return None

        # Generate belief interpretation (Constraint 2: statement must differ)
        belief_statement = self._generate_belief_statement(
            theme, truth_statement, truth_conf, ev_count, source_div
        )

        # Calculate belief confidence (Constraint 4: independent from truth confidence)
        gap = self._calculate_gap_penalty(source_div, truth_statement)
        belief_conf = round(max(truth_conf * (1 - gap), 0.0), 4)

        # Generate invalidation conditions (Constraint 3)
        invalidation = self._generate_invalidation_conditions(
            theme, truth_statement, truth_conf, source_div
        )

        # Create proposal (a cognitive boundary artifact, not a queue item)
        proposal = BeliefProposal(
            truth_id=truth_id,
            truth_statement=truth_statement,
            truth_confidence=truth_conf,
            proposed_belief_statement=belief_statement,
            proposed_confidence=belief_conf,
            evidence_ids=list(ev_ids),
            source_diversity=source_div,
            invalidation_conditions=invalidation,
            status="pending",
        )

        self._boundary.submit(proposal)
        return proposal

    # ── Proposal lifecycle management ──

    def accept_proposal(self, proposal_id: str) -> ThemeBelief | None:
        """Accept a proposal and create/update a ThemeBelief.

        This is the ONLY path from Truth to Belief.
        Delegates belief creation to BeliefLifecycleService.
        """
        proposal = self._boundary.get(proposal_id)
        if not proposal:
            raise BeliefCandidateError(f"Proposal not found: {proposal_id}")

        if proposal.status != "pending":
            raise BeliefCandidateError(
                f"Cannot accept proposal {proposal_id}: "
                f"current status is '{proposal.status}'"
            )

        # Extract theme from the associated truth
        theme = self._extract_theme_from_proposal(proposal)

        # --- Delegate to BeliefLifecycleService (Constraint 2) ---
        belief = ThemeBelief(
            name=theme,
            statement=proposal.proposed_belief_statement,
            status="hypothesis",
            confidence=proposal.proposed_confidence,
            evidence_ids=list(proposal.evidence_ids),
            origin_type="truth_derived",
            source_truth_id=proposal.truth_id,
            invalidation_conditions=[
                {"condition_text": c, "effect": "abandon"}
                for c in proposal.invalidation_conditions
            ],
        )
        result = self._lifecycle.create_hypothesis(belief)

        # Mark proposal as accepted
        self._boundary.mark_accept(proposal_id)

        return result

    def reject_proposal(self, proposal_id: str, reason: str) -> None:
        """Reject a proposal. All rejections must carry a reason."""
        self._boundary.mark_reject(proposal_id, reason)

    def expire_proposal(self, proposal_id: str) -> None:
        """Expire a proposal (e.g., if source truth was invalidated)."""
        self._boundary.mark_expire(proposal_id)

    # ── Proposal queries ──

    def pending_proposals(self) -> list[BeliefProposal]:
        return self._boundary.pending()

    def proposal_history(self, theme: str) -> list[BeliefProposal]:
        # Get all proposals for truth_ids related to this theme
        all_p = self._boundary.list()
        return [p for p in all_p if theme.lower() in p.truth_statement.lower()
                or theme.lower() in p.proposed_belief_statement.lower()]

    def summary(self) -> dict[str, Any]:
        return self._boundary.summary()

    # ── Internal helpers ──

    def _generate_belief_statement(
        self, theme: str, truth_statement: str,
        truth_conf: float, ev_count: int, source_div: int,
    ) -> str:
        """Generate a belief statement that DIFFERS from the truth statement.

        The belief expresses interpretation, not market observation.
        """
        # Three tiers based on evidence strength
        if truth_conf >= 0.80 and ev_count >= 5 and source_div >= 3:
            return f"{theme}: 多维度证据确认趋势形成，可能进入结构性扩张阶段"
        elif truth_conf >= 0.70 and ev_count >= 3 and source_div >= 2:
            return f"{theme}: 多源资金持续流入，可能进入新一轮产业周期"
        elif truth_conf >= 0.60 and ev_count >= 2:
            return f"{theme}: 资金关注度提升，可能处于早期投资阶段"
        else:
            return f"{theme}: 出现早期信号，需持续观察验证"

    def _calculate_gap_penalty(self, source_div: int, truth_statement: str) -> float:
        """Calculate gap between truth confidence and belief confidence.

        Belief confidence = Truth confidence * (1 - gap_penalty)
        """
        gap = 0.0

        # Single-dimensional evidence
        if source_div <= 1:
            gap += GAP_SINGLE_DIMENSION

        # Likely missing industry data (only capital flow observed)
        if "资金" in truth_statement and "产业" not in truth_statement:
            gap += GAP_MISSING_INDUSTRY

        # Recent-only observation (implied by single-dimensional evidence)
        if source_div <= 1:
            gap += GAP_RECENT_ONLY

        return min(gap, 0.5)  # cap at 50% gap

    def _generate_invalidation_conditions(
        self, theme: str, truth_statement: str,
        truth_conf: float, source_div: int,
    ) -> list[str]:
        """Generate conditions under which this belief would be invalidated.

        Constraint 3: Every truth_derived belief carries these.
        """
        conditions = []

        # Core: what would disprove the observed flow
        if "资金" in truth_statement:
            conditions.append(f"{theme}相关资产资金流入显著下降或逆转")

        # Reversal of the observed directional signal
        conditions.append(f"{theme}核心指标出现持续性负面信号")

        # Single source: if that source reverses
        if source_div <= 2:
            conditions.append(f"可用证据来源大幅减少或全部失效")

        # Time-based: if no confirmation within reasonable period
        conditions.append(f"后续{90}天内未出现额外产业/盈利层面确认信号")

        return conditions

    def _extract_theme_from_proposal(self, proposal: BeliefProposal) -> str:
        """Extract or infer the theme name from a proposal."""
        stmt = proposal.proposed_belief_statement
        # Theme is typically the prefix before ':'
        if ":" in stmt:
            return stmt.split(":")[0].strip()
        # Fallback: use first meaningful segment
        parts = stmt.split()
        return parts[0] if parts else proposal.truth_id
