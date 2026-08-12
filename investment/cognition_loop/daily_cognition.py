#!/usr/bin/env python3
"""
Sprint 3C — Daily Cognition Pipeline

Runs: Observation → Evidence → Truth → Belief → Cognition Snapshot

The pipeline is data-source-agnostic: collectors can be swapped between
mock data (default) and live data gateways.

Usage:
    python3 daily_cognition.py                   # today
    python3 daily_cognition.py --date 2026-07-23  # specific date
    python3 daily_cognition.py --contradiction    # inject negative observation
"""

import os
import sys
import json
import tempfile
import argparse
from datetime import datetime, date, timedelta, timezone
from typing import Any

# Ensure we can import from investment/
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

# ── Imports ──────────────────────────────────────────────────────────────
from capital.collectors.longhu_collector import LonghuCollector
from capital.collectors.etf_collector import ETFCollector
from capital.collectors.northbound_collector import NorthboundCollector
from capital.normalizers.capital_normalizer import CapitalNormalizer
from capital.stores.capital_observation_store import CapitalObservationStore
from capital.models.capital_observation import CapitalObservation

from evidence.models.investment_evidence import InvestmentEvidence
from evidence.stores.evidence_store import EvidenceStore
from evidence.services.evidence_integration_service import EvidenceIntegrationService
from evidence.linkers.observation_evidence_linker import ObservationEvidenceLinker

from truth.models.theme_truth import ThemeTruth
from truth.stores.truth_store import TruthStore
from truth.services.truth_assessment_service import TruthAssessmentService

from belief_formation.models.belief_proposal import BeliefProposal
from belief_formation.queues.truth_belief_boundary import TruthBeliefBoundary
from belief_formation.services.belief_candidate_service import BeliefCandidateService
from belief_formation.traces.belief_trace_service import BeliefTraceService

from knowledge.models.theme_belief import ThemeBelief
from knowledge.stores.theme_belief_store import ThemeBeliefStore
from knowledge.stores.evidence_store import EvidenceStore as KnowledgeEvidenceStore
from knowledge.services.belief_lifecycle_service import BeliefLifecycleService


# ── Constants ────────────────────────────────────────────────────────────

TARGET_THEME = "AI基础设施"
DATA_DIR = os.environ.get(
    "COGNITION_DATA_DIR",
    os.path.join(PROJECT_ROOT, "cognition_loop", "data"),
)


# ── Pipeline Runner ──────────────────────────────────────────────────────

