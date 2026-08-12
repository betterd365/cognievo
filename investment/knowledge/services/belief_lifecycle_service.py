"""BeliefLifecycleService — controlled lifecycle management for Belief objects.

Architectural boundary between Store (pure persistence) and Lifecycle (state management).

STORE vs SERVICE separation:
- Store: save, load, version, reconstruct. Zero lifecycle logic.
- Service: promote, invalidate, archive, decay. Calls Store underneath.

This service is NOT:
- An analysis engine (it doesn't evaluate evidence quality)
- A decision engine (it doesn't generate actions)
- An observation pipeline (it doesn't ingest data)

It IS:
- A controlled gateway for Belief state changes
- A decay scheduler for confidence without new evidence
- A validation layer for lifecycle transitions
"""

from __future__ import annotations

from datetime import datetime, timezone, timedelta
from typing import Any

from knowledge.models.theme_belief import ThemeBelief, VALID_TRANSITIONS
from knowledge.models.belief_version import BeliefVersion
from knowledge.models.evidence import BeliefEvidence
from knowledge.stores.theme_belief_store import ThemeBeliefStore
from knowledge.stores.evidence_store import EvidenceStore


# ── Default Configuration ──

class LifecycleConfig:
    """Tunable parameters for belief lifecycle behavior.
    
    These are constants for Sprint 1B. They become config-driven
    when the Learning Engine is built (Sprint 3+).
    """
    # Promotion: how much evidence is "enough" to promote?
    MIN_EVIDENCE_FOR_PROMOTION: int = 2
    
    # Promotion: confidence boost when hypothesis is validated
    PROMOTION_CONFIDENCE_FLOOR: float = 0.50
    PROMOTION_CONFIDENCE_BOOST: float = 0.15
    
    # Decay: how many days without evidence before decay starts
    DECAY_GRACE_PERIOD_DAYS: int = 30
    
    # Decay: how much confidence drops per decay tick
    DECAY_RATE_PER_TICK: float = 0.05
    
    # Decay: minimum confidence before forced review
    DECAY_MIN_CONFIDENCE: float = 0.10
    
    # Invalidation: how much to drop confidence
    INVALIDATION_CONFIDENCE_DROP: float = 0.30
    
    # Invalidation: resulting max confidence
    INVALIDATION_CONFIDENCE_MAX: float = 0.25


class BeliefLifecycleError(Exception):
    """Raised when a lifecycle operation is invalid."""
    pass


