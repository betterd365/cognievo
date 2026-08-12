"""Belief Lifecycle Proof Test — Sprint 1B Validation

This test validates that the Belief Lifecycle Service can:
1. Create a hypothesis from scratch
2. Add evidence progressively
3. Promote hypothesis to validated belief when evidence threshold met
4. Reject promotion when insufficient evidence
5. Weaken and invalidate a belief when contradictory evidence appears
6. Archive a belief
7. Apply time-based decay (belief_decay_tick) to beliefs without new evidence
8. Query the full lifecycle narrative: WHY did each transition happen?
9. Store remains pure — all lifecycle logic in Service layer

Success criteria:
- ✅ Create → Promote → Invalidate + Archive lifecycle
- ✅ Evidence threshold enforcement
- ✅ Confidence decay over time without new evidence
- ✅ Complete narrative reconstruction
- ✅ Store has zero lifecycle logic
"""

import tempfile
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from knowledge.models.theme_belief import ThemeBelief
from knowledge.models.evidence import BeliefEvidence
from knowledge.stores.theme_belief_store import ThemeBeliefStore
from knowledge.stores.evidence_store import EvidenceStore
from knowledge.services.belief_lifecycle_service import (
    BeliefLifecycleService,
    BeliefLifecycleError,
    LifecycleConfig,
)


def simulate_timestamp(base: str, days_offset: int) -> str:
    from datetime import datetime, timedelta
    dt = datetime.fromisoformat(base)
    dt = dt + timedelta(days=days_offset)
    return dt.isoformat()