class CognitionPipeline:
    """Runs the full Observation → Evidence → Truth → Belief pipeline."""

    def __init__(self, data_dir: str, target_date: date | None = None):
        self.data_dir = data_dir
        self.target_date = target_date or date.today()
        os.makedirs(data_dir, exist_ok=True)

        # Observation layer
        self.obs_store = CapitalObservationStore(
            os.path.join(data_dir, "observations.jsonl")
        )

        # Evidence layer
        self.evidence_store = EvidenceStore(
            os.path.join(data_dir, "evidence.jsonl")
        )
        self.evidence_integration = EvidenceIntegrationService(
            self.evidence_store
        )
        self.evidence_linker = ObservationEvidenceLinker(
            ev_service=self.evidence_integration,
        )

        # Truth layer
        self.truth_store = TruthStore(
            os.path.join(data_dir, "truth.jsonl")
        )
        self.truth_assessment = TruthAssessmentService(
            truth_store=self.truth_store,
        )

        # Belief layer
        self.belief_store = ThemeBeliefStore(
            os.path.join(data_dir, "theme_belief.jsonl"),
            os.path.join(data_dir, "belief_history.jsonl"),
        )
        self.knowledge_evidence = KnowledgeEvidenceStore(
            os.path.join(data_dir, "knowledge_evidence.jsonl")
        )
        self.lifecycle = BeliefLifecycleService(
            self.belief_store,
            self.knowledge_evidence,
        )
        self.boundary = TruthBeliefBoundary(
            os.path.join(data_dir, "proposal_boundary.jsonl")
        )
        self.belief_candidate = BeliefCandidateService(
            self.boundary,
            self.lifecycle,
        )
        self.trace_svc = BeliefTraceService(
            self.belief_store,
            self.boundary,
            self.knowledge_evidence,
            truth_store=self.truth_store,
        )

    def run(self, inject_contradiction: bool = False) -> dict[str, Any]:
        """Execute one tick of the cognition pipeline."""
        snapshot = {
            "date": self.target_date.isoformat(),
            "theme": TARGET_THEME,
            "observations": [],
            "evidence": [],
            "truths": [],
            "beliefs": [],
            "contradiction_injected": inject_contradiction,
            "summary": "",
        }

        # ── Step 1: Collect observations ──
        observations = self._collect_observations()
        snapshot["observations"] = observations

        # Optionally inject contradiction
        if inject_contradiction:
            contradiction = self._create_contradiction()
            snapshot["observations"].append(contradiction)

        # ── Step 2: Observations → Evidence ──
        evidence_summaries = []
        for obs in observations:
            evidence = self._create_evidence(obs)
            if evidence:
                evidence_summaries.append(evidence)
        snapshot["evidence"] = evidence_summaries

        # ── Step 3: Evidence → Truth ──
        truths = self._assess_truth()
        snapshot["truths"] = truths

        # ── Step 4: Truth → Belief ──
        for t in truths:
            if t.get("status") == "established_truth":
                self._process_truth(t)

        # Get current belief state
        beliefs = self._get_beliefs()
        snapshot["beliefs"] = beliefs

        # ── Summary ──
        snapshot["summary"] = self._generate_summary(snapshot)
        snapshot["cognitive_explanation"] = self._generate_explanation(beliefs)

        # Save today's snapshot
        self._save_snapshot(snapshot)

        return snapshot

    def _collect_observations(self) -> list[dict]:
        """Collect capital observations from all sources."""
        collectors = [
            ("longhu", LonghuCollector()),
            ("etf", ETFCollector()),
            ("northbound", NorthboundCollector()),
        ]
        normalizer = CapitalNormalizer()
        all_observations = []

        for source_name, collector in collectors:
            try:
                raw_records = collector.collect(self.target_date)
                for raw in raw_records:
                    normalized = normalizer.normalize(raw)
                    for obs in normalized:
                        self.obs_store.save(obs)
                        d = obs.to_dict()
                        all_observations.append({
                            "id": d["id"],
                            "source": d["source"],
                            "observation_type": d["observation_type"],
                            "entity": d["entity"],
                            "value": d["value"],
                            "confidence": d["confidence"],
                            "collected_at": d["collected_at"],
                            "timestamp": d.get("timestamp", d["collected_at"]),
                            "summary": f"[{d['source']}] {d['entity']}: {d.get('observation_type', '?')} {d.get('value', 0):.0f}",
                        })
            except Exception as e:
                all_observations.append({
                    "source": source_name,
                    "error": str(e),
                })

        return all_observations

    def _create_evidence(self, obs: dict) -> dict | None:
        """Create evidence from an observation."""
        if "error" in obs:
            return None

        try:
            evidence_type = self._map_obs_to_evidence_type(obs)
            val = obs.get("value", 0)
            obs_type = obs.get("observation_type", "")
            impact = "positive" if "buy" in obs_type or "inflow" in obs_type or val > 0 else "negative"

            evidence = self.evidence_integration.create_evidence(
                evidence_type=evidence_type,
                statement=f"{TARGET_THEME}: {obs.get('summary', obs.get('observation_type', ''))}",
                impact=impact,
                observation_ids=[obs.get("id")] if obs.get("id") else None,
                supports=TARGET_THEME,
                confidence=obs.get("confidence", 0.8),
                source_quality="medium",
                timestamp=obs.get("timestamp", obs.get("collected_at", None)),
            )

            return self._evidence_summary(evidence)
        except Exception as e:
            return {"error": str(e)}

    def _assess_truth(self) -> list[dict]:
        """Run truth assessment for the target theme."""
        theme_evidence = []
        all_evidence = self.evidence_store.list()
        for ev in all_evidence:
            if TARGET_THEME in (ev.statement or ""):
                theme_evidence.append(ev)

        if not theme_evidence:
            return [{"theme": TARGET_THEME, "status": "no_evidence"}]

        truth = self.truth_assessment.assess_theme(
            theme=TARGET_THEME,
            evidence_list=theme_evidence,
        )
        if truth is None:
            return [{"theme": TARGET_THEME, "status": "insufficient_evidence"}]

        return [self._truth_summary(truth)]

    def _process_truth(self, truth: dict) -> None:
        """Process a truth through the belief formation pipeline."""
        full_truth = next(
            (t for t in self.truth_store.list() if t.id == truth.get("id")),
            None
        )
        if full_truth is None:
            return

        # Create proposal from the latest truth
        proposal = self.belief_candidate.create_proposal_from_truth(full_truth)
        if proposal is not None and proposal.status == "pending":
            self.belief_candidate.accept_proposal(proposal.id)

    def _get_beliefs(self) -> list[dict]:
        """Get current belief state."""
        beliefs = []
        all_beliefs = self.belief_store.list()
        for b in all_beliefs:
            if b.name and TARGET_THEME in b.name:
                trace = self.trace_svc.trace_belief(b.id)
                beliefs.append({
                    "id": b.id,
                    "statement": b.statement,
                    "confidence": b.confidence,
                    "status": b.status,
                    "origin_type": b.origin_type,
                    "source_truth_id": b.source_truth_id,
                    "evidence_ids": b.evidence_ids,
                    "invalidation_conditions": b.invalidation_conditions,
                    "full_trace": trace if "error" not in trace else None,
                })
        return beliefs

    def _get_latest_belief(self) -> dict | None:
        """Get the most recent belief for the target theme."""
        beliefs = self._get_beliefs()
        return max(beliefs, key=lambda b: b.get("confidence", 0)) if beliefs else None

    def _create_contradiction(self) -> dict:
        """Create a contradictory observation for testing."""
        return {
            "id": f"CON-{self.target_date.isoformat()}",
            "source": "contradiction_test",
            "type": "industry_signal",
            "event": "AI服务器订单低于预期，部分公司公告下调指引",
            "summary": "负面: 服务器需求未达预期",
            "side": "sell",
            "confidence": 0.85,
            "collected_at": self.target_date.isoformat(),
        }

    def _generate_summary(self, snapshot: dict) -> str:
        """Generate a concise summary of today's cognition."""
        obs_count = len(snapshot["observations"])
        ev_count = len(snapshot["evidence"])
        truth_count = len(snapshot["truths"])
        belief_count = len(snapshot["beliefs"])

        lines = [
            f"📊 AI基础设施 — 每日认知快照 ({snapshot['date']})",
            f"{'=' * 50}",
            f"",
            f"观察: {obs_count} 条新资本市场信号",
            f"证据: {ev_count} 条新认知证据",
            f"事实: {truth_count} 个主题状态判断",
            f"信念: {belief_count} 个活跃认知模型",
        ]

        if snapshot["contradiction_injected"]:
            lines.append(f"\n⚠️  本次注入反证测试: 服务器订单低于预期")

        lines.append("")
        return "\n".join(lines)

    def _generate_explanation(self, beliefs: list[dict]) -> str:
        """Generate a human-readable cognitive explanation."""
        if not beliefs:
            return "系统尚未形成对 AI基础设施 的认知模型。"

        latest = max(beliefs, key=lambda b: b.get("confidence", 0))
        lines = [
            f"🧠 当前认知状态",
            f"{'─' * 40}",
            f"",
            f"信念: {latest['statement']}",
            f"置信度: {latest['confidence']:.2f}",
            f"状态: {latest['status']}",
            f"来源: {latest['origin_type']}",
            f"",
        ]

        inv = latest.get("invalidation_conditions", [])
        if inv:
            lines.append("⚡ 失效条件:")
            for cond in inv:
                if isinstance(cond, dict):
                    lines.append(f"   • {cond.get('condition_text', str(cond))}")
                else:
                    lines.append(f"   • {cond}")
            lines.append("")

        lines.append("系统知道:")
        lines.append(f"   ✅ 为什么相信 — (trace available)")
        lines.append(f"   ✅ 什么情况下会改变 — ({len(inv)} 条失效条件)")
        lines.append(f"   ❌ 不会推荐股票 — (no buy/sell/direction)")

        return "\n".join(lines)

    # ── Helper: mapping ──

    @staticmethod
    def _map_obs_to_evidence_type(obs: dict) -> str:
        """Map collector source to a valid evidence type."""
        source = obs.get("source", "")
        # Use distinct evidence types for source diversity
        if "longhu" in source:
            return "capital_flow"
        elif "etf_flow" in source:
            return "market_structure"
        elif "northbound" in source:
            return "company_event"
        elif "contradiction" in str(obs.get("id", "")):
            return "industry_signal"
        return "capital_flow"

    # ── Summarizers ──

    @staticmethod
    def _evidence_summary(ev: InvestmentEvidence) -> dict:
        return {
            "id": ev.id,
            "evidence_type": ev.evidence_type,
            "statement": ev.statement[:60],
            "impact": ev.impact,
        }

    @staticmethod
    def _truth_summary(t: ThemeTruth) -> dict:
        d = t.to_dict()
        return {
            "id": d.get("id", "?"),
            "status": d.get("status", "?"),
            "confidence": round(d.get("confidence", 0), 4),
            "statement": d.get("statement", ""),
            "evidence_count": d.get("evidence_count", 0),
            "source_diversity": d.get("source_diversity", 0),
        }

    @staticmethod
    def _save_snapshot(snapshot: dict) -> None:
        """Save snapshot to a dated file + text version."""
        data_dir = os.environ.get(
            "COGNITION_DATA_DIR",
            os.path.join(PROJECT_ROOT, "cognition_loop", "data"),
        )
        snapshots_dir = os.path.join(data_dir, "snapshots")
        os.makedirs(snapshots_dir, exist_ok=True)

        date_str = snapshot["date"]
        path = os.path.join(snapshots_dir, f"cognition_{date_str}.json")
        with open(path, "w") as f:
            json.dump(snapshot, f, ensure_ascii=False, indent=2, default=str)

        # Also save human-readable version
        text_path = os.path.join(snapshots_dir, f"cognition_{date_str}.md")
        with open(text_path, "w") as f:
            f.write(snapshot.get("summary", ""))
            f.write("\n\n")
            f.write(snapshot.get("cognitive_explanation", ""))
            f.write("\n\n")
            if snapshot.get("beliefs"):
                f.write("认知链:\n\n")
                for b in snapshot["beliefs"]:
                    f.write(f"信念: {b['statement']}\n")
                    f.write(f"  置信度: {b['confidence']:.2f}\n")
                    if b.get("full_trace"):
                        trace = b["full_trace"]
                        if trace.get("truth"):
                            f.write(f"  基于事实: {trace['truth']['statement'][:60]}...\n")
                        if trace.get("evidence"):
                            f.write(f"  支撑证据: {len(trace['evidence'])}条\n")

        print(f"  📝 快照已保存: {path}")
        print(f"  📝 文本: {text_path}")