class BeliefLifecycleService:
    """Controlled lifecycle management for ThemeBelief objects.
    
    Every action produces a new BeliefVersion with a clear reason.
    The Store handles persistence; this Service handles lifecycle logic.
    """
    
    def __init__(
        self,
        theme_store: ThemeBeliefStore,
        evidence_store: EvidenceStore,
        config: LifecycleConfig | None = None,
    ):
        self.theme_store = theme_store
        self.evidence_store = evidence_store
        self.config = config or LifecycleConfig()
    
    # ── Core Actions ──
    
    def create_hypothesis(
        self,
        theme_belief: ThemeBelief,
        evidence: BeliefEvidence | None = None,
    ) -> ThemeBelief:
        """Create a new hypothesis with optional initial evidence.
        
        Args:
            theme_belief: ThemeBelief with status='hypothesis'.
            evidence: Optional initial evidence to link.
        
        Returns:
            Created ThemeBelief with version 1.
        """
        if theme_belief.status != "hypothesis":
            raise BeliefLifecycleError(
                f"create_hypothesis requires status='hypothesis', "
                f"got '{theme_belief.status}'"
            )
        
        if evidence:
            self.evidence_store.add(evidence)
            theme_belief.evidence_ids = [evidence.evidence_id]
        
        self.theme_store.create(theme_belief)
        return theme_belief
    
    def promote_hypothesis(
        self,
        theme_id: str,
        new_evidence: list[BeliefEvidence] | None = None,
        reason: str | None = None,
        _at_timestamp: str | None = None,
    ) -> ThemeBelief:
        """Promote a Hypothesis to ValidatedBelief.
        
        Prerequisites:
        - Current status must be 'hypothesis'
        - Must have >= MIN_EVIDENCE_FOR_PROMOTION pieces of evidence
        
        Effects:
        - Status: hypothesis → validated_belief
        - Confidence: boosted to at least PROMOTION_CONFIDENCE_FLOOR
        - New evidence is added before promoting
        
        Args:
            theme_id: The hypothesis to promote.
            new_evidence: Optional new evidence to attach before promotion.
            reason: Optional reason for promotion.
            
        Returns:
            Updated ThemeBelief with new version.
        """
        theme = self.theme_store.get(theme_id)
        if theme is None:
            raise BeliefLifecycleError(f"Theme '{theme_id}' not found")
        if theme.status != "hypothesis":
            raise BeliefLifecycleError(
                f"Cannot promote: status is '{theme.status}', expected 'hypothesis'"
            )
        
        # Add new evidence first
        evidence_ids = list(theme.evidence_ids)
        if new_evidence:
            for ev in new_evidence:
                self.evidence_store.add(ev)
                evidence_ids.append(ev.evidence_id)
        
        # Check minimum evidence threshold
        if len(evidence_ids) < self.config.MIN_EVIDENCE_FOR_PROMOTION:
            raise BeliefLifecycleError(
                f"Cannot promote: {len(evidence_ids)} evidence piece(s), "
                f"minimum is {self.config.MIN_EVIDENCE_FOR_PROMOTION}. "
                f"Need {self.config.MIN_EVIDENCE_FOR_PROMOTION - len(evidence_ids)} more."
            )
        
        # Calculate new confidence
        new_confidence = max(
            theme.confidence + self.config.PROMOTION_CONFIDENCE_BOOST,
            self.config.PROMOTION_CONFIDENCE_FLOOR,
        )
        
        # Execute update via Store
        return self.theme_store.update(
            theme_id,
            {
                "status": "validated_belief",
                "confidence": round(new_confidence, 2),
                "evidence_ids": evidence_ids,
            },
            _at_timestamp=_at_timestamp,
        )
    
    def update_belief(
        self,
        theme_id: str,
        changes: dict[str, Any] | None = None,
        new_evidence: list[BeliefEvidence] | None = None,
        reason: str | None = None,
        _at_timestamp: str | None = None,
    ) -> ThemeBelief:
        """Controlled update to a belief's confidence and/or evidence.
        
        This is the SAFE path for changing a belief. Use this instead of
        directly calling theme_store.update() when the change is
        lifecycle-relevant (e.g., new evidence arrives).
        
        Args:
            theme_id: The belief to update.
            changes: Allowed fields: confidence, statement, evidence_ids,
                    related_entities, invalidation_conditions.
            new_evidence: New evidence to add before updating.
            reason: Human-readable reason for the update.
            
        Returns:
            Updated ThemeBelief with new version.
        """
        theme = self.theme_store.get(theme_id)
        if theme is None:
            raise BeliefLifecycleError(f"Theme '{theme_id}' not found")
        
        changes = changes or {}
        
        # Handle new evidence
        if new_evidence:
            existing_ids = changes.get("evidence_ids", list(theme.evidence_ids))
            for ev in new_evidence:
                self.evidence_store.add(ev)
                existing_ids.append(ev.evidence_id)
            changes["evidence_ids"] = existing_ids
        
        # Apply update via Store
        return self.theme_store.update(
            theme_id, changes, _at_timestamp=_at_timestamp,
        )
    
    def invalidate_belief(
        self,
        theme_id: str,
        reason: str | None = None,
        new_evidence: list[BeliefEvidence] | None = None,
        _at_timestamp: str | None = None,
    ) -> ThemeBelief:
        """Invalidate a belief — the core hypothesis has been disproven.
        
        Effects:
        - Status → invalidated
        - Confidence drops significantly
        
        Unlike archive, invalidation means the belief was WRONG,
        not just stale. This is important for the Learning Engine:
        "What did we believe that turned out false?"
        
        Args:
            theme_id: The belief to invalidate.
            reason: Why the belief is being invalidated.
            new_evidence: Evidence showing the belief was wrong.
        """
        theme = self.theme_store.get(theme_id)
        if theme is None:
            raise BeliefLifecycleError(f"Theme '{theme_id}' not found")
        if theme.status in ("invalidated", "archived"):
            raise BeliefLifecycleError(
                f"Cannot invalidate: already '{theme.status}'"
            )
        
        # Add contradictory evidence
        evidence_ids = list(theme.evidence_ids)
        if new_evidence:
            for ev in new_evidence:
                self.evidence_store.add(ev)
                evidence_ids.append(ev.evidence_id)
        
        # Calculate new confidence (drop significantly)
        new_confidence = min(
            theme.confidence - self.config.INVALIDATION_CONFIDENCE_DROP,
            self.config.INVALIDATION_CONFIDENCE_MAX,
        )
        new_confidence = max(new_confidence, 0.0)
        
        return self.theme_store.update(
            theme_id,
            {
                "status": "invalidated",
                "confidence": round(new_confidence, 2),
                "evidence_ids": evidence_ids,
            },
            _at_timestamp=_at_timestamp,
        )
    
    def archive_belief(
        self,
        theme_id: str,
        reason: str | None = None,
        _at_timestamp: str | None = None,
    ) -> ThemeBelief:
        """Archive a belief. Still queryable but no longer active.
        
        Unlike invalidation, archiving is neutral — the belief may
        have been correct but is no longer relevant, or it's been
        superseded by a new belief.
        
        Args:
            theme_id: The belief to archive.
            reason: Why the belief is being archived.
        """
        theme = self.theme_store.get(theme_id)
        if theme is None:
            raise BeliefLifecycleError(f"Theme '{theme_id}' not found")
        if theme.status == "archived":
            raise BeliefLifecycleError("Already archived")
        
        return self.theme_store.archive(theme_id, _at_timestamp=_at_timestamp)
    
    def query_belief_history(
        self,
        theme_id: str,
    ) -> list[BeliefVersion]:
        """Return full version history for a belief.
        
        Delegates to Store. Service layer provides consistent access.
        """
        return self.theme_store.get_history(theme_id)
    
    def get_belief_at_date(
        self,
        theme_id: str,
        date_str: str,
    ) -> ThemeBelief | None:
        """Reconstruct a belief as it existed at a specific date."""
        return self.theme_store.get_at_date(theme_id, date_str)
    
    def list_active_beliefs(self) -> list[ThemeBelief]:
        """List all non-archived, non-invalidated beliefs."""
        return self.theme_store.list_by_statuses(
            ["hypothesis", "validated_belief", "strengthening", "weakening"]
        )
    
    def query_narrative(
        self,
        theme_id: str,
    ) -> str:
        """Generate a human-readable narrative of a belief's evolution.
        
        This is a QUERY operation — it reads, analyzes nothing.
        It strings together versions and evidence into a story.
        """
        theme = self.theme_store.get(theme_id)
        if theme is None:
            return f"Belief '{theme_id}' not found."
        
        history = self.theme_store.get_history(theme_id)
        evidence_list = self.evidence_store.list_by_target("theme", theme_id)
        
        lines = [
            f"📌 {theme.name}",
            f"   Status: {theme.status} | Confidence: {theme.confidence}",
            f"   Statement: {theme.statement}",
            f"   Created: {history[0].timestamp[:10] if history else '?'}",
            "",
            "📖 Evolution:",
        ]
        
        for v in history:
            changes = []
            if v.previous_confidence is not None and v.previous_confidence != v.new_confidence:
                direction = "↑" if v.new_confidence > v.previous_confidence else "↓"
                changes.append(
                    f"confidence {v.previous_confidence} → {v.new_confidence} {direction}"
                )
            if v.previous_status is not None and v.previous_status != v.new_status:
                changes.append(
                    f"status {v.previous_status} → {v.new_status}"
                )
            if v.evidence_added:
                changes.append(f"+{len(v.evidence_added)} evidence")
            
            if changes:
                lines.append(
                    f"   [{v.timestamp[:10]}] v{v.version}: {', '.join(changes)}"
                )
            else:
                lines.append(f"   [{v.timestamp[:10]}] v{v.version}: (created)")
        
        lines.append("")
        lines.append("🔗 Linked Evidence:")
        for ev in evidence_list:
            impact_symbol = {
                "positive": "✅", "negative": "⚠️", "neutral": "ℹ️"
            }.get(ev.impact, "ℹ️")
            lines.append(
                f"   {impact_symbol} [{ev.evidence_id}] "
                f"({ev.source}) {ev.content[:60]}... "
                f"at {ev.timestamp[:10]}"
            )
        
        return "\n".join(lines)
    
    def get_belief_status_summary(self) -> list[dict]:
        """Return a compact status summary of all beliefs.
        
        Query only — no analysis, no scoring, no ranking.
        Returns raw data for caller to interpret.
        """
        results = []
        for belief in self.theme_store.list():
            results.append({
                "id": belief.id,
                "name": belief.name,
                "status": belief.status,
                "confidence": belief.confidence,
                "version": belief.version,
                "updated_at": belief.updated_at,
                "evidence_count": len(belief.evidence_ids),
            })
        return results
    
    def belief_decay_tick(
        self,
        reference_date: str | None = None,
        dry_run: bool = False,
    ) -> list[dict]:
        """Apply time-based confidence decay to beliefs without recent evidence.
        
        This is the cognitive equivalent of "what you don't update,
        you slowly stop believing." A belief with no new evidence for
        DECAY_GRACE_PERIOD_DAYS days loses DECAY_RATE_PER_TICK confidence.
        
        This is NOT automated — it's a scheduled tick that the system
        operator can fire. The decision to decay is made by the Service,
        but the belief still exists and can be strengthened by new evidence.
        
        Args:
            reference_date: ISO date string to calculate decay from
                          (default: now). Used for testing.
            dry_run: If True, report what WOULD happen without applying.
            
        Returns:
            List of decay events with their details.
        """
        ref = datetime.fromisoformat(reference_date) if reference_date else datetime.now(timezone.utc)
        decay_events = []
        
        active_beliefs = self.list_active_beliefs()
        for belief in active_beliefs:
            # Find the most recent evidence timestamp
            latest_evidence_date = self._get_latest_evidence_date(belief)
            if latest_evidence_date is None:
                # No evidence at all — use creation date
                latest_evidence_date = datetime.fromisoformat(belief.created_at)
            
            days_since_evidence = (ref - latest_evidence_date).days
            if days_since_evidence < self.config.DECAY_GRACE_PERIOD_DAYS:
                continue  # Within grace period, no decay
            
            # Days beyond grace period
            overdue_days = days_since_evidence - self.config.DECAY_GRACE_PERIOD_DAYS
            decay_ticks = max(1, overdue_days // 30)  # 1 tick per additional 30 days
            total_decay = decay_ticks * self.config.DECAY_RATE_PER_TICK
            
            new_confidence = max(
                belief.confidence - total_decay,
                self.config.DECAY_MIN_CONFIDENCE,
            )
            
            event = {
                "theme_id": belief.id,
                "name": belief.name,
                "current_confidence": belief.confidence,
                "new_confidence": round(new_confidence, 2),
                "days_since_evidence": days_since_evidence,
                "decay_ticks": decay_ticks,
                "total_decay": round(total_decay, 2),
                "reason": f"No new evidence for {days_since_evidence} days",
            }
            
            if not dry_run and new_confidence < belief.confidence:
                # Apply the decay
                self.theme_store.update(belief.id, {
                    "confidence": round(new_confidence, 2),
                }, _at_timestamp=ref.isoformat())
                event["applied"] = True
            else:
                event["applied"] = False
            
            decay_events.append(event)
        
        return decay_events
    
    def _get_latest_evidence_date(
        self, belief: ThemeBelief
    ) -> datetime | None:
        """Find the newest evidence timestamp for a belief."""
        latest = None
        for ev_id in belief.evidence_ids:
            ev = self.evidence_store.get(ev_id)
            if ev:
                ev_date = datetime.fromisoformat(ev.timestamp)
                if latest is None or ev_date > latest:
                    latest = ev_date
        return latest
