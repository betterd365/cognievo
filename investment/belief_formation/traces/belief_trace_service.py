"""BeliefTraceService — complete cognitive trace from Belief back to Observations.

Traces the question:
  "Why do you believe X?"
  → Because Truth T001 was accepted (conf 0.74)
  → Which was supported by Evidence E001, E002, E003
  → Which came from Observations (龙虎榜, ETF, 北向)

This is the core differentiator of CogniEvo: the system can explain
HOW it formed a belief, not just WHAT it believes.
"""

from __future__ import annotations

from typing import Any

from belief_formation.models.belief_proposal import BeliefProposal
from belief_formation.queues.truth_belief_boundary import TruthBeliefBoundary
from knowledge.stores.theme_belief_store import ThemeBeliefStore
from knowledge.stores.evidence_store import EvidenceStore as KnowledgeEvidenceStore


class BeliefTraceService:
    """Read-only trace from Belief back to Observations."""

    def __init__(
        self,
        belief_store: ThemeBeliefStore,
        boundary: TruthBeliefBoundary,
        evidence_store: KnowledgeEvidenceStore,
        # External stores for cross-layer trace
        truth_store: Any | None = None,
    ):
        self._belief_store = belief_store
        self._boundary = boundary
        self._evidence_store = evidence_store
        self._truth_store = truth_store

    def trace_belief(self, belief_id: str) -> dict[str, Any]:
        """Full trace: Belief → Proposal → Truth → Evidence → Observations.

        Returns a structured dict with all layers.
        """
        belief = self._belief_store.get(belief_id)
        if not belief:
            return {"error": f"Belief not found: {belief_id}"}

        result = {
            "belief": self._belief_summary(belief),
            "proposal": None,
            "truth": None,
            "evidence": [],
            "trace_complete": False,
        }

        # Check if truth-derived
        if belief.origin_type != "truth_derived" or not belief.source_truth_id:
            result["note"] = f"Not truth-derived (origin: {belief.origin_type})"
            result["trace_complete"] = True
            return result

        # Find the proposal (by truth_id)
        truth_id = belief.source_truth_id
        proposals = self._boundary.list({"truth_id": truth_id})
        if proposals:
            accepted = [p for p in proposals if p.status == "accepted"]
            result["proposal"] = self._proposal_summary(
                accepted[0] if accepted else proposals[-1]
            )

        # Find the truth (if truth_store is available)
        if self._truth_store:
            truth = self._truth_store.get(truth_id)
            if truth:
                result["truth"] = self._truth_summary(truth)
                result["trace_complete"] = True

        # Find supporting evidence
        if belief.evidence_ids:
            ev_list = []
            for ev_id in belief.evidence_ids:
                ev = self._evidence_store.get(ev_id)
                if ev:
                    ev_list.append(self._evidence_summary(ev))
            result["evidence"] = ev_list

        return result

    def trace_truth(self, truth_id: str) -> dict[str, Any]:
        """Which beliefs/proposals came from a specific truth."""
        proposals = self._boundary.list({"truth_id": truth_id})
        beliefs = []
        for p in proposals:
            if p.status == "accepted":
                # Find beliefs with this truth_id
                for b in self._belief_store.list():
                    if b.source_truth_id == truth_id:
                        beliefs.append(self._belief_summary(b))

        return {
            "truth_id": truth_id,
            "proposals": [self._proposal_summary(p) for p in proposals],
            "resulting_beliefs": beliefs,
            "proposal_count": len(proposals),
            "belief_count": len(beliefs),
        }

    def trace_theme(self, theme: str) -> dict[str, Any]:
        """Full cognitive trace for a theme."""
        # Find beliefs for this theme
        all_beliefs = self._belief_store.list()
        theme_beliefs = [b for b in all_beliefs
                         if b.name and theme.lower() in b.name.lower()]

        traces = []
        for b in theme_beliefs:
            t = self.trace_belief(b.id)
            if "error" not in t:
                traces.append(t)

        return {
            "theme": theme,
            "belief_count": len(theme_beliefs),
            "traces": traces,
        }

    def format_cognitive_explanation(self, belief_id: str) -> str:
        """Human-readable explanation of why the system believes something."""
        trace = self.trace_belief(belief_id)

        if "error" in trace:
            return f"⚠️ {trace['error']}"

        belief = trace["belief"]
        lines = [
            f"🧠 认知追踪: {belief['statement']}",
            f"   置信度: {belief['confidence']:.2f}",
            f"   状态: {belief['status']}",
            f"   来源: {belief['origin_type']}",
            "",
        ]

        if trace.get("proposal"):
            p = trace["proposal"]
            lines.append(f"📋 转换: 事实 → 认知提案")
            lines.append(f"   提出: {p['belief_statement']}")
            lines.append(f"   事实置信度: {p['truth_conf']:.2f} → 信念置信度: {p['belief_conf']:.2f}")
            lines.append(f"   状态: {p['status']}")
            lines.append("")

        if trace.get("truth"):
            t = trace["truth"]
            lines.append(f"📊 事实判断: {t['statement']}")
            lines.append(f"   证据强度: {t['confidence']:.2f}")
            lines.append(f"   证据数: {t['evidence_count']} (来源: {t['source_diversity']}个)")
            lines.append("")

        if trace.get("evidence"):
            lines.append(f"📎 支持证据 ({len(trace['evidence'])} 条):")
            for ev in trace["evidence"]:
                lines.append(f"   • [{ev['evidence_type']}] {ev['statement'][:40]} (impact: {ev['impact']})")
            lines.append("")

        if belief.get("invalidation_conditions"):
            lines.append(f"⚡ 失效条件:")
            for cond in belief["invalidation_conditions"]:
                if isinstance(cond, dict):
                    lines.append(f"   • {cond.get('condition_text', str(cond))}")
                elif isinstance(cond, str):
                    lines.append(f"   • {cond}")

        return "\n".join(lines)

    # ── Summaries ──

    def _belief_summary(self, belief: Any) -> dict[str, Any]:
        return {
            "id": getattr(belief, "id", "?"),
            "statement": getattr(belief, "statement", ""),
            "confidence": getattr(belief, "confidence", 0.0),
            "status": getattr(belief, "status", "?"),
            "origin_type": getattr(belief, "origin_type", "?"),
            "source_truth_id": getattr(belief, "source_truth_id", None),
            "invalidation_conditions": getattr(belief, "invalidation_conditions", []),
        }

    def _proposal_summary(self, proposal: BeliefProposal) -> dict[str, Any]:
        return {
            "id": proposal.id,
            "truth_conf": proposal.truth_confidence,
            "belief_conf": proposal.proposed_confidence,
            "truth_statement": proposal.truth_statement,
            "belief_statement": proposal.proposed_belief_statement,
            "status": proposal.status,
            "evidence_ids": proposal.evidence_ids,
            "invalidation_conditions": proposal.invalidation_conditions,
        }

    def _truth_summary(self, truth: Any) -> dict[str, Any]:
        d = truth.to_dict() if hasattr(truth, "to_dict") else {}
        return {
            "id": d.get("id", "?"),
            "statement": d.get("statement", ""),
            "status": d.get("status", "?"),
            "confidence": d.get("confidence", 0.0),
            "evidence_count": d.get("evidence_count", 0),
            "source_diversity": d.get("source_diversity", 0),
        }

    def _evidence_summary(self, evidence: Any) -> dict[str, Any]:
        d = evidence.to_dict() if hasattr(evidence, "to_dict") else {}
        return {
            "id": d.get("id", "?"),
            "evidence_type": d.get("evidence_type", "?"),
            "statement": d.get("statement", ""),
            "impact": d.get("impact", "?"),
            "timestamp": d.get("timestamp", ""),
        }