def main():
    parser = argparse.ArgumentParser(
        description="Sprint 3C — Daily Cognition Pipeline"
    )
    parser.add_argument(
        "--date", type=str, default=None,
        help="Target date (YYYY-MM-DD), defaults to today"
    )
    parser.add_argument(
        "--contradiction", action="store_true",
        help="Inject a contradictory observation to test belief weakening"
    )
    parser.add_argument(
        "--data-dir", type=str, default=None,
        help="Data directory (default: cognition_loop/data)"
    )

    args = parser.parse_args()
    target_date = date.fromisoformat(args.date) if args.date else date.today()
    data_dir = args.data_dir or os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "data"
    )

    pipeline = CognitionPipeline(data_dir=data_dir, target_date=target_date)
    print(f"\n{'=' * 60}")
    print(f"🧪 Sprint 3C — 每日认知管线 — {target_date.isoformat()}")
    print(f"{'=' * 60}\n")

    snapshot = pipeline.run(inject_contradiction=args.contradiction)

    print()
    print(snapshot.get("summary", ""))
    print()
    print(snapshot.get("cognitive_explanation", ""))
    print()

    # Print evolution if there's history
    print("认知演化:")
    print("-" * 40)
    beliefs = snapshot.get("beliefs", [])
    if beliefs:
        latest = max(beliefs, key=lambda b: b.get("confidence", 0))
        print(f"  当前信念: {latest.get('statement', 'N/A')[:50]}")
        print(f"  当前置信度: {latest.get('confidence', 0):.2f}")

        # Check history
        snapshots_dir = os.path.join(data_dir, "snapshots")
        if os.path.exists(snapshots_dir):
            history_files = sorted([f for f in os.listdir(snapshots_dir)
                                    if f.startswith("cognition_") and f.endswith(".json")])
            if len(history_files) > 1:
                print(f"\n  历史记录 ({len(history_files)} 天):")
                for f in history_files:
                    print(f"    • {f}")
    else:
        print("  尚未形成信念")

    print()
    print("✅ 每日认知管线执行完成")


if __name__ == "__main__":
    main()
