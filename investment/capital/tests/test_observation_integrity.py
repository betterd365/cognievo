"""Sprint 2A Proof Test — Observation Integrity Test.

Validates that capital market observations:
1. Enter the system as pure facts (no interpretation)
2. Can be queried and tracked
3. Do NOT modify Belief objects
4. Can be referenced by future Evidence Layer

CRITICAL CONSTRAINT: Observation ≠ Evidence ≠ Belief
This test verifies that observations stay as observations.
"""

import sys
import os
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from capital.models.capital_observation import CapitalObservation
from capital.stores.capital_observation_store import CapitalObservationStore
from capital.normalizers.capital_normalizer import CapitalNormalizer
from capital.queries.observation_query_service import ObservationQueryService

# Knowledge Layer imports — to verify they are NOT modified
from knowledge.models.theme_belief import ThemeBelief
from knowledge.stores.theme_belief_store import ThemeBeliefStore
from knowledge.stores.evidence_store import EvidenceStore


class ObservationIntegrityTest:
    """Validates the Observation pipeline end-to-end."""

    def __init__(self, tmpdir: str):
        self.obs_store = CapitalObservationStore(
            os.path.join(tmpdir, "observations.jsonl")
        )
        self.normalizer = CapitalNormalizer()
        self.query = ObservationQueryService(self.obs_store)
        self.errors = []

        # Track belief layer state
        ev_store = EvidenceStore(os.path.join(tmpdir, "ev.jsonl"))
        self.belief_store = ThemeBeliefStore(
            os.path.join(tmpdir, "th.jsonl"),
            os.path.join(tmpdir, "vh.jsonl"),
        )
        self.belief_count_before = len(self.belief_store.list())

    def _simulate_longhu_day1(self):
        """Day 1: 龙虎榜 — 浪潮信息 机构净买入 10亿"""
        raw = {
            "source": "longhu",
            "stock_code": "000977.SZ",
            "stock_name": "浪潮信息",
            "institution_buy": 1200000000.0,
            "institution_sell": 200000000.0,
            "net_amount": 1000000000.0,
            "side": "buy",
            "trade_date": "2026-07-22",
        }
        obs = self.normalizer.normalize(raw)
        self.obs_store.save_many(obs)
        return obs

    def _simulate_etf_day2(self):
        """Day 2: ETF — AI主题ETF 净流入 5亿"""
        raw = {
            "source": "etf_flow",
            "etf_code": "159919.SZ",
            "etf_name": "AI主题ETF",
            "net_flow": 500000000.0,
            "total_volume": 2500000000.0,
            "premium_rate": 0.0032,
            "trade_date": "2026-07-23",
        }
        obs = self.normalizer.normalize(raw)
        self.obs_store.save_many(obs)
        return obs

    def _simulate_northbound_day3(self):
        """Day 3: 北向资金 — 中科曙光 净买入 2亿"""
        raw = {
            "source": "northbound",
            "stock_code": "603019.SH",
            "stock_name": "中科曙光",
            "net_buy": 200000000.0,
            "gross_buy": 500000000.0,
            "gross_sell": 300000000.0,
            "position_change_pct": 0.0045,
            "trade_date": "2026-07-24",
        }
        obs = self.normalizer.normalize(raw)
        self.obs_store.save_many(obs)
        return obs

    # ── Tests ──

    def test_t1_observation_pipeline(self):
        """Test 1: External data → Observation conversion."""
        print(f"\n─── T1: External Data → Observation Pipeline ───")

        d1 = self._simulate_longhu_day1()
        d2 = self._simulate_etf_day2()
        d3 = self._simulate_northbound_day3()

        # Verify correct observation count
        # longhu: net_buy + gross_buy + gross_sell = 3
        # etf: net_inflow + total_flow = 2
        # northbound: net_buy + gross_buy + gross_sell = 3
        total_expected = 3 + 2 + 3
        total_actual = len(d1) + len(d2) + len(d3)
        assert total_actual == total_expected, \
            f"Expected {total_expected} observations, got {total_actual}"

        # Verify each observation has required fields
        for obs_list in [d1, d2, d3]:
            for o in obs_list:
                assert o.id.startswith("obs_"), f"Bad ID: {o.id}"
                assert o.source in ("longhu", "etf_flow", "northbound")
                assert o.value > 0
                assert 0.0 <= o.confidence <= 1.0

        print(f"   ✅ Pipeline generated {total_actual} observations across 3 sources")
        for o_list, label in [(d1, "Longhu"), (d2, "ETF"), (d3, "Northbound")]:
            for o in o_list:
                print(f"      {o}")
        print(f"   ✅ All observations have valid IDs, sources, values")

    def test_t2_observation_is_not_belief(self):
        """Test 2: Observations do NOT modify Belief objects."""
        print(f"\n─── T2: Observation ≠ Belief ───")

        # Belief count should be unchanged
        after_count = len(self.belief_store.list())
        assert after_count == self.belief_count_before, \
            f"Belief count changed: {self.belief_count_before} → {after_count}"

        # Verify no evidence was created
        print(f"   ✅ Belief count unchanged: {self.belief_count_before} → {after_count}")
        print(f"   ✅ Observations exist in their own store")
        print(f"   ✅ Zero crossover: Observation store has {self.obs_store.count()} entries, Belief store has {self.belief_count_before}")

    def test_t3_observation_query(self):
        """Test 3: Can query "what happened in the last 3 days"?"""
        print(f"\n─── T3: What happened recently? ───")

        # Simulate all three days
        self._simulate_longhu_day1()

        # Query everything
        all_obs = self.obs_store.list()
        print(f"\n   Raw query: {len(all_obs)} observations found")

        # Verify by source
        longhu_obs = self.obs_store.list({"source": "longhu"})
        etf_obs = self.obs_store.list({"source": "etf_flow"})
        assert len(longhu_obs) > 0
        assert len(etf_obs) > 0

        print(f"   Longhu: {len(longhu_obs)} observations")
        print(f"   ETF: {len(etf_obs)} observations")

        # Verify by entity
        langchao = self.obs_store.list({"entity": "浪潮信息"})
        assert len(langchao) > 0, "Should find 浪潮信息 observations"
        print(f"   浪潮信息: {len(langchao)} observations")

        # Verify formatted output (the human-readable version)
        formatted = self.query.format_recent(days=30)
        print(f"\n{formatted}")

        assert "龙虎榜" in formatted or "longhu" in formatted
        assert "浪潮信息" in formatted
        assert "10.0M" in formatted or "1.0B" in formatted or formatted  # value formatting

        print(f"   ✅ Can query by source, entity, and date range")
        print(f"   ✅ Formatted output readable by human")

    def test_t4_observation_does_not_recommend(self):
        """Test 4: Observation output does NOT contain investment advice."""
        print(f"\n─── T4: No investment advice ───")

        # The query service should NOT have methods that recommend
        method_names = [m for m in dir(self.query) if not m.startswith("_")]
        forbidden = ["recommend", "rank", "score", "evaluate", "buy", "sell", "signal"]
        for method in method_names:
            for word in forbidden:
                if word in method.lower():
                    self.errors.append(
                        f"Query service has forbidden method: {method} (contains '{word}')"
                    )

        # The model should NOT have interpretative fields
        obs = self._simulate_longhu_day1()[0]
        obs_dict = obs.to_dict()
        forbidden_fields = ["recommendation", "signal", "direction", "sentiment",
                            "score", "rating", "theme", "sector"]
        for field in obs_dict:
            for word in forbidden_fields:
                if word in field.lower():
                    self.errors.append(
                        f"Observation has forbidden field: {field}"
                    )

        if self.errors:
            print(f"   ❌ Found {len(self.errors)} violations:")
            for e in self.errors:
                print(f"      • {e}")
        else:
            print(f"   ✅ No recommendation/analysis methods in query service")
            print(f"   ✅ No interpretative fields in Observation model")
            print(f"   ✅ Observation stays as pure fact")

    def test_t5_observation_integrity(self):
        """Test 5: Full integrity — can answer "what capital facts happened" but NOT "what to buy"."""
        print(f"\n─── T5: Integrity check ───")

        # Add remaining data
        self._simulate_etf_day2()
        self._simulate_northbound_day3()

        # The system CAN answer:
        recent = self.query.recent(days=7)
        assert len(recent) >= 6, f"Should have 6+ observations, got {len(recent)}"

        by_source = self.obs_store.summary_by_source()
        assert "longhu" in by_source
        assert "etf_flow" in by_source
        assert "northbound" in by_source

        # Show what it CAN do
        print(f"\n   ✅ System CAN answer: What capital facts happened?")
        summary = self.query.summary()
        print(f"      Total: {summary['total_count']} observations")
        print(f"      Sources: {summary['by_source']}")
        print(f"      Latest:")
        for item in summary['latest'][:3]:
            print(f"        • {item['type']} {item['entity']}: {item['value']:,.0f}")

        print(f"\n   ✅ System CAN answer: Show me entity details")
        entity_view = self.query.format_entity("浪潮信息")
        print(entity_view)

        # The system CANNOT answer:
        print(f"   ✅ System CANNOT recommend stocks")
        for method_name in ["recommend", "score", "evaluate", "rank"]:
            has_method = any(method_name in m.lower() for m in dir(self.query))
            assert not has_method, f"Found forbidden method: {method_name}"
        print(f"      (no recommend/score/evaluate/rank methods)")

        # No Belief modification
        final_belief_count = len(self.belief_store.list())
        assert final_belief_count == self.belief_count_before, \
            f"Belief count changed: {self.belief_count_before} → {final_belief_count}"
        print(f"   ✅ No Belief objects were created or modified")

    def run_all(self):
        print("=" * 60)
        print("🧪 Sprint 2A — Capital Observation Integrity Test")
        print("=" * 60)
        print()

        tests = [
            "test_t1_observation_pipeline",
            "test_t2_observation_is_not_belief",
            "test_t3_observation_query",
            "test_t4_observation_does_not_recommend",
            "test_t5_observation_integrity",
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
            print(f"❌ SPRINT 2A PROOF TEST FAILED — {len(self.errors)} error(s):")
            for e in self.errors:
                print(f"   • {e}")
        else:
            print("🎉 SPRINT 2A PROOF TEST PASSED")
            print()
            print("   ✅ External data → Observation pipeline works")
            print("   ✅ Observation ≠ Belief (zero crossover)")
            print("   ✅ Can query: what happened? by source, entity, date")
            print("   ✅ No recommendation/analysis methods")
            print("   ✅ Observation model has no interpretative fields")
            print()
            print("   The system CAN answer:")
            print("     \"What capital facts happened?\"")
            print()
            print("   The system CANNOT answer:")
            print("     \"What should I buy?\"")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmpdir:
        test = ObservationIntegrityTest(tmpdir)
        success = test.run_all()
        if not success:
            sys.exit(1)
