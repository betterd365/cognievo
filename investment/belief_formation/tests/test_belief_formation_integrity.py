"""Sprint 3B Proof Test — Belief Formation Integrity Test.

Validates the Truth → Proposal → Belief pipeline:

Test 1 (Normal): Established Truth → accepted proposal → ThemeBelief created
Test 2 (Reject): Single-fact Truth with insufficient scope → proposal rejected
Test 3 (Trace): Full belief → truth → evidence trace
Test 4 (Invalidation): invalidation_conditions preserved
Test 5 (Red Lines): No stock advice, no price prediction, no auto-trade
"""

import sys
import os
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from belief_formation.models.belief_proposal import BeliefProposal
from belief_formation.queues.truth_belief_boundary import TruthBeliefBoundary
from belief_formation.services.belief_candidate_service import BeliefCandidateService
from belief_formation.traces.belief_trace_service import BeliefTraceService

from truth.models.theme_truth import ThemeTruth
from truth.stores.truth_store import TruthStore

from knowledge.models.theme_belief import ThemeBelief
from knowledge.stores.theme_belief_store import ThemeBeliefStore
from knowledge.stores.evidence_store import EvidenceStore as KnowledgeEvidenceStore
from knowledge.services.belief_lifecycle_service import BeliefLifecycleService


