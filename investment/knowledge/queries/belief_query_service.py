"""BeliefQueryService — read-only query layer for observing CogniEvo's cognitive state.

Sprint 1C: Cognition Query Layer.

This service answers three questions:
1. What does the system believe right now?
2. Why does it believe that?
3. What changed since yesterday?

CONSTRAINTS:
- Creates NO new Belief objects
- Modifies NO Belief objects
- Does NOT ingest or analyze data
- Read-only access to Memory Layer (Store + Service)
"""

from __future__ import annotations

from datetime import datetime, timezone, timedelta
from typing import Any

from knowledge.models.theme_belief import ThemeBelief
from knowledge.models.evidence import BeliefEvidence
from knowledge.stores.theme_belief_store import ThemeBeliefStore
from knowledge.stores.evidence_store import EvidenceStore
from knowledge.services.belief_lifecycle_service import BeliefLifecycleService


# ── Query Data Types ──

class BeliefMilestone:
    """A single milestone in a belief's evolution timeline."""
    def __init__(
        self,
        date: str,
        version: int,
        event_type: str,  # created, promoted, updated, invalidated, archived, decayed
        description: str,
        confidence_before: float | None = None,
        confidence_after: float | None = None,
        evidence_added: int = 0,
    ):
        self.date = date
        self.version = version
        self.event_type = event_type
        self.description = description
        self.confidence_before = confidence_before
        self.confidence_after = confidence_after
        self.evidence_added = evidence_added


class BeliefDelta:
    """A single change detected in a belief diff."""
    def __init__(
        self,
        type: str,  # new, increased, decreased, status_changed, archived, invalidated, new_evidence
        theme_id: str,
        name: str,
        details: str,
        before: Any = None,
        after: Any = None,
    ):
        self.type = type
        self.theme_id = theme_id
        self.name = name
        self.details = details
        self.before = before
        self.after = after