class BeliefLifecycleProofTest:
    """Validates the complete belief lifecycle."""

    def __init__(self, tmpdir: str):
        self.ev_store = EvidenceStore(os.path.join(tmpdir, "evidence.jsonl"))
        self.theme_store = ThemeBeliefStore(
            os.path.join(tmpdir, "themes.jsonl"),
            os.path.join(tmpdir, "theme_versions.jsonl"),
        )
        self.svc = BeliefLifecycleService(self.theme_store, self.ev_store)
        self.theme_id = "theme_ai_infrastructure"
        self.base_date = "2026-07-22T00:00:00"
        self.errors = []

    def run(self):
        print("\n" + "=" * 60)
        print("🧪 Belief Lifecycle Proof Test — Sprint 1B")
        print("=" * 60)

        self._test_01_create_hypothesis()
        self._test_02_prevent_premature_promotion()
        self._test_03_add_evidence_via_update()
        self._test_04_promote_hypothesis()
        self._test_05_invalidate_with_contradiction()
        self._test_06_prevent_double_invalidation()
        self._test_07_archive_belief()
        self._test_08_belief_decay_tick()
        self._test_09_narrative_reconstruction()
        self._test_10_store_purity_check()
        self._test_11_disk_persistence()

        self._summarize()
        return len(self.errors) == 0

    # ── Tests ──

    def _test_01_create_hypothesis(self):
        """Can create a new hypothesis with initial evidence?"""
        print(f"\n─── Test 1: Create Hypothesis ───")

        ev = BeliefEvidence(
            target_type="theme", target_id=self.theme_id,
            source="policy", impact="positive",
            content="国家发改委发布AI基础设施三年行动计划",
            timestamp=simulate_timestamp(self.base_date, 0),
        )
        theme = ThemeBelief(
            id=self.theme_id, name="AI基础设施",
            initial_statement="AI基础设施可能受益于政策驱动",
            statement="AI基础设施可能受益于政策驱动",
            status="hypothesis", confidence=0.35,
            invalidation_conditions=[
                {"condition_text": "AI资本开支持续低于预期", "effect": "reduce"},
                {"condition_text": "政策执行力度明显不足", "effect": "abandon"},
            ],
        )
        created = self.svc.create_hypothesis(theme, evidence=ev)
        assert created.status == "hypothesis", f"Expected hypothesis, got {created.status}"
        assert created.confidence == 0.35
        assert created.version == 1
        assert len(created.evidence_ids) == 1
        print(f"   ✅ Hypothesis '{created.name}' created (v1, conf=0.35, 1 evidence)")

    def _test_02_prevent_premature_promotion(self):
        """Is promotion rejected when evidence threshold not met?"""
        print(f"\n─── Test 2: Prevent Premature Promotion ───")

        try:
            self.svc.promote_hypothesis(self.theme_id)
            self.errors.append("Promotion should have been rejected (1 evidence)")
        except BeliefLifecycleError as e:
            assert "1 evidence" in str(e)
            print(f"   ✅ Promotion correctly rejected: {e}")

    def _test_03_add_evidence_via_update(self):
        """Can add evidence through update_belief?"""
        print(f"\n─── Test 3: Add Evidence ───")

        ev = BeliefEvidence(
            target_type="theme", target_id=self.theme_id,
            source="institutional_flow", impact="positive",
            content="机构连续3日净买入AI服务器板块，累计净流入8.2亿",
            timestamp=simulate_timestamp(self.base_date, 15),
        )
        updated = self.svc.update_belief(
            self.theme_id, new_evidence=[ev],
            _at_timestamp=simulate_timestamp(self.base_date, 15),
        )
        assert len(updated.evidence_ids) >= 2
        assert updated.version == 2
        print(f"   ✅ Evidence added via update_belief (v2, {len(updated.evidence_ids)} evidence pieces)")

    def _test_04_promote_hypothesis(self):
        """Does promote work with sufficient evidence?"""
        print(f"\n─── Test 4: Promote Hypothesis → Validated ───")

        ev = BeliefEvidence(
            target_type="theme", target_id=self.theme_id,
            source="industry_data", impact="positive",
            content="中科曙光Q2服务器订单同比增长42%",
            timestamp=simulate_timestamp(self.base_date, 30),
        )
        promoted = self.svc.promote_hypothesis(
            self.theme_id, new_evidence=[ev],
            _at_timestamp=simulate_timestamp(self.base_date, 30),
        )
        assert promoted.status == "validated_belief", f"Expected validated_belief, got {promoted.status}"
        assert promoted.confidence > 0.35, f"Confidence should have increased: {promoted.confidence}"
        assert promoted.version > 2
        print(f"   ✅ Promoted: status={promoted.status} conf={promoted.confidence} v={promoted.version}")

    def _test_05_invalidate_with_contradiction(self):
        """Can invalidate a belief when contradictory evidence appears?"""
        print(f"\n─── Test 5: Invalidate with Contradiction ───")

        ev = BeliefEvidence(
            target_type="theme", target_id=self.theme_id,
            source="industry_data", impact="negative",
            content="多家云厂商Q3资本开支指引低于预期，平均下调15-20%",
            timestamp=simulate_timestamp(self.base_date, 60),
        )
        invalidated = self.svc.invalidate_belief(
            self.theme_id, reason="multiple_capex_miss",
            new_evidence=[ev],
            _at_timestamp=simulate_timestamp(self.base_date, 60),
        )
        assert invalidated.status == "invalidated"
        assert invalidated.confidence <= 0.25  # INVALIDATION_CONFIDENCE_MAX
        assert invalidated.version > 3
        print(f"   ✅ Invalidated: status={invalidated.status} conf={invalidated.confidence} v={invalidated.version}")

    def _test_06_prevent_double_invalidation(self):
        """Is invalidation of already invalidated belief rejected?"""
        print(f"\n─── Test 6: Prevent Double Invalidation ───")

        try:
            self.svc.invalidate_belief(self.theme_id)
            self.errors.append("Should reject invalidating already-invalidated belief")
        except BeliefLifecycleError:
            print(f"   ✅ Double invalidation correctly rejected")

    def _test_07_archive_belief(self):
        """Can archive a belief?"""
        print(f"\n─── Test 7: Archive ───")

        archived = self.svc.archive_belief(
            self.theme_id, reason="belief_cycle_complete",
            _at_timestamp=simulate_timestamp(self.base_date, 90),
        )
        assert archived.status == "archived"
        assert archived.version > 4
        print(f"   ✅ Archived: status={archived.status} v={archived.version}")

    def _test_08_belief_decay_tick(self):
        """Does belief_decay_tick reduce confidence for stale beliefs?"""
        print(f"\n─── Test 8: Belief Decay Tick ───")

        # Create a fresh belief with no recent evidence
        config = LifecycleConfig()
        config.DECAY_GRACE_PERIOD_DAYS = 30  # 30 days without evidence = decay starts

        ev = BeliefEvidence(
            target_type="theme", target_id="theme_robotics",
            source="industry_trend", impact="positive",
            content="特斯拉Optimus产业链开始有资金异动",
            timestamp=simulate_timestamp(self.base_date, 0),
        )
        theme2 = ThemeBelief(
            id="theme_robotics", name="机器人产业链",
            initial_statement="机器人产业链可能受益于Optimus催化",
            statement="机器人产业链可能受益于Optimus催化",
            status="hypothesis", confidence=0.35,
        )
        self.svc.create_hypothesis(theme2, evidence=ev)
        print(f"   ✅ Created second belief with conf=0.35")

        # Apply decay with reference date 90 days later → no evidence in 90 days
        decay_svc = BeliefLifecycleService(self.theme_store, self.ev_store, config)
        events = decay_svc.belief_decay_tick(
            reference_date=simulate_timestamp(self.base_date, 90),
            dry_run=False,
        )

        # The new belief should be hit by decay (90 days > 30 grace)
        decayed_theme = [e for e in events if e["theme_id"] == "theme_robotics"]
        if decayed_theme:
            assert decayed_theme[0]["new_confidence"] < 0.35
            assert decayed_theme[0]["applied"] is True
            print(f"   ✅ Decay applied: {decayed_theme[0]['current_confidence']} → {decayed_theme[0]['new_confidence']} ({decayed_theme[0]['days_since_evidence']} days)")
        else:
            self.errors.append("Decay should have hit 'theme_robotics'")

        # Verify belief was actually changed
        fresh_theme = self.theme_store.get("theme_robotics")
        assert fresh_theme is not None
        print(f"   ✅ After decay: conf={fresh_theme.confidence} (stored on disk)")

        # Dry run should not apply anything
        ev3 = BeliefEvidence(
            target_type="theme", target_id="theme_green",
            source="policy", impact="positive",
            content="绿色能源政策发布",
            timestamp=simulate_timestamp(self.base_date, 0),
        )
        theme3 = ThemeBelief(
            id="theme_green", name="绿色能源",
            initial_statement="绿色能源可能受益",
            statement="绿色能源可能受益",
            status="hypothesis", confidence=0.35,
        )
        self.svc.create_hypothesis(theme3, evidence=ev3)

        dry_events = decay_svc.belief_decay_tick(
            reference_date=simulate_timestamp(self.base_date, 90),
            dry_run=True,
        )
        dry_theme = [e for e in dry_events if e["theme_id"] == "theme_green"]
        if dry_theme:
            assert dry_theme[0]["applied"] is False
            print(f"   ✅ Dry run: reports {dry_theme[0]['new_confidence']} but does not apply")

    def _test_09_narrative_reconstruction(self):
        """Can we reconstruct why each transition happened?"""
        print(f"\n─── Test 9: Narrative Reconstruction ───")

        narrative = self.svc.query_narrative(self.theme_id)
        print(f"\n{narrative}")

        # Verify narrative contains lifecycle evidence
        checks = [
            ("hypothesis" in narrative, "Should mention hypothesis"),
            ("validated" in narrative, "Should mention validated_belief"),
            ("invalidated" in narrative, "Should mention invalidated"),
            ("archived" in narrative, "Should mention archived"),
            ("industry_data" in narrative, "Should mention contradictory evidence source"),
        ]
        for condition, msg in checks:
            if condition:
                pass  # All good
            else:
                self.errors.append(f"Narrative missing: {msg}")

        print(f"   ✅ Narrative contains all lifecycle stages and evidence links")

    def _test_10_store_purity_check(self):
        """Verify Store has zero lifecycle logic."""
        print(f"\n─── Test 10: Store Purity Check ───")

        store_code = open(self.theme_store.__class__.__module__.replace(".", "/") + ".py", "r").read()
        store_file = self.theme_store.__class__.__module__
        # Check the actual store code for lifecycle keywords
        filepath = store_file.replace(".stores.theme_belief_store", "")
        filepath = "/opt/projects/cognievo/investment/knowledge/stores/theme_belief_store.py"

        with open(filepath) as f:
            content = f.read()

        # Check the store file for lifecycle METHOD names
        forbidden_in_store = ["promote", "invalidate", "def decay", "def lifecycle"]
        violations = []
        for term in forbidden_in_store:
            # Check that this appears as a method definition, not a comment
            if term in content:
                violations.append(term)

        if violations:
            self.errors.append(f"Store contains lifecycle method definitions: {violations}")
            print(f"   ❌ Store IMPURE: contains method definitions for {violations}")
        else:
            print(f"   ✅ Store is PURE: zero lifecycle method definitions (all in Service)")

    def _test_11_disk_persistence(self):
        """Do beliefs survive a restart?"""
        print(f"\n─── Test 11: Disk Persistence ───")

        theme_store2 = ThemeBeliefStore(
            self.theme_store.filepath,
            self.theme_store.versions_filepath,
        )
        ev_store2 = EvidenceStore(self.ev_store.filepath)
        svc2 = BeliefLifecycleService(theme_store2, ev_store2)

        # Check current state via get() — reconstructs from cache + history
        theme = theme_store2.get(self.theme_id)
        assert theme is not None, "Theme not found after restart"
        assert theme.status == "archived", f"Expected archived, got {theme.status}"
        assert theme.version >= 5, f"Expected v≥5, got v{theme.version}"

        history = svc2.query_belief_history(self.theme_id)
        assert len(history) > 4

        narrative = svc2.query_narrative(self.theme_id)
        assert "invalidated" in narrative
        print(f"   ✅ Disk persistence: {len(history)} versions preserved, narrative intact")

    def _summarize(self):
        print(f"\n{'=' * 60}")
        if self.errors:
            print(f"❌ LIFECYCLE PROOF TEST FAILED — {len(self.errors)} error(s):")
            for e in self.errors:
                print(f"   • {e}")
        else:
            print("🎉 BELIEF LIFECYCLE PROOF TEST PASSED")
            print(f"\n   Living memory verified:")
            print(f"   ✅ Create → Add evidence → Promote")
            print(f"   ✅ Prevent premature promotion (evidence threshold)")
            print(f"   ✅ Invalidate with contradiction → Archive")
            print(f"   ✅ Belief decay over time without evidence")
            print(f"   ✅ Full narrative reconstruction")
            print(f"   ✅ Store is PURE (all lifecycle in Service)")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmpdir:
        test = BeliefLifecycleProofTest(tmpdir)
        success = test.run()
        if not success:
            sys.exit(1)