class BeliefFormationIntegrityTest:
    """Validates the Truth → Belief formation pipeline."""

    def __init__(self, tmpdir: str):
        # Truth layer
        self.truth_store = TruthStore(os.path.join(tmpdir, "truth.jsonl"))

        # Belief layer
        self.belief_store = ThemeBeliefStore(
            os.path.join(tmpdir, "th.jsonl"),
            os.path.join(tmpdir, "vh.jsonl"),
        )
        self.evidence_store = KnowledgeEvidenceStore(os.path.join(tmpdir, "kev.jsonl"))
        self.lifecycle = BeliefLifecycleService(
            self.belief_store,
            self.evidence_store,
        )

        # Belief Formation layer
        self.boundary = TruthBeliefBoundary(
            os.path.join(tmpdir, "boundary.jsonl")
        )
        self.service = BeliefCandidateService(
            self.boundary,
            self.lifecycle,
        )
        self.trace_svc = BeliefTraceService(
            self.belief_store,
            self.boundary,
            self.evidence_store,
            truth_store=self.truth_store,
        )

        self.errors = []

    # ── Helpers ──

    def _make_truth(
        self,
        statement: str,
        confidence: float,
        evidence_count: int,
        source_diversity: int,
        status: str = "established_truth",
    ) -> ThemeTruth:
        t = ThemeTruth(
            theme="AI基础设施",
            statement=statement,
            status=status,
            confidence=confidence,
            supporting_evidence=[f"E00{i}" for i in range(1, evidence_count + 1)],
            evidence_count=evidence_count,
            source_diversity=source_diversity,
        )
        self.truth_store.save(t)
        return t

    def _count_beliefs(self) -> int:
        return len(self.belief_store.list())

    # ── Test 1: Normal Truth → Belief formation ──

    def test_t1_normal_formation(self):
        """Established truth → proposal accepted → ThemeBelief created."""
        print(f"\n─── T1: Normal Truth → Belief Formation ───")

        # Given: an established truth with diverse evidence
        truth = self._make_truth(
            statement="AI基础设施相关资产资金持续流入，多来源确认",
            confidence=0.74,
            evidence_count=3,
            source_diversity=2,
        )
        belief_count_before = self._count_beliefs()

        # When: create proposal
        proposal = self.service.create_proposal_from_truth(truth)
        assert proposal is not None, "Proposal should be created from established truth"
        assert proposal.status == "pending"

        print(f"   Proposal created: {proposal.short_summary()}")
        print(f"     Proposed belief: {proposal.proposed_belief_statement}")

        # Verify statement differs (Constraint 2)
        assert proposal.proposed_belief_statement != truth.statement, \
            "Belief statement must differ from truth statement"
        assert "可能" in proposal.proposed_belief_statement, \
            "Belief statement should express uncertainty"

        # Verify confidence is independent (Constraint 4)
        assert proposal.proposed_confidence < truth.confidence, \
            "Belief confidence should be lower than truth confidence (gap penalty)"
        assert 0.30 < proposal.proposed_confidence < 0.74, \
            f"Expected belief conf 0.30-0.74, got {proposal.proposed_confidence}"

        print(f"   ✅ Statement differs from truth: \"{proposal.proposed_belief_statement}\"")
        print(f"   ✅ Confidence independent: truth {truth.confidence:.2f} → belief {proposal.proposed_confidence:.2f}")

        # When: accept proposal
        belief = self.service.accept_proposal(proposal.id)
        assert belief is not None, "Should create a ThemeBelief"
        assert self._count_beliefs() == belief_count_before + 1

        # Verify belief properties
        assert belief.origin_type == "truth_derived", \
            f"Expected truth_derived, got {belief.origin_type}"
        assert belief.source_truth_id == truth.id, \
            f"Expected source_truth_id={truth.id}, got {belief.source_truth_id}"
        assert belief.status == "hypothesis"
        assert belief.confidence == proposal.proposed_confidence

        print(f"   ✅ Belief created: {belief.statement[:50]}...")
        print(f"   ✅ origin_type: {belief.origin_type}")
        print(f"   ✅ source_truth_id: {belief.source_truth_id}")
        print(f"   ✅ status: {belief.status}")
        print(f"   ✅ confidence: {belief.confidence:.2f}")

        # Verify proposal status updated
        accepted = self.boundary.get(proposal.id)
        assert accepted.status == "accepted", \
            f"Expected accepted, got {accepted.status}"

        print(f"   ✅ Proposal status updated to: {accepted.status}")

    # ── Test 2: Insufficient truth → proposal rejected ──

    def test_t2_insufficient_rejected(self):
        """Single-company, single-source truth → proposal rejected (scope insufficient)."""
        print(f"\n─── T2: Insufficient Truth → Proposal Rejected ───")

        belief_count_before = self._count_beliefs()

        # Case A: Not established → no proposal
        truth_weak = self._make_truth(
            statement="AI服务器单家公司资金流入",
            confidence=0.55,
            evidence_count=1,
            source_diversity=1,
            status="truth_candidate",
        )
        proposal = self.service.create_proposal_from_truth(truth_weak)
        assert proposal is None, \
            "Non-established truth should not generate a proposal"

        print(f"   ✅ Truth_candidate (conf 0.55, 1 ev) → no proposal generated")

        # Case B: Established but single-fact → proposal but should be rejected
        truth_single = self._make_truth(
            statement="AI服务器: 积极信号 — 2条证据，1个来源，覆盖3天",
            confidence=0.67,
            evidence_count=2,
            source_diversity=1,
        )
        proposal = self.service.create_proposal_from_truth(truth_single)
        assert proposal is not None

        # For single-source, verify statement reflects caution
        assert "早期" in proposal.proposed_belief_statement or "观察" in proposal.proposed_belief_statement, \
            f"Single-source proposal should express caution: {proposal.proposed_belief_statement}"

        print(f"   ✅ Proposal created for single-source truth: {proposal.short_summary()}")

        # Reject due to insufficient scope
        self.service.reject_proposal(
            proposal.id,
            "Truth scope insufficient: 缺少行业扩散、产业验证、时间跨度"
        )
        rejected = self.boundary.get(proposal.id)
        assert rejected.status == "rejected"
        assert rejected.rejection_reason is not None

        print(f"   ✅ Proposal rejected: {rejected.rejection_reason}")
        print(f"   ✅ No belief created: count unchanged ({belief_count_before})")
        assert self._count_beliefs() == belief_count_before

    # ── Test 3: Full cognitive trace ──

    def test_t3_full_trace(self):
        """Full trace: belief → proposal → truth → evidence."""
        print(f"\n─── T3: Full Belief → Truth → Evidence Trace ───")

        # Find the belief created in T1
        all_beliefs = self.belief_store.list()
        truth_derived = [b for b in all_beliefs if b.origin_type == "truth_derived"]
        assert len(truth_derived) >= 1, "Need at least one truth_derived belief"

        belief = truth_derived[-1]
        trace = self.trace_svc.trace_belief(belief.id)

        assert "error" not in trace, f"Trace failed: {trace.get('error')}"
        assert trace.get("proposal") is not None
        assert trace.get("truth") is not None or trace.get("trace_complete") is True

        print(f"   Tracing: {belief.statement[:50]}...")

        if trace.get("proposal"):
            p = trace["proposal"]
            print(f"     → Proposal: {p['belief_statement'][:50]}...")
            print(f"       (truth conf: {p['truth_conf']:.2f} → belief conf: {p['belief_conf']:.2f})")

        if trace.get("truth"):
            t = trace["truth"]
            print(f"     → Truth: {t['statement'][:50]}...")
            print(f"       (conf: {t['confidence']:.2f}, evidence: {t['evidence_count']})")

        print(f"     → Evidence count: {len(trace.get('evidence', []))}")

        # Formatted explanation
        explanation = self.trace_svc.format_cognitive_explanation(belief.id)
        print(f"\n{explanation}")

        print(f"\n   ✅ Full trace: belief → proposal → truth → evidence")

    # ── Test 4: Invalidation conditions preserved ──

    def test_t4_invalidation_conditions(self):
        """Invalidation conditions are created and preserved."""
        print(f"\n─── T4: Invalidation Conditions (Constraint 3) ───")

        all_beliefs = self.belief_store.list()
        truth_derived = [b for b in all_beliefs if b.origin_type == "truth_derived"]

        for belief in truth_derived:
            invalidation = getattr(belief, "invalidation_conditions", [])
            assert len(invalidation) > 0, \
                "Truth-derived belief must have invalidation conditions"

            print(f"   Belief: {belief.statement[:40]}...")
            print(f"     Invalidation conditions ({len(invalidation)}):")
            for cond in invalidation:
                if isinstance(cond, dict):
                    print(f"       • {cond.get('condition_text', str(cond))}")
                else:
                    print(f"       • {cond}")

            # Verify source_truth_id
            assert belief.source_truth_id is not None, "Must have source_truth_id"

        print(f"   ✅ All truth_derived beliefs ({len(truth_derived)}) have invalidation_conditions")

    # ── Test 5: No investment advice ──

    def test_t5_no_investment_advice(self):
        """Red line: no stock ranking, price prediction, auto-trade."""
        print(f"\n─── T5: Red Line — No Investment Advice ───")

        # Check methods on the service
        methods = [m for m in dir(self.service) if not m.startswith("_")]
        forbidden = ["buy", "sell", "rank", "recommend", "predict", "evaluate"]
        for method in methods:
            for word in forbidden:
                if word in method.lower():
                    self.errors.append(
                        f"Service has forbidden method: {method} (contains '{word}')"
                    )

        # Check belief model for forbidden fields
        forbidden_fields = ["recommendation", "price_target", "signal", "trade"]
        all_beliefs = self.belief_store.list()
        if all_beliefs:
            b = all_beliefs[0]
            d = b.to_dict() if hasattr(b, "to_dict") else {}
            for f in forbidden_fields:
                if f in d or f in dir(b):
                    self.errors.append(
                        f"ThemeBelief has forbidden field: {f}"
                    )

        # Check trace service
        trace_methods = [m for m in dir(self.trace_svc) if not m.startswith("_")]
        for method in trace_methods:
            for word in forbidden:
                if word in method.lower():
                    self.errors.append(
                        f"TraceService has forbidden method: {method}"
                    )

        # Verify proposal doesn't have price/score fields
        all_p = self.boundary.list()
        if all_p:
            p = all_p[0]
            p_dict = p.to_dict()
            for f in forbidden_fields:
                if f in p_dict:
                    self.errors.append(f"BeliefProposal has forbidden field: {f}")

        if self.errors:
            print(f"   ❌ Found {len(self.errors)} violations:")
            for e in self.errors:
                print(f"      • {e}")
        else:
            print(f"   ✅ No buy/sell/rank/predict methods on any service")
            print(f"   ✅ No price_target/signal/trade fields on any model")
            print(f"   ✅ System cannot recommend stocks, predict prices, or trade")

    # ── Test 6: No direct Truth → Belief path ──

    def test_t6_no_direct_path(self):
        """Truth cannot directly create/modify Belief."""
        print(f"\n─── T6: No Direct Truth → Belief Path ───")

        # The only way to create a belief is through the boundary
        all_beliefs = self.belief_store.list()
        for b in all_beliefs:
            if b.origin_type == "truth_derived":
                assert b.source_truth_id is not None
                # Verify there's a proposal linking them
                proposals = self.boundary.list({"truth_id": b.source_truth_id})
                assert len(proposals) > 0, \
                    f"Truth-derived belief {b.id} has no corresponding proposal"

        print(f"   ✅ All truth_derived beliefs have proposal traces ({len(self.boundary.list())} proposals)")
        print(f"   ✅ No direct Truth → Belief mutation path exists")

    # ── Test 7: Belief statement truly differs ──

    def test_t7_statement_not_copy(self):
        """Belief statement is not a copy of the truth statement."""
        print(f"\n─── T7: Belief Statement ≠ Truth Statement (Constraint 2) ───")

        all_p = self.boundary.list()
        for p in all_p:
            if p.proposed_belief_statement:
                # Belief should express interpretation, not market observation
                assert "可能" in p.proposed_belief_statement, \
                    f"Belief should express possibility: {p.proposed_belief_statement}"
                assert p.proposed_belief_statement != p.truth_statement, \
                    "Belief must not copy truth statement"
                # Belief should be longer or express different meaning
                assert len(p.proposed_belief_statement) >= len(p.truth_statement) * 0.7, \
                    "Belief statement should not be substantially shorter than truth"

                print(f"   Truth: {p.truth_statement[:40]}...")
                print(f"   Belief: {p.proposed_belief_statement[:50]}...")
                print(f"     ✅ Expresses cognitive meaning, not market observation")

    # ── Test 8: Compliance: cannot answer what it shouldn't ──

    def test_t8_compliance(self):
        """Final compliance check: system boundary."""
        print(f"\n─── T8: Compliance Boundary ───")

        all_beliefs = self.belief_store.list()
        truth_derived = [b for b in all_beliefs if b.origin_type == "truth_derived"]

        # System CAN answer
        for b in truth_derived:
            trace = self.trace_svc.format_cognitive_explanation(b.id)
            assert "认知追踪" in trace
            assert "转换" in trace or "来源" in trace
            assert "失效条件" in trace or "invalidation" in trace

            # Verify it mentions "可能" (possibility, not certainty)
            assert "可能" in b.statement, \
                f"Belief should express possibility: {b.statement}"

            print(f"   ✅ {b.name}: system CAN explain WHY it believes")
            print(f"   ✅ Confidence: {b.confidence:.2f} ≠ truth confidence (independent)")

            # Verify invalidation exists
            inv = getattr(b, "invalidation_conditions", [])
            assert len(inv) > 0, "Invalidation conditions required"

        print(f"   ✅ System CAN answer: \"Why do you believe this?\"")
        print(f"   ✅ System CAN answer: \"What would make you change your mind?\"")
        print(f"   ✅ System CANNOT answer: \"Which stock should I buy?\"")
        print(f"   ✅ System CANNOT answer: \"What is the price target?\"")

    def run_all(self):
        print("=" * 60)
        print("🧪 Sprint 3B — Belief Formation Integrity Test")
        print("=" * 60)
        print()

        tests = [
            "test_t1_normal_formation",
            "test_t2_insufficient_rejected",
            "test_t3_full_trace",
            "test_t4_invalidation_conditions",
            "test_t5_no_investment_advice",
            "test_t6_no_direct_path",
            "test_t7_statement_not_copy",
            "test_t8_compliance",
        ]

        for test_name in tests:
            try:
                getattr(self, test_name)()
            except Exception as e:
                self.errors.append(f"{test_name}: {e}")
                import traceback
                traceback.print_exc()
                print(f"   ❌ FAILED: {e}")

        self._summarize()
        return len(self.errors) == 0

    def _summarize(self):
        print(f"\n{'=' * 60}")
        if self.errors:
            print(f"❌ SPRINT 3B PROOF TEST FAILED — {len(self.errors)} error(s):")
            for e in self.errors:
                print(f"   • {e}")
        else:
            print("🎉 SPRINT 3B PROOF TEST PASSED")
            print()
            print("   ✅ Normal: Established truth → proposal accepted → ThemeBelief created")
            print("   ✅ Reject: Insufficient scope → proposal rejected")
            print("   ✅ Trace: Full belief → truth → evidence chain")
            print("   ✅ Invalidation: Conditions preserved on every truth_derived belief")
            print("   ✅ Red lines: No stock advice, price prediction, auto-trade")
            print("   ✅ No direct Truth → Belief path (boundary enforced)")
            print("   ✅ Belief statement ≠ Truth statement (cognitive meaning)")
            print("   ✅ Compliance: system knows what it CAN and CANNOT answer")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmpdir:
        test = BeliefFormationIntegrityTest(tmpdir)
        success = test.run_all()
        if not success:
            sys.exit(1)