class CognitiveSnapshot:
    """A point-in-time summary of all active beliefs."""
    def __init__(
        self,
        date: str,
        active_beliefs: list[ThemeBelief],
        all_beliefs: list[ThemeBelief],
        evidence_count: int,
    ):
        self.date = date
        self.active_beliefs = sorted(
            active_beliefs,
            key=lambda b: b.confidence,
            reverse=True,
        )
        self.all_beliefs = all_beliefs
        self.evidence_count = evidence_count

    def count_by_status(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for b in self.all_beliefs:
            counts[b.status] = counts.get(b.status, 0) + 1
        return counts

    def total_beliefs(self) -> int:
        return len(self.all_beliefs)

    def active_count(self) -> int:
        return len(self.active_beliefs)

    def average_confidence(self) -> float:
        if not self.active_beliefs:
            return 0.0
        return round(
            sum(b.confidence for b in self.active_beliefs) / len(self.active_beliefs),
            2,
        )

    def format_text(self, timeline_service: BeliefTimelineQuery | None = None) -> str:
        """Format as human-readable text."""
        lines = [
            "╔═══════════════════════════════════════════════╗",
            "║     CogniEvo  Cognitive Snapshot             ║",
            f"║     Date: {self.date[:10]:<28}║",
            "╚═══════════════════════════════════════════════╝",
            "",
        ]

        if not self.active_beliefs:
            lines.append("📭 No active beliefs.")
            lines.append("")
            return "\n".join(lines)

        lines.append(f"Active Beliefs ({self.active_count()}):")
        lines.append("")

        for i, belief in enumerate(self.active_beliefs, 1):
            # Status badge
            status_badge = {
                "hypothesis": "💡",
                "validated_belief": "🔵",
                "strengthening": "🟢",
                "weakening": "🟡",
                "invalidated": "🔴",
                "archived": "⚪",
            }.get(belief.status, "❓")

            # Confidence trend
            if timeline_service:
                last_two = timeline_service.get_last_two_versions(belief.id)
                if last_two:
                    prev_conf = last_two[0]
                    curr_conf = last_two[1]
                    if curr_conf > prev_conf:
                        trend = "↑"
                    elif curr_conf < prev_conf:
                        trend = "↓"
                    else:
                        trend = "→"
                else:
                    trend = "·"
            else:
                trend = "·"

            lines.append(f"  {i}. {status_badge} {belief.name}")
            lines.append(f"     Status: {belief.status:<20} Confidence: {belief.confidence:.2f} {trend}")
            lines.append(f"     Evidence: {len(belief.evidence_ids)} piece(s)  |  Version: v{belief.version}")
            lines.append(f"     Statement: {belief.statement or '(no statement)'}")

            # Last evidence date
            if timeline_service:
                last_date = timeline_service.get_latest_evidence_date(belief)
                if last_date:
                    lines.append(f"     Last evidence: {last_date}")

            # Invalidation conditions
            if belief.invalidation_conditions:
                for cond in belief.invalidation_conditions:
                    cond_text = cond.get("condition_text", "")
                    if cond_text:
                        lines.append(f"     ⚠️  Condition: {cond_text}")
            lines.append("")

        # Summary
        status_counts = self.count_by_status()
        lines.append("─── Summary ───")
        for status in ["hypothesis", "validated_belief", "strengthening", "weakening", "invalidated", "archived"]:
            count = status_counts.get(status, 0)
            label = status.replace("_", " ").title()
            bar = "█" * count + "░" * max(0, 5 - count)
            lines.append(f"  {label:<20} {bar} {count}")
        lines.append(f"  {'Total':<20} {'─' * 6} {self.total_beliefs()}")
        lines.append(f"  {'Avg Confidence (active)':<20} {'─' * 6} {self.average_confidence():.2f}")
        lines.append(f"  {'Total Evidence':<20} {'─' * 6} {self.evidence_count}")
        lines.append("")

        return "\n".join(lines)


# ── Query Services ──

class BeliefTimelineQuery:
    """Timeline reconstruction for a single belief's evolution."""

    def __init__(
        self,
        theme_store: ThemeBeliefStore,
        evidence_store: EvidenceStore,
    ):
        self.theme_store = theme_store
        self.evidence_store = evidence_store

    def get_timeline(self, theme_id: str) -> list[BeliefMilestone]:
        """Return a chronological timeline of milestones for a belief."""
        history = self.theme_store.get_history(theme_id)
        if not history:
            return []

        milestones = []

        for i, v in enumerate(history):
            # Determine event type
            if i == 0:
                event_type = "created"
                desc = "Belief created"
            elif v.previous_status != v.new_status:
                if v.new_status == "validated_belief":
                    event_type = "promoted"
                    desc = "Hypothesis validated — sufficient evidence"
                elif v.new_status == "invalidated":
                    event_type = "invalidated"
                    desc = "Core hypothesis disproven"
                elif v.new_status == "archived":
                    event_type = "archived"
                    desc = "Belief concluded, no longer active"
                elif v.new_status == "weakening":
                    event_type = "weakened"
                    desc = "Contradictory evidence weakening conviction"
                elif v.new_status == "strengthening":
                    event_type = "strengthened"
                    desc = "New evidence strengthening conviction"
                else:
                    event_type = "status_changed"
                    desc = f"Status: {v.previous_status} → {v.new_status}"
            elif v.previous_confidence != v.new_confidence:
                if v.new_confidence < v.previous_confidence:
                    event_type = "confidence_drop"
                    desc = f"Confidence decreased ({v.previous_confidence:.2f} → {v.new_confidence:.2f})"
                else:
                    event_type = "confidence_boost"
                    desc = f"Confidence increased ({v.previous_confidence:.2f} → {v.new_confidence:.2f})"
            elif v.evidence_added:
                event_type = "evidence_added"
                desc = f"+{len(v.evidence_added)} new evidence piece(s)"
            else:
                event_type = "updated"
                desc = "Belief updated"

            evidence_count = len(v.evidence_added) if v.evidence_added else 0
            milestone = BeliefMilestone(
                date=v.timestamp[:10],
                version=v.version,
                event_type=event_type,
                description=desc,
                confidence_before=v.previous_confidence,
                confidence_after=v.new_confidence,
                evidence_added=evidence_count,
            )
            milestones.append(milestone)

        return milestones

    def format_timeline(
        self,
        theme_id: str,
        milestones: list[BeliefMilestone] | None = None,
    ) -> str:
        """Format a belief's timeline as readable text."""
        if milestones is None:
            milestones = self.get_timeline(theme_id)

        if not milestones:
            return f"Belief '{theme_id}' not found."

        theme = self.theme_store.get(theme_id)
        name = theme.name if theme else theme_id

        lines = [
            f"📌 {name}  —  Thinking Trajectory",
            f"   Current: {theme.status if theme else '?'} | Confidence: {theme.confidence if theme else '?'}",
            "",
        ]

        for m in milestones:
            # Confidence indicator
            if m.confidence_before is not None and m.confidence_after is not None:
                if m.confidence_after > m.confidence_before:
                    conf_str = f" [{m.confidence_before:.2f} → {m.confidence_after:.2f} ↑]"
                elif m.confidence_after < m.confidence_before:
                    conf_str = f" [{m.confidence_before:.2f} → {m.confidence_after:.2f} ↓]"
                else:
                    conf_str = f" [{m.confidence_after:.2f}]"
                conf_str = f"{conf_str:<20}"
            else:
                conf_str = f" {'':<20}"

            # Event icon
            icon = {
                "created": "🟢",
                "promoted": "⬆️",
                "invalidated": "🔻",
                "archived": "🔘",
                "weakened": "📉",
                "strengthened": "📈",
                "confidence_drop": "📉",
                "confidence_boost": "📈",
                "evidence_added": "📎",
                "status_changed": "🔄",
                "updated": "✏️",
            }.get(m.event_type, "•")

            evidence_str = f" +{m.evidence_added} ev" if m.evidence_added else ""
            lines.append(
                f"   [{m.date}] {icon} v{m.version}  {m.description}{evidence_str}"
            )

        return "\n".join(lines)

    def get_last_two_versions(
        self, theme_id: str
    ) -> tuple[float, float] | None:
        """Return (previous_confidence, current_confidence) from last two versions."""
        history = self.theme_store.get_history(theme_id)
        if len(history) < 2:
            return None
        return (history[-2].new_confidence, history[-1].new_confidence)

    def get_latest_evidence_date(self, belief: ThemeBelief) -> str | None:
        """Return the most recent evidence date string for a belief."""
        latest = None
        for ev_id in belief.evidence_ids:
            ev = self.evidence_store.get(ev_id)
            if ev:
                if latest is None or ev.timestamp > latest:
                    latest = ev.timestamp
        if latest:
            return latest[:10]
        return None


class BeliefSummaryQuery:
    """Aggregation and distribution queries over the cognitive state."""

    def __init__(self, theme_store: ThemeBeliefStore):
        self.theme_store = theme_store

    def status_distribution(self) -> dict[str, int]:
        """Count of beliefs per ADR-007 lifecycle status."""
        all_beliefs = self.theme_store.list()
        counts: dict[str, int] = {}
        for b in all_beliefs:
            counts[b.status] = counts.get(b.status, 0) + 1
        return counts

    def confidence_distribution(self) -> dict[str, int]:
        """Bucketed confidence distribution."""
        all_beliefs = self.theme_store.list()
        buckets = {"0.0-0.2": 0, "0.2-0.4": 0, "0.4-0.6": 0, "0.6-0.8": 0, "0.8-1.0": 0}
        for b in all_beliefs:
            c = b.confidence
            if c <= 0.2:
                buckets["0.0-0.2"] += 1
            elif c <= 0.4:
                buckets["0.2-0.4"] += 1
            elif c <= 0.6:
                buckets["0.4-0.6"] += 1
            elif c <= 0.8:
                buckets["0.6-0.8"] += 1
            else:
                buckets["0.8-1.0"] += 1
        return buckets

    def recent_changes(self, days: int = 7) -> list[dict]:
        """Beliefs updated within the last N days."""
        cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
        recent = []
        for b in self.theme_store.list():
            if b.updated_at and b.updated_at >= cutoff:
                recent.append({
                    "id": b.id,
                    "name": b.name,
                    "status": b.status,
                    "confidence": b.confidence,
                    "updated_at": b.updated_at[:10],
                    "version": b.version,
                })
        return sorted(recent, key=lambda x: x["updated_at"], reverse=True)


class BeliefDiffQuery:
    """Compute what changed between two points in time.
    
    This is the "git diff" for cognitive state. It compares the current
    belief state against a reference date (typically yesterday).
    """

    def __init__(
        self,
        theme_store: ThemeBeliefStore,
        evidence_store: EvidenceStore,
    ):
        self.theme_store = theme_store
        self.evidence_store = evidence_store

    def diff_since(
        self,
        reference_date: str,  # e.g. "2026-07-21"
    ) -> list[BeliefDelta]:
        """Compare current state against a reference date.
        
        Args:
            reference_date: ISO date string to compare against.
            
        Returns:
            Ordered list of BeliefDelta: new, increased, decreased,
            status_changed, invalidated, archived beliefs.
        """
        # Current state
        current_beliefs = {b.id: b for b in self.theme_store.list()}
        
        # Past state at reference date
        past_ids = set()
        for b_id in current_beliefs:
            past = self.theme_store.get_at_date(b_id, reference_date)
            if past is not None:
                past_ids.add(b_id)

        deltas: list[BeliefDelta] = []

        for b_id, curr in current_beliefs.items():
            past = self.theme_store.get_at_date(b_id, reference_date)

            if past is None:
                # Belief didn't exist at reference date → NEW
                deltas.append(BeliefDelta(
                    type="new",
                    theme_id=b_id,
                    name=curr.name,
                    details=f"New belief: {curr.status} at confidence {curr.confidence:.2f}",
                    after={"status": curr.status, "confidence": curr.confidence},
                ))
                continue

            # Compare confidence
            if curr.confidence > past.confidence:
                deltas.append(BeliefDelta(
                    type="increased",
                    theme_id=b_id,
                    name=curr.name,
                    details=f"Confidence: {past.confidence:.2f} → {curr.confidence:.2f} (↑{curr.confidence - past.confidence:.2f})",
                    before=past.confidence,
                    after=curr.confidence,
                ))
            elif curr.confidence < past.confidence:
                deltas.append(BeliefDelta(
                    type="decreased",
                    theme_id=b_id,
                    name=curr.name,
                    details=f"Confidence: {past.confidence:.2f} → {curr.confidence:.2f} (↓{past.confidence - curr.confidence:.2f})",
                    before=past.confidence,
                    after=curr.confidence,
                ))

            # Compare status
            if curr.status != past.status:
                deltas.append(BeliefDelta(
                    type="status_changed",
                    theme_id=b_id,
                    name=curr.name,
                    details=f"Status: {past.status} → {curr.status}",
                    before=past.status,
                    after=curr.status,
                ))

            # Compare evidence count
            new_evidence = set(curr.evidence_ids) - set(past.evidence_ids)
            if new_evidence:
                deltas.append(BeliefDelta(
                    type="new_evidence",
                    theme_id=b_id,
                    name=curr.name,
                    details=f"+{len(new_evidence)} new evidence piece(s)",
                    before=len(past.evidence_ids),
                    after=len(curr.evidence_ids),
                ))

        return deltas

    def format_diff(
        self,
        deltas: list[BeliefDelta],
        reference_date: str,
    ) -> str:
        """Format a belief diff as readable text."""
        if not deltas:
            return f"No changes since {reference_date[:10]}."

        lines = [
            "╔═══════════════════════════════════════════════╗",
            f"║     Daily Belief Change ({reference_date[:10]})           ║",
            "╚═══════════════════════════════════════════════╝",
            "",
        ]

        # Group by type
        type_order = [
            ("new", "🆕 New Beliefs"),
            ("increased", "📈 Increased Confidence"),
            ("decreased", "📉 Decreased Confidence"),
            ("status_changed", "🔄 Status Changes"),
            ("new_evidence", "📎 New Evidence"),
        ]

        for type_key, section_title in type_order:
            items = [d for d in deltas if d.type == type_key]
            if items:
                lines.append(f"{section_title}:")
                for d in items:
                    lines.append(f"  • {d.name:<30} {d.details}")
                lines.append("")

        summary = f"Total: {len(deltas)} change(s) | New: {sum(1 for d in deltas if d.type == 'new')} | ↑: {sum(1 for d in deltas if d.type == 'increased')} | ↓: {sum(1 for d in deltas if d.type == 'decreased')}"
        lines.append(summary)
        lines.append("")

        return "\n".join(lines)


class BeliefQueryService:
    """Main query facade — composes all query capabilities.
    
    This is the primary entry point for observing CogniEvo's cognitive state.
    All methods are read-only.
    """

    def __init__(
        self,
        theme_store: ThemeBeliefStore,
        evidence_store: EvidenceStore,
        lifecycle_service: BeliefLifecycleService | None = None,
    ):
        self.theme_store = theme_store
        self.evidence_store = evidence_store
        self.lifecycle_service = lifecycle_service
        self.timeline = BeliefTimelineQuery(theme_store, evidence_store)
        self.summary = BeliefSummaryQuery(theme_store)
        self.diff = BeliefDiffQuery(theme_store, evidence_store)

    # ── Cognitive Snapshot ──

    def cognitive_snapshot(self, date: str | None = None) -> CognitiveSnapshot:
        """Build a point-in-time snapshot of all beliefs.
        
        Args:
            date: Optional date string. If None, uses current state.
            
        Returns:
            CognitiveSnapshot object with formatted text and data.
        """
        if date:
            all_beliefs = self.theme_store.list_at_date(date)
        else:
            all_beliefs = self.theme_store.list()

        active_beliefs = [
            b for b in all_beliefs
            if b.status not in ("invalidated", "archived")
        ]
        evidence_count = len(self.evidence_store.list())

        return CognitiveSnapshot(
            date=date or datetime.now(timezone.utc).isoformat(),
            active_beliefs=active_beliefs,
            all_beliefs=all_beliefs,
            evidence_count=evidence_count,
        )

    # ── Timeline ──

    def belief_timeline(self, theme_id: str) -> str:
        """Full evolution timeline for a single belief."""
        milestones = self.timeline.get_timeline(theme_id)
        return self.timeline.format_timeline(theme_id, milestones)

    def narrative(self, theme_id: str) -> str:
        """Full narrative including evidence links."""
        if self.lifecycle_service:
            return self.lifecycle_service.query_narrative(theme_id)
        # Fallback if no service injected
        from knowledge.services.belief_lifecycle_service import BeliefLifecycleService
        svc = BeliefLifecycleService(self.theme_store, self.evidence_store)
        return svc.query_narrative(theme_id)

    # ── Diff ──

    def belief_diff(self, reference_date: str) -> str:
        """What changed since a reference date."""
        deltas = self.diff.diff_since(reference_date)
        return self.diff.format_diff(deltas, reference_date)

    def daily_change(self) -> str:
        """Shortcut: what changed since yesterday."""
        yesterday = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()[:10]
        return self.belief_diff(yesterday)

    # ── Raw Data ──

    def active_beliefs(self) -> list[ThemeBelief]:
        """All currently active beliefs."""
        return [
            b for b in self.theme_store.list()
            if b.status not in ("invalidated", "archived")
        ]

    def all_beliefs(self) -> list[ThemeBelief]:
        """All beliefs (including archived/invalidated)."""
        return self.theme_store.list()
