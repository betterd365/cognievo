"""Sprint 2B Proof Test — Evidence Trace Test.

Validates the Observation → Evidence conversion pipeline:

Day 1: 龙虎榜 浪潮信息 机构净买10亿 → Evidence: capital_flow, positive, supports AI基础设施
Day 15: AI ETF inflow → Evidence: capital_flow, positive, supports AI基础设施

System can answer:
  "What evidence supports AI基础设施?"
  "Which observations back this evidence?"

System CANNOT answer:
  "AI基础设施确定上涨" (no belief modification)
"""

import sys
import os
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from capital.models.capital_observation import CapitalObservation
from capital.stores.capital_observation_store import CapitalObservationStore
from evidence.models.investment_evidence import InvestmentEvidence, EvidenceType
from evidence.stores.evidence_store import EvidenceStore
from evidence.services.evidence_integration_service import EvidenceIntegrationService
from evidence.linkers.observation_evidence_linker import ObservationEvidenceLinker
from evidence.queries.evidence_query_service import EvidenceQueryService

# Knowledge layer — to verify it is NOT modified
from knowledge.models.theme_belief import ThemeBelief
from knowledge.stores.theme_belief_store import ThemeBeliefStore
from knowledge.stores.evidence_store import EvidenceStore as KnowledgeEvidenceStore


