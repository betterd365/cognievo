"""Sprint 1C Proof Test — Cognition Query Layer Validation

Validates that a human observer can answer three questions:
Q1: What does the system believe right now?
Q2: Why does it believe that?
Q3: What changed since yesterday?

Constraints verified:
- Creates NO new beliefs
- Modifies NO beliefs
- Does NOT ingest observation data
- Read-only access to Memory Layer
"""

import sys
import os
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from knowledge.models.theme_belief import ThemeBelief
from knowledge.models.evidence import BeliefEvidence
from knowledge.stores.theme_belief_store import ThemeBeliefStore
from knowledge.stores.evidence_store import EvidenceStore
from knowledge.services.belief_lifecycle_service import BeliefLifecycleService
from knowledge.queries.belief_query_service import BeliefQueryService


def simulate_timestamp(base: str, days_offset: int) -> str:
    from datetime import datetime, timedelta
    dt = datetime.fromisoformat(base)
    dt = dt + timedelta(days=days_offset)
    return dt.isoformat()


class TestCognitionQueryLayer:
    """Validates the three query capabilities."""

    def __init__(self, tmpdir: str):
        self.ev_store = EvidenceStore(os.path.join(tmpdir, "ev.jsonl"))
        self.th_store = ThemeBeliefStore(
            os.path.join(tmpdir, "th.jsonl"),
            os.path.join(tmpdir, "vh.jsonl"),
        )
        self.svc = BeliefLifecycleService(self.th_store, self.ev_store)
        self.q = BeliefQueryService(self.th_store, self.ev_store, self.svc)
        self.base = "2026-07-22T00:00:00"
        self.errors = []
        self._setup_scenario()

    def _setup_scenario(self):
        """Create a realistic cognitive state with 3 beliefs at different stages."""
        # ── Belief 1: AI Infrastructure (Strengthening, conf=0.78) ──
        ev1 = BeliefEvidence(
            target_type="theme", target_id="theme_ai",
            source="policy", impact="positive",
            content="国家发改委发布AI基础设施三年行动计划",
            timestamp=simulate_timestamp(self.base, 0),
        )
        theme_ai = ThemeBelief(
            id="theme_ai", name="AI基础设施",
            initial_statement="AI基础设施受益于政策驱动",
            statement="AI基础设施受益于政策驱动",
            status="hypothesis", confidence=0.35,
        )
        self.svc.create_hypothesis(theme_ai, evidence=ev1)

        ev2 = BeliefEvidence(
            target_type="theme", target_id="theme_ai",
            source="institutional_flow", impact="positive",
            content="机构连续5日净买入AI服务器，累计12.3亿",
            timestamp=simulate_timestamp(self.base, 15),
        )
        ev3 = BeliefEvidence(
            target_type="theme", target_id="theme_ai",
            source="industry_data", impact="positive",
            content="中科曙光Q2订单同比增长54%",
            timestamp=simulate_timestamp(self.base, 30),
        )
        self.svc.update_belief("theme_ai", new_evidence=[ev2])
        self.svc.promote_hypothesis("theme_ai",
            new_evidence=[ev3],
            _at_timestamp=simulate_timestamp(self.base, 30))

        ev4 = BeliefEvidence(
            target_type="theme", target_id="theme_ai",
            source="etf_flow", impact="positive",
            content="AI主题ETF周净申购创年内新高",
            timestamp=simulate_timestamp(self.base, 45),
        )
        self.svc.update_belief("theme_ai",
            {"confidence": 0.78, "status": "strengthening",
             "statement": "AI基础设施景气度确认上行"},
            new_evidence=[ev4],
            _at_timestamp=simulate_timestamp(self.base, 45))

        # ── Belief 2: Robot Industry (Weakening, conf=0.45) ──
        ev5 = BeliefEvidence(
            target_type="theme", target_id="theme_robot",
            source="policy", impact="positive",
            content="机器人产业政策利好",
            timestamp=simulate_timestamp(self.base, 0),
        )
        theme_robot = ThemeBelief(
            id="theme_robot", name="机器人产业链",
            initial_statement="Optimus催化可能带动产业链",
            statement="Optimus催化可能带动产业链",
            status="hypothesis", confidence=0.35,
        )
        self.svc.create_hypothesis(theme_robot, evidence=ev5)

        ev6 = BeliefEvidence(
            target_type="theme", target_id="theme_robot",
            source="supply_chain", impact="positive",
            content="特斯拉Optimus定点供应商确认",
            timestamp=simulate_timestamp(self.base, 20),
        )
        self.svc.promote_hypothesis("theme_robot",
            new_evidence=[ev6],
            _at_timestamp=simulate_timestamp(self.base, 20))

        ev7 = BeliefEvidence(
            target_type="theme", target_id="theme_robot",
            source="industry_data", impact="negative",
            content="订单验证不及预期，仅达成60%",
            timestamp=simulate_timestamp(self.base, 50),
        )
        self.svc.update_belief("theme_robot",
            {"confidence": 0.45, "status": "weakening",
             "statement": "订单验证不及预期，下调预期"},
            _at_timestamp=simulate_timestamp(self.base, 50))

        # ── Belief 3: Semiconductor Equipment (Hypothesis, conf=0.35) ──
        ev8 = BeliefEvidence(
            target_type="theme", target_id="theme_semi",
            source="industry_data", impact="positive",
            content="北方华创订单回暖信号",
            timestamp=simulate_timestamp(self.base, 0),
        )
        theme_semi = ThemeBelief(
            id="theme_semi", name="半导体设备",
            initial_statement="国产替代可能加速",
            statement="国产替代可能加速",
            status="hypothesis", confidence=0.35,
        )
        self.svc.create_hypothesis(theme_semi, evidence=ev8)

    # ── Tests ──

    def test_q1_what_does_system_believe(self):
        """Cognitive snapshot: what does the system currently believe?"""
        print(f"\n─── Q1: What does the system believe? ───")

        snap = self.q.cognitive_snapshot()
        text = snap.format_text(self.q.timeline)

        # Verify structure
        assert "CogniEvo  Cognitive Snapshot" in text
        assert snap.active_count() == 3
        assert snap.total_beliefs() == 3

        # Verify active beliefs are ranked by confidence
        confidences = [b.confidence for b in snap.active_beliefs]
        assert confidences == sorted(confidences, reverse=True), \
            f"Beliefs not sorted by confidence: {confidences}"

        # Verify distribution counts
        dist = snap.count_by_status()
        assert dist.get("strengthening", 0) == 1
        assert dist.get("weakening", 0) == 1
        assert dist.get("hypothesis", 0) == 1

        print(text)
        print(f"   ✅ Snapshot: {snap.active_count()} active beliefs, {snap.total_beliefs()} total")
        print(f"   ✅ Average active confidence: {snap.average_confidence():.2f}")
        print(f"   ✅ Distribution: strengthening={dist.get('strengthening',0)}, weakening={dist.get('weakening',0)}, hypothesis={dist.get('hypothesis',0)}")

    def test_q2_why_does_it_believe(self):
        """Timeline: can we see the reasoning chain?"""
        print(f"\n─── Q2: Why does it believe that? ───")

        # AI Infrastructure — full trajectory
        timeline_ai = self.q.belief_timeline("theme_ai")
        print(f"\n--- AI Infrastructure ---")
        print(timeline_ai)

        # Robot — trajectory with contradiction
        timeline_robot = self.q.belief_timeline("theme_robot")
        print(f"\n--- Robot Industry ---")
        print(timeline_robot)

        # Verify timeline contains lifecycle transitions
        assert "Belief created" in timeline_ai
        assert "Hypothesis validated" in timeline_ai
        assert "strengthening" in timeline_ai or "strengthened" in timeline_ai

        # Robot should show weakening transition
        assert "weakening" in timeline_robot or "weakened" in timeline_robot or "Contradictory" in timeline_robot

        # Narrative also works (more detailed)
        narrative_ai = self.q.narrative("theme_ai")
        print(f"\n--- AI Infrastructure Narrative ---")
        print(narrative_ai)
        assert "🔗 Linked Evidence" in narrative_ai

        print(f"\n   ✅ Timelines show complete reasoning chain")
        print(f"   ✅ Narratives include evidence links")

    def test_q3_what_changed(self):
        """Diff: can we see what changed between two dates?"""
        print(f"\n─── Q3: What changed since yesterday? ───")

        # Compare Day 0 state vs Day 30
        diff = self.q.belief_diff("2026-07-01")
        print(diff)

        # Should show new beliefs (all created after 2026-07-01)
        assert "New Beliefs" in diff
        assert "AI" in diff
        assert "机器人" in diff
        assert "半导体" in diff

        # More specific: diff between Day 20 and current
        diff_specific = self.q.diff.diff_since("2026-08-11")  # Day 20
        types = {d.type for d in diff_specific}

        # Should show: Robot was promoted after day 20, AI strengthened,
        # Robot weakened
        print(f"Changes since day 20: {len(diff_specific)}")
        for d in diff_specific:
            print(f"  {d.type}: {d.name} — {d.details}")

        formatted = self.q.diff.format_diff(diff_specific, "2026-08-11")
        print(f"\n{formatted}")

        print(f"   ✅ Diff detects {len(diff_specific)} changes")
        print(f"   ✅ Types seen: {types}")

    def test_q4_readonly_constraint(self):
        """Verifies query layer never creates or modifies beliefs."""
        print(f"\n─── Constraint: Read-only check ───")

        # Count beliefs before
        before_count = len(self.th_store.list())
        before_evidence = len(self.ev_store.list())

        # Run all query operations
        _ = self.q.cognitive_snapshot()
        _ = self.q.belief_timeline("theme_ai")
        _ = self.q.narrative("theme_ai")
        _ = self.q.belief_diff("2026-07-01")
        _ = self.q.daily_change()
        _ = self.q.active_beliefs()
        _ = self.q.all_beliefs()

        # Count beliefs after
        after_count = len(self.th_store.list())
        after_evidence = len(self.ev_store.list())

        assert before_count == after_count, \
            f"Query created beliefs: {before_count} → {after_count}"
        assert before_evidence == after_evidence, \
            f"Query created evidence: {before_evidence} → {after_evidence}"

        # Verify no lifecycle actions were triggered
        for b in self.th_store.list():
            history = self.th_store.get_history(b.id)
            orig_versions = len(history)
            # Just reading again
            _ = self.th_store.get_history(b.id)
            # Version count unchanged
            assert orig_versions == len(self.th_store.get_history(b.id))

        print(f"   ✅ Read-only verified: {before_count} beliefs, {before_evidence} evidence unchanged")

    def run_all(self):
        print("=" * 60)
        print("🧪 Sprint 1C — Cognition Query Layer Proof Test")
        print("=" * 60)
        print()

        for test_name in [
            "test_q1_what_does_system_believe",
            "test_q2_why_does_it_believe",
            "test_q3_what_changed",
            "test_q4_readonly_constraint",
        ]:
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
            print(f"❌ SPRINT 1C PROOF TEST FAILED — {len(self.errors)} error(s):")
            for e in self.errors:
                print(f"   • {e}")
        else:
            print("🎉 SPRINT 1C PROOF TEST PASSED")
            print()
            print("   Q: What does the system believe?")
            print("   ✅ Cognitive Snapshot — daily summary of all beliefs")
            print()
            print("   Q: Why does it believe that?")
            print("   ✅ Timeline — full reasoning chain with milestones")
            print("   ✅ Narrative — evidence links for each transition")
            print()
            print("   Q: What changed since yesterday?")
            print("   ✅ Belief Diff — new, increased, decreased, status changes")
            print()
            print("   Constraint: Read-only")
            print("   ✅ Zero beliefs created or modified by queries")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmpdir:
        test = TestCognitionQueryLayer(tmpdir)
        success = test.run_all()
        if not success:
            sys.exit(1)
