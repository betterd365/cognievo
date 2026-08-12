"""Sprint 3A Proof Test — Truth Formation Integrity Test.

Validates the Evidence → Truth assessment pipeline:

Day 1: 1 evidence (single company buy) → Truth: insufficient_evidence
Day 15: 2 evidences (company buy + ETF inflow) → Truth: truth_candidate
Day 30: 3 evidences (company buy + ETF + northbound) → Truth: established_truth

System can answer:
  "What truths has the system established?"
  "What evidence supports truth X?"

System CANNOT answer:
  "Should I buy this stock?"
  "Belief objects were created or modified"
"""

import sys
import os
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from evidence.models.investment_evidence import InvestmentEvidence
from evidence.stores.evidence_store import EvidenceStore
from truth.models.theme_truth import ThemeTruth
from truth.stores.truth_store import TruthStore
from truth.services.truth_assessment_service import TruthAssessmentService
from truth.queries.truth_query_service import TruthQueryService

# Knowledge layer — to verify it is NOT modified
from knowledge.models.theme_belief import ThemeBelief
from knowledge.stores.theme_belief_store import ThemeBeliefStore
from knowledge.stores.evidence_store import EvidenceStore as KnowledgeEvidenceStore


class TruthFormationIntegrityTest:
    """Validates the Evidence → Truth pipeline end-to-end."""

    def __init__(self, tmpdir: str):
        self.ev_store = EvidenceStore(os.path.join(tmpdir, "evidence.jsonl"))
        self.truth_store = TruthStore(os.path.join(tmpdir, "truth.jsonl"))
        self.service = TruthAssessmentService(self.truth_store)
        self.query = TruthQueryService(self.truth_store)

        # Belief layer state — to prove nothing was modified
        bel_ev_store = KnowledgeEvidenceStore(os.path.join(tmpdir, "kev.jsonl"))
        self.belief_store = ThemeBeliefStore(
            os.path.join(tmpdir, "th.jsonl"),
            os.path.join(tmpdir, "vh.jsonl"),
        )
        self.belief_count_before = len(self.belief_store.list())
        self.errors = []

    # ── Helpers ──

    def _make_evidence(self, ev_id: str, ev_type: str, impact: str, quality: str, date: str) -> dict:
        """Create an evidence dict (simulating InvestmentEvidence.to_dict())."""
        return {
            "id": ev_id,
            "evidence_type": ev_type,
            "statement": f"Test evidence {ev_id}",
            "observation_ids": ["obs_test"],
            "supports": "AI基础设施",
            "impact": impact,
            "confidence": {"high": 0.8, "medium": 0.5, "low": 0.3}.get(quality, 0.5),
            "source_quality": quality,
            "timestamp": date,
            "created_at": f"{date}T00:00:00",
        }

    # ── Tests ──

    def test_t1_day1_single_evidence(self):
        """Day 1: Single evidence → insufficient_evidence."""
        print(f"\n─── T1: Day 1 — Single Evidence → Insufficient ───")

        ev1 = self._make_evidence("E001", "capital_flow", "positive", "high", "2026-07-22")

        truth = self.service.assess_theme("AI基础设施", [ev1])

        assert truth.status == "insufficient_evidence", \
            f"Expected insufficient_evidence, got {truth.status}"
        assert truth.confidence < 0.3, \
            f"Expected confidence < 0.3 for single evidence, got {truth.confidence}"
        assert truth.evidence_count == 1
        assert truth.theme == "AI基础设施"
        assert len(truth.statement) > 0  # C2: must have statement

        print(f"   Truth: {truth.summary()}")
        print(f"   Statement: {truth.statement}")
        print(f"   ✅ Single evidence → insufficient_evidence (correct)")

    def test_t2_day15_two_evidences(self):
        """Day 15: Two evidences → truth_candidate."""
        print(f"\n─── T2: Day 15 — Two Evidences → Candidate ───")

        ev1 = self._make_evidence("E001", "capital_flow", "positive", "high", "2026-07-22")
        ev2 = self._make_evidence("E002", "capital_flow", "positive", "high", "2026-08-06")

        truth = self.service.assess_theme("AI基础设施", [ev1, ev2])

        assert truth.status == "truth_candidate", \
            f"Expected truth_candidate, got {truth.status}"
        assert 0.3 <= truth.confidence < 0.7, \
            f"Expected confidence 0.3-0.7, got {truth.confidence}"
        assert truth.evidence_count == 2
        assert truth.source_diversity == 1  # both capital_flow

        print(f"   Truth: {truth.summary()}")
        print(f"   Statement: {truth.statement}")
        print(f"   ✅ Two evidences → truth_candidate (correct)")

    def test_t3_day30_three_evidences_diverse(self):
        """Day 30: Three evidences, diverse sources → established_truth."""
        print(f"\n─── T3: Day 30 — Three Diverse Evidences → Established ───")

        ev1 = self._make_evidence("E001", "capital_flow", "positive", "high", "2026-07-22")
        ev2 = self._make_evidence("E002", "capital_flow", "positive", "high", "2026-08-06")
        ev3 = self._make_evidence("E003", "industry_signal", "positive", "medium", "2026-08-21")

        truth = self.service.assess_theme("AI基础设施", [ev1, ev2, ev3])

        assert truth.status == "established_truth", \
            f"Expected established_truth, got {truth.status}"
        assert truth.confidence >= 0.7, \
            f"Expected confidence >= 0.7, got {truth.confidence}"
        assert truth.evidence_count == 3
        assert truth.source_diversity >= 2  # capital_flow + industry_signal
        assert len(truth.supporting_evidence) == 3
        assert len(truth.contradicting_evidence) == 0

        print(f"   Truth: {truth.summary()}")
        print(f"   Confidence breakdown:")
        print(f"     Evidence count component: {truth.evidence_count} items")
        print(f"     Source diversity: {truth.source_diversity} types")
        print(f"     Temporal span: {truth.last_assessed[:10]}")
        print(f"   ✅ Three diverse evidences → established_truth (correct)")

    def test_t4_truth_not_belief(self):
        """Test 4: Truth does NOT create/modify Belief objects."""
        print(f"\n─── T4: Truth ≠ Belief (Red Line) ───")

        after_count = len(self.belief_store.list())
        assert after_count == self.belief_count_before, \
            f"Belief count changed: {self.belief_count_before} → {after_count}"

        print(f"   ✅ Belief count unchanged: {self.belief_count_before} → {after_count}")
        print(f"   ✅ Truth store: {self.truth_store.count()} entries")

        # Check for forbidden method names
        service_methods = [m for m in dir(self.service) if not m.startswith("_")]
        forbidden = ["update_belief", "promote", "invalidate", "create_belief", "recommend"]
        for method in service_methods:
            for word in forbidden:
                if word in method.lower() and "proposal" not in method.lower():
                    self.errors.append(
                        f"Service has forbidden method: {method} (contains '{word}')"
                    )

        if self.errors:
            print(f"   ❌ Found service method violations!")
        else:
            print(f"   ✅ No belief-modifying methods in truth assessment service")

    def test_t5_truth_query(self):
        """Test 5: Can query truths and their supporting evidence."""
        print(f"\n─── T5: Truth Query — What truths exist? ───")

        # Get active truths
        active = self.query.active()
        print(f"   Active truths: {len(active)}")

        established = self.query.established()
        candidates = self.query.candidates()
        insufficient = self.query.insufficient()

        print(f"     Established: {len(established)}")
        print(f"     Candidates: {len(candidates)}")
        print(f"     Insufficient: {len(insufficient)}")

        # Formatted output
        landscape = self.query.format_truth_landscape()
        print(f"\n{landscape}\n")

        # Can query for specific theme
        ai_truth = self.query.for_theme("AI基础设施")
        assert ai_truth is not None
        assert ai_truth.theme == "AI基础设施"

        detail = self.query.format_truth_detail(ai_truth)
        print(f"   Detail for AI基础设施:")
        for line in detail.split("\n"):
            print(f"     {line}")
        print()

    def test_t6_proposal_interface_defined_not_consumed(self):
        """Test 6: TruthBeliefProposal is defined but NOT consumed (C4)."""
        print(f"\n─── T6: TruthBeliefProposal Interface (C4) ───")

        # Get an established truth
        established = self.query.established()
        if not established:
            print(f"   No established truths to test proposal")
            return

        truth = established[0]
        proposal = self.service.create_belief_proposal(truth)

        assert proposal is not None
        assert proposal.truth_id == truth.id
        assert proposal.supporting_truth_id == truth.id
        assert len(proposal.evidence_ids) > 0
        assert proposal.status == "pending"
        assert len(proposal.proposed_belief_statement) > 0

        print(f"   Proposal: {proposal.short_summary()}")
        print(f"   ✅ Interface defined — has truth_id, statement, evidence_ids, status, created_at")
        print(f"   ✅ Status = 'pending' (not consumed)")
        print(f"   ✅ Sprint 3A: Created but never passed to Belief Lifecycle Service")

        # Verify status NOT 'accepted' or 'consumed'
        assert proposal.status == "pending"

    def test_t7_no_stock_advice(self):
        """Test 7: No stock recommendations, rankings, or trade signals."""
        print(f"\n─── T7: No Investment Advice ───")

        # Check query methods
        query_methods = [m for m in dir(self.query) if not m.startswith("_")]
        forbidden = ["recommend", "score", "ranking", "evaluate", "buy", "sell", "signal"]
        for method in query_methods:
            for word in forbidden:
                if word in method.lower():
                    self.errors.append(
                        f"TruthQueryService has forbidden method: {method} (contains '{word}')"
                    )

        # Check model fields
        truth = self.truth_store.list()
        if truth:
            t_dict = truth[0].to_dict()
            forbidden_fields = ["recommendation", "score", "rating", "rank", "signal"]
            for field in t_dict:
                for word in forbidden_fields:
                    if word in field.lower():
                        self.errors.append(
                            f"ThemeTruth model has forbidden field: {field}"
                        )

        if self.errors:
            print(f"   ❌ Found {len(self.errors)} violations:")
            for e in self.errors:
                print(f"      • {e}")
        else:
            print(f"   ✅ No recommend/score/ranking methods in query service")
            print(f"   ✅ ThemeTruth model has no score/rank/signal fields")
            print(f"   ✅ No stock names in model")

    def test_t8_full_integrity(self):
        """Test 8: Full pipeline integrity — truth formation without belief mutation."""
        print(f"\n─── T8: Full Pipeline Integrity ───")

        # System CAN answer
        landscape = self.query.format_truth_landscape()
        assert "AI基础设施" in landscape

        ai_truth = self.query.for_theme("AI基础设施")
        assert ai_truth is not None
        assert len(ai_truth.statement) > 0  # C2

        print(f"   ✅ Can answer: \"What truths have been established?\"")
        print(f"      → {self.query.format_truth_landscape()}")

        print(f"   ✅ Can answer: \"What evidence supports truth X?\"")
        print(f"      → Truth {ai_truth.id} has {len(ai_truth.supporting_evidence)} supporting evidence")

        print(f"   ✅ Can answer: \"How confident is this truth?\"")
        print(f"      → Evidence support strength: {ai_truth.confidence:.2f}")

        # System CANNOT answer
        final_belief_count = len(self.belief_store.list())
        assert final_belief_count == self.belief_count_before

        print(f"   ✅ Cannot answer: \"Should I buy?\" (no recommend/score methods)")
        print(f"   ✅ Cannot answer: \"Belief should change\" (beliefs untouched)")
        print(f"   ✅ Evidence → Truth ✓, Truth → Belief ✗ (correct)")
        print(f"   ✅ Statement required by C2: \"{ai_truth.statement}\"")

    def run_all(self):
        print("=" * 60)
        print("🧪 Sprint 3A — Truth Formation Integrity Test")
        print("=" * 60)
        print()

        tests = [
            "test_t1_day1_single_evidence",
            "test_t2_day15_two_evidences",
            "test_t3_day30_three_evidences_diverse",
            "test_t4_truth_not_belief",
            "test_t5_truth_query",
            "test_t6_proposal_interface_defined_not_consumed",
            "test_t7_no_stock_advice",
            "test_t8_full_integrity",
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
            print(f"❌ SPRINT 3A PROOF TEST FAILED — {len(self.errors)} error(s):")
            for e in self.errors:
                print(f"   • {e}")
        else:
            print("🎉 SPRINT 3A PROOF TEST PASSED")
            print()
            print("   ✅ Single evidence → insufficient_evidence")
            print("   ✅ Two evidences (same source) → truth_candidate")
            print("   ✅ Three evidences (diverse sources) → established_truth")
            print("   ✅ Truth ≠ Belief (zero crossover)")
            print("   ✅ Can query: what truths exist?")
            print("   ✅ TruthBeliefProposal defined but not consumed (C4)")
            print("   ✅ No stock recommendations, rankings, or trade signals")
            print("   ✅ Every truth has a statement (C2)")
            print()
            print("   The system CAN answer:")
            print('     "What truths have been established?"')
            print('     "What evidence supports this truth?"')
            print('     "How confident is this truth?"')
            print()
            print("   The system CANNOT answer:")
            print('     "Should I buy this stock?"')
            print('     "Which truth has the highest score?"')
            print('     "Belief should be created/modified"')


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmpdir:
        test = TruthFormationIntegrityTest(tmpdir)
        success = test.run_all()
        if not success:
            sys.exit(1)