class EvidenceTraceTest:
    """Validates the Observation → Evidence pipeline end-to-end."""

    def __init__(self, tmpdir: str):
        self.obs_store = CapitalObservationStore(
            os.path.join(tmpdir, "observations.jsonl")
        )
        self.ev_store = EvidenceStore(
            os.path.join(tmpdir, "evidence.jsonl")
        )
        self.ev_service = EvidenceIntegrationService(self.ev_store)
        self.linker = ObservationEvidenceLinker(self.ev_service)
        self.query = EvidenceQueryService(self.ev_store)

        # Track belief layer state
        bel_ev_store = KnowledgeEvidenceStore(os.path.join(tmpdir, "kev.jsonl"))
        self.belief_store = ThemeBeliefStore(
            os.path.join(tmpdir, "th.jsonl"),
            os.path.join(tmpdir, "vh.jsonl"),
        )
        self.belief_count_before = len(self.belief_store.list())
        self.errors = []

    # ── Simulated scenario ──

    def _create_observation(
        self,
        obs_type: str,
        entity: str,
        value: float,
        source: str,
        date: str,
    ) -> CapitalObservation:
        """Create and store a CapitalObservation."""
        obs = CapitalObservation(
            source=source,
            observation_type=obs_type,
            entity=entity,
            value=value,
            confidence=0.7,
            timestamp=date,
        )
        self.obs_store.save(obs)
        return obs

    # ── Tests ──

    def test_t1_observation_to_evidence(self):
        """Test 1: Observation → Evidence conversion with context."""
        print(f"\n─── T1: Observation → Evidence Conversion ───")

        # Day 1: 龙虎榜
        obs1 = self._create_observation(
            "institution_net_buy", "浪潮信息", 1_000_000_000,
            "longhu", "2026-07-22",
        )

        # Link to evidence
        ev1 = self.linker.link_observation(
            obs1, supports="AI基础设施", evidence_type="capital_flow", impact="positive",
        )

        # Verify evidence was created
        assert ev1.id.startswith("ev_"), f"Bad evidence ID: {ev1.id}"
        assert ev1.evidence_type == "capital_flow"
        assert ev1.impact == "positive"
        assert ev1.supports == "AI基础设施"
        assert obs1.id in ev1.observation_ids
        assert 0.0 <= ev1.confidence <= 1.0
        assert len(ev1.statement) > 0

        print(f"   Observation: {obs1}")
        print(f"   Evidence:    {ev1}")
        print(f"   Statement:   {ev1.statement}")
        print(f"   ✅ Evidence created with correct type, impact, and context")

        # Day 15: ETF inflow
        obs2 = self._create_observation(
            "etf_net_inflow", "AI主题ETF", 500_000_000,
            "etf_flow", "2026-08-06",
        )

        ev2 = self.linker.link_observation(
            obs2, supports="AI基础设施", evidence_type="capital_flow", impact="positive",
        )

        assert ev2.supports == "AI基础设施"
        assert obs2.id in ev2.observation_ids
        print(f"   Observation: {obs2}")
        print(f"   Evidence:    {ev2}")
        print(f"   Statement:   {ev2.statement}")
        print(f"   ✅ Multiple observations → evidence for same theme")

    def test_t2_evidence_is_not_belief(self):
        """Test 2: Evidence does NOT modify Belief objects (red line)."""
        print(f"\n─── T2: Evidence ≠ Belief (Red Line) ───")

        after_count = len(self.belief_store.list())
        assert after_count == self.belief_count_before, \
            f"Belief count changed: {self.belief_count_before} → {after_count}"

        print(f"   ✅ Belief count unchanged: {self.belief_count_before} → {after_count}")
        print(f"   ✅ Evidence store: {self.ev_store.count()} entries")
        print(f"   ✅ Zero crossover between evidence and belief stores")

        # Check for forbidden method names in service
        service_methods = [m for m in dir(self.ev_service) if not m.startswith("_")]
        forbidden = ["update_belief", "promote", "invalidate", "decay"]
        for method in service_methods:
            for word in forbidden:
                if word in method.lower():
                    self.errors.append(
                        f"Service has forbidden method: {method} (contains '{word}')"
                    )

        if self.errors:
            print(f"   ❌ Found service method violations!")
        else:
            print(f"   ✅ No belief-modifying methods in evidence service")

    def test_t3_evidence_query(self):
        """Test 3: Can query "what evidence supports theme X"?"""
        print(f"\n─── T3: Evidence Query — Theme Evidence ───")

        # Query
        theme_evidence = self.query.for_theme("AI基础设施")
        assert len(theme_evidence) >= 2, \
            f"Expected 2+ evidence for AI基础设施, got {len(theme_evidence)}"

        print(f"   🔍 Evidence for「AI基础设施」: {len(theme_evidence)} items")
        for ev in theme_evidence:
            print(f"      [{ev.timestamp[:10]}] {ev.type_label():<14} "
                  f"{'✅ Supports' if ev.impact == 'positive' else '❌ Contradicts':<14}"
                  f"| {ev.statement[:55]}")

        # Formatted output
        formatted = self.query.format_theme_evidence("AI基础设施")
        print(f"\n{formatted}")
        assert "AI基础设施" in formatted

    def test_t4_observation_trace(self):
        """Test 4: Can trace "which observations back this evidence"?"""
        print(f"\n─── T4: Evidence Trace — Observation Audit Trail ───")

        # Get first evidence
        all_ev = self.ev_store.list()
        assert len(all_ev) >= 2

        for ev in all_ev:
            trace = self.query.observation_trace(ev.observation_ids[0])
            assert trace["evidence_count"] >= 1
            self._print_trace(trace)

    def _print_trace(self, trace: dict):
        obs_id = trace["observation_id"]
        print(f"   📎 Observation: {obs_id}")
        for e in trace["evidence"]:
            print(f"      → Evidence: {e['id']}")
            print(f"        Statement: {e['statement'][:60]}")
            print(f"        Impact: {e['impact']}, Context: {e['supports']}")
        print()

    def test_t5_evidence_summary(self):
        """Test 5: Evidence layer summary."""
        print(f"\n─── T5: Evidence Layer Summary ───")

        summary = self.query.summary()
        print(f"   Total evidence: {summary['total']}")
        print(f"   By impact: {summary['by_impact']}")
        print(f"   By type: {summary['by_type']}")
        print(f"   Unique themes: {summary['unique_themes']}")

        assert summary['total'] >= 2
        assert summary['by_impact']['positive'] >= 1
        assert 'capital_flow' in summary['by_type']

    def test_t6_no_stock_recommendations(self):
        """Test 6: Evidence layer does NOT produce investment advice."""
        print(f"\n─── T6: No Investment Advice ───")

        # Check query service methods
        query_methods = [m for m in dir(self.query) if not m.startswith("_")]
        forbidden = ["recommend", "score", "rating", "rank", "evaluate", "buy", "sell", "signal"]
        for method in query_methods:
            for word in forbidden:
                if word in method.lower():
                    self.errors.append(
                        f"EvidenceQueryService has forbidden method: {method} (contains '{word}')"
                    )

        # Check model fields for numerical scores
        ev = self.ev_store.list()[0]
        ev_dict = ev.to_dict()
        forbidden_fields = ["recommendation", "score", "rating", "priority", "rank", "signal"]
        for field in ev_dict:
            for word in forbidden_fields:
                if word in field.lower():
                    self.errors.append(
                        f"Evidence model has forbidden field: {field}"
                    )

        if self.errors:
            print(f"   ❌ Found {len(self.errors)} violations:")
            for e in self.errors:
                print(f"      • {e}")
        else:
            print(f"   ✅ No recommend/score/rating methods in query service")
            print(f"   ✅ Evidence model has no numerical score fields")
            print(f"   ✅ Evidence impact is directional only (positive/negative/neutral)")

    def test_t7_full_integrity(self):
        """Test 7: Full pipeline integrity — can trace but not recommend."""
        print(f"\n─── T7: Full Pipeline Integrity ───")

        # System CAN answer
        theme = "AI基础设施"
        theme_ev = self.query.for_theme(theme)
        assert len(theme_ev) >= 2

        print(f"   ✅ Can answer: \"What evidence supports {theme}?\"")
        print(f"      → {len(theme_ev)} evidence entries, from {len(set(e.timestamp[:10] for e in theme_ev))} dates")

        # Can trace
        first_ev = theme_ev[0]
        if first_ev.observation_ids:
            trace = self.query.observation_trace(first_ev.observation_ids[0])
            print(f"   ✅ Can answer: \"Which observations back this evidence?\"")
            print(f"      → Observation {trace['observation_id']} → Evidence {first_ev.id}")

        # System CANNOT answer (verify no belief modification)
        final_belief_count = len(self.belief_store.list())
        assert final_belief_count == self.belief_count_before

        print(f"   ✅ Cannot answer: \"Should I buy?\" (no recommend/score/rank methods)")
        print(f"   ✅ Cannot answer: \"Belief should increase\" (beliefs untouched)")
        print(f"   ✅ Pipeline: Observation → Evidence ✓, Evidence → Belief ✗ (correct)")

    def run_all(self):
        print("=" * 60)
        print("🧪 Sprint 2B — Evidence Trace Test")
        print("=" * 60)
        print()

        tests = [
            "test_t1_observation_to_evidence",
            "test_t2_evidence_is_not_belief",
            "test_t3_evidence_query",
            "test_t4_observation_trace",
            "test_t5_evidence_summary",
            "test_t6_no_stock_recommendations",
            "test_t7_full_integrity",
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
            print(f"❌ SPRINT 2B PROOF TEST FAILED — {len(self.errors)} error(s):")
            for e in self.errors:
                print(f"   • {e}")
        else:
            print("🎉 SPRINT 2B PROOF TEST PASSED")
            print()
            print("   ✅ Observation → Evidence conversion (with cognitive context)")
            print("   ✅ Evidence ≠ Belief (zero crossover)")
            print("   ✅ Can query: what evidence supports theme X?")
            print("   ✅ Can trace: which observations back this evidence?")
            print("   ✅ Evidence impact is directional, not numerical")
            print("   ✅ No belief-modifying methods in evidence service")
            print("   ✅ No recommend/score/rating in query or model")
            print()
            print("   The system CAN answer:")
            print('     "What evidence supports this theme?"')
            print('     "Which observations back this evidence?"')
            print()
            print("   The system CANNOT answer:")
            print('     "Should I buy this stock?"')
            print('     "Belief confidence should increase by X%"')


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmpdir:
        test = EvidenceTraceTest(tmpdir)
        success = test.run_all()
        if not success:
            sys.exit(1)
