#!/usr/bin/env python3
"""
Sprint 3D — Multi-Theme Cognition State Engine

Runs Observation → Evidence → Truth → Belief for 3 themes simultaneously.
Generates Cognition State Report with day-over-day comparison and Cognitive Gaps.

Usage:
    python3 state_engine.py                     # today, all themes
    python3 state_engine.py --date 2026-07-23   # specific date
"""

import os
import sys
import json
import argparse
from datetime import date, timedelta
from typing import Any

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

from capital.collectors.longhu_collector import LonghuCollector
from capital.collectors.etf_collector import ETFCollector
from capital.collectors.northbound_collector import NorthboundCollector
from capital.normalizers.capital_normalizer import CapitalNormalizer
from capital.stores.capital_observation_store import CapitalObservationStore

from evidence.stores.evidence_store import EvidenceStore
from evidence.services.evidence_integration_service import EvidenceIntegrationService

from truth.stores.truth_store import TruthStore
from truth.services.truth_assessment_service import TruthAssessmentService

from belief_formation.queues.truth_belief_boundary import TruthBeliefBoundary
from belief_formation.services.belief_candidate_service import BeliefCandidateService

from knowledge.models.theme_belief import ThemeBelief
from knowledge.stores.theme_belief_store import ThemeBeliefStore
from knowledge.stores.evidence_store import EvidenceStore as KnowledgeEvidenceStore
from knowledge.services.belief_lifecycle_service import BeliefLifecycleService


# ── Configuration ────────────────────────────────────────────────────────

DATA_DIR = os.environ.get(
    "COGNITION_DATA_DIR",
    os.path.join(PROJECT_ROOT, "cognition_loop", "data"),
)

THEMES = {
    "AI基础设施": {
        "entities": ["浪潮信息", "中科曙光", "AI ETF", "科创AI"],
        "purpose": "persistence",
        "expected": "strengthen_weaken",
    },
    "机器人": {
        "entities": ["机器人", "工业机器人", "自动化", "伺服", "汇川技术", "埃斯顿", "机器"],
        "purpose": "weak_signal",
        "expected": "resist_belief",
    },
    "高股息": {
        "entities": ["红利ETF", "股息", "高分红", "红利低波", "中国神华", "红利"],
        "purpose": "decay",
        "expected": "fade_over_time",
    },
}


# ── State Engine ─────────────────────────────────────────────────────────

class CognitionStateEngine:
    """Multi-theme cognition pipeline that updates and compares state."""

    def __init__(self, data_dir: str, target_date: date | None = None):
        self.data_dir = data_dir
        self.target_date = target_date or date.today()
        os.makedirs(os.path.join(data_dir, "state"), exist_ok=True)
        os.makedirs(os.path.join(data_dir, "snapshots"), exist_ok=True)

        # Per-theme storage (separate dirs by theme to avoid collisions)
        self._stores = {}
        for theme in THEMES:
            theme_dir = os.path.join(data_dir, "stores", theme)
            os.makedirs(theme_dir, exist_ok=True)
            self._stores[theme] = self._build_stores(theme_dir)

    def _build_stores(self, theme_dir: str) -> dict:
        """Build all storage layers for one theme."""
        ev_store = EvidenceStore(os.path.join(theme_dir, "evidence.jsonl"))
        truth_store = TruthStore(os.path.join(theme_dir, "truth.jsonl"))
        belief_store = ThemeBeliefStore(
            os.path.join(theme_dir, "theme_belief.jsonl"),
            os.path.join(theme_dir, "belief_history.jsonl"),
        )
        knowledge_evidence = KnowledgeEvidenceStore(
            os.path.join(theme_dir, "knowledge_evidence.jsonl")
        )

        return {
            "obs_store": CapitalObservationStore(
                os.path.join(theme_dir, "observations.jsonl")
            ),
            "ev_store": ev_store,
            "truth_store": truth_store,
            "belief_store": belief_store,
            "knowledge_evidence": knowledge_evidence,
            "ev_service": EvidenceIntegrationService(ev_store),
            "truth_service": TruthAssessmentService(truth_store),
            "lifecycle": BeliefLifecycleService(belief_store, knowledge_evidence),
            "boundary": TruthBeliefBoundary(
                os.path.join(theme_dir, "proposals.jsonl")
            ),
            "candidate": None,  # lazy init
        }

    def _get_candidate(self, theme: str):
        """Lazy-init candidate service (needs stores ready)."""
        s = self._stores[theme]
        if s["candidate"] is None:
            s["candidate"] = BeliefCandidateService(
                s["boundary"], s["lifecycle"]
            )
        return s["candidate"]

    # ── Core Pipeline ──

    def run(self) -> dict[str, Any]:
        """Run the full multi-theme cognition pipeline."""
        today = self.target_date.isoformat()
        yesterday_state = self._load_yesterday_state()

        # Step 1: Collect ALL observations (once)
        all_observations = self._collect_all_observations()

        # Step 2: Classify into themes
        theme_observations = self._classify_observations(all_observations)

        # Step 3: Run pipeline per theme
        theme_states = {}
        for theme in THEMES:
            obs_list = theme_observations.get(theme, [])
            theme_states[theme] = self._run_theme(theme, obs_list)

        # Step 4: Compute cognitive gaps per theme
        for theme, state in theme_states.items():
            state["cognitive_gap"] = self._compute_cognitive_gap(theme, state)

        # Step 5: Compute state changes vs yesterday
        state_changes = self._compute_changes(theme_states, yesterday_state)

        # Step 6: Build final state
        final_state = {
            "date": today,
            "day": self._day_number(yesterday_state),
            "themes": theme_states,
            "changes": state_changes,
            "observations_summary": {
                "total": len(all_observations),
                "classified": sum(len(v) for v in theme_observations.values()),
                "by_theme": {t: len(v) for t, v in theme_observations.items()},
                "unclassified": len(all_observations) -
                    sum(len(v) for v in theme_observations.values()),
            },
            "generated_at": today,
        }

        # Save state
        self._save_state(final_state)
        return final_state

    def _collect_all_observations(self) -> list[dict]:
        """Collect raw observations from all sources + theme-specific data."""
        collectors = [
            ("longhu", LonghuCollector()),
            ("etf", ETFCollector()),
            ("northbound", NorthboundCollector()),
        ]
        normalizer = CapitalNormalizer()
        all_obs = []

        for source_name, collector in collectors:
            try:
                raw_records = collector.collect(self.target_date)
                for raw in raw_records:
                    normalized = normalizer.normalize(raw)
                    for obs in normalized:
                        d = obs.to_dict()
                        all_obs.append(d)
            except Exception as e:
                all_obs.append({
                    "id": f"error-{source_name}",
                    "source": source_name,
                    "error": str(e),
                })

        # Inject theme-specific mock data for 机器人 and 高股息
        all_obs.extend(self._generate_theme_observations())
        return all_obs

    def _generate_theme_observations(self) -> list[dict]:
        """Generate observations for themes not covered by mock collectors."""
        obs_list = []
        date_str = self.target_date.isoformat()

        # Day-based variation for realism
        day_num = (self.target_date - date(2026, 7, 13)).days

        # ── 机器人 observations (genuinely weak - single source, low diversity) ──
        robot_strength = max(0, min(1.0, (day_num - 3) / 10))  # grows slowly from day 4
        if robot_strength > 0:
            # Only ONE observation type from ONE source — insufficient diversity
            obs_list.append({
                "id": f"robot-lh-{date_str}",
                "source": "longhu",
                "observation_type": "institution_net_buy",
                "entity": "汇川技术",
                "value": 200_000_000 * robot_strength,
                "confidence": 0.40,
                "timestamp": date_str,
                "collected_at": date_str,
                "summary": f"[longhu] 汇川技术: institution_net_buy {int(200_000_000 * robot_strength)}",
            })

        # ── 高股息 observations (strong early, then decay into negative) ──
        dividend_strength = max(0, min(1.0, 1.0 - day_num / 12))   # decays: 1.0 → 0
        if dividend_strength > 0.3:
            # Early: strong inflows
            obs_list.append({
                "id": f"div-eff-{date_str}",
                "source": "etf_flow",
                "observation_type": "etf_net_inflow",
                "entity": "红利ETF",
                "value": 500_000_000 * dividend_strength,
                "confidence": 0.80,
                "timestamp": date_str,
                "collected_at": date_str,
                "summary": f"[etf] 红利ETF: etf_net_inflow {int(500_000_000 * dividend_strength)}",
            })
            obs_list.append({
                "id": f"div-lh-{date_str}",
                "source": "longhu",
                "observation_type": "institution_gross_buy",
                "entity": "中国神华",
                "value": 150_000_000 * dividend_strength,
                "confidence": 0.75,
                "timestamp": date_str,
                "collected_at": date_str,
                "summary": f"[longhu] 中国神华: institution_gross_buy {int(150_000_000 * dividend_strength)}",
            })
        elif dividend_strength > 0:
            # Late: money rotates OUT — negative flows
            outflow = int((1 - dividend_strength) * 800_000_000)
            obs_list.append({
                "id": f"div-out-{date_str}",
                "source": "etf_flow",
                "observation_type": "etf_net_outflow",
                "entity": "红利ETF",
                "value": -outflow,
                "confidence": 0.75,
                "timestamp": date_str,
                "collected_at": date_str,
                "summary": f"[etf] 红利ETF: etf_net_outflow {outflow}",
            })

        return obs_list

    def _classify_observations(self, observations: list[dict]) -> dict[str, list[dict]]:
        """Classify observations into themes based on entity keywords."""
        classified = {t: [] for t in THEMES}

        for obs in observations:
            if "error" in obs:
                continue
            entity = obs.get("entity", "")
            obs_type = obs.get("observation_type", "")
            raw = obs.get("raw", {})

            # Match against theme entities
            matched_themes = set()
            for theme, config in THEMES.items():
                for kw in config["entities"]:
                    if kw in entity or kw in obs_type or kw in str(raw):
                        matched_themes.add(theme)
                        break

            # Priority: if multiple matches, pick the most specific
            if "AI基础设施" in matched_themes:
                theme = "AI基础设施"
            elif "机器人" in matched_themes:
                theme = "机器人"
            elif "高股息" in matched_themes:
                theme = "高股息"
            else:
                continue  # uncategorized

            classified[theme].append(obs)

        return classified

    def _run_theme(self, theme: str, observations: list[dict]) -> dict:
        """Run the full O→E→T→B pipeline for one theme."""
        result = {
            "theme": theme,
            "observations": len(observations),
            "evidence": [],
            "truth": None,
            "belief": None,
            "truth_status": "no_observations",
        }

        if not observations:
            return result

        s = self._stores[theme]

        # Observations → Evidence
        evidence_list = []
        for obs in observations:
            ev = self._create_evidence(s, theme, obs)
            if ev:
                evidence_list.append(ev)
        result["evidence"] = evidence_list
        result["observations"] = len(observations)

        # Evidence → Truth (with recency filtering)
        all_ev = s["ev_store"].list()
        theme_ev = [ev for ev in all_ev if theme in (ev.statement or "")]

        # Apply recency filter: only evidence from last 5 trading days
        # This prevents indefinite accumulation and enables decay
        cutoff = self.target_date - timedelta(days=10)  # ~5 trading days back
        cutoff_str = cutoff.isoformat()
        recent_ev = [ev for ev in theme_ev if (ev.timestamp or "") >= cutoff_str]

        # Reject: insufficient evidence diversity for belief formation
        source_types = set(ev.evidence_type for ev in recent_ev if hasattr(ev, 'evidence_type'))
        if len(recent_ev) < 3 or len(source_types) < 2:
            result["truth_status"] = "insufficient_evidence"
            result["cognitive_note"] = (
                f"Filtered: {len(theme_ev)} total, {len(recent_ev)} recent, "
                f"{len(source_types)} source types"
            )
            return result

        try:
            truth = s["truth_service"].assess_theme(theme, recent_ev)
            if truth:
                t = truth.to_dict()
                result["truth"] = {
                    "id": t.get("id", ""),
                    "status": t.get("status", ""),
                    "confidence": round(t.get("confidence", 0), 4),
                    "statement": t.get("statement", ""),
                    "evidence_count": t.get("evidence_count", 0),
                    "source_diversity": t.get("source_diversity", 0),
                    "temporal_span": t.get("temporal_span", 0),
                }
                result["truth_status"] = t.get("status", "unknown")
            else:
                result["truth_status"] = "insufficient_evidence"
                return result
        except Exception as e:
            result["truth_status"] = f"error: {e}"
            return result

        # Truth → Belief (only if truth is established_truth)
        if result["truth_status"] == "established_truth":
            full_truth = next(
                (t for t in s["truth_store"].list() if t.id == result["truth"]["id"]),
                None
            )
            if full_truth:
                candidate = self._get_candidate(theme)
                proposal = candidate.create_proposal_from_truth(full_truth)
                if proposal and proposal.status == "pending":
                    candidate.accept_proposal(proposal.id)

                # Get the latest belief
                beliefs = self._get_theme_beliefs(theme)
                if beliefs:
                    latest = max(beliefs, key=lambda b: b.get("confidence", 0))
                    result["belief"] = latest

        return result

    def _create_evidence(self, stores: dict, theme: str, obs: dict) -> dict | None:
        """Create evidence from a single observation."""
        if "error" in obs:
            return None

        try:
            ev_type = self._evidence_type(obs)
            obs_type = obs.get("observation_type", "")
            val = obs.get("value", 0)
            impact = "positive" if "buy" in obs_type or "inflow" in obs_type or val > 0 else "negative"

            ev = stores["ev_service"].create_evidence(
                evidence_type=ev_type,
                statement=f"{theme}: [{obs.get('source','?')}] {obs.get('entity','?')}: {obs_type} {val:.0f}",
                impact=impact,
                confidence=obs.get("confidence", 0.7),
                source_quality="medium",
                timestamp=obs.get("timestamp", obs.get("collected_at")),
            )

            return {
                "id": ev.id,
                "type": ev.evidence_type,
                "impact": ev.impact,
            }
        except Exception as e:
            return {"error": str(e)}

    # ── Cognitive Gap ──

    def _compute_cognitive_gap(self, theme: str, state: dict) -> dict:
        """Compute what the system knows it doesn't know."""
        gap = {
            "missing_evidence_types": [],
            "key_unknowns": [],
            "needed_to_upgrade": None,
            "gap_reason": "",
        }

        truth = state.get("truth")
        belief = state.get("belief")

        if not truth:
            gap["gap_reason"] = "insufficient data to form truth"
            gap["key_unknowns"] = ["need more observations from diverse sources"]
            return gap

        # Check missing evidence types from the 6 valid types
        ALL_EVIDENCE_TYPES = ["capital_flow", "policy_change", "financial_result",
                              "industry_signal", "company_event", "market_structure"]
        ev_types_present = set(e["type"] for e in state.get("evidence", []) if "type" in e)
        missing = sorted(set(ALL_EVIDENCE_TYPES) - ev_types_present)
        gap["missing_evidence_types"] = missing

        # Key unknowns derived from theme
        if theme == "AI基础设施":
            gap["key_unknowns"] = [
                "服务器订单持续性（financial_result缺失）",
                "利润兑现速度（financial_result缺失）",
                "海外AI需求（policy_change缺失）",
            ]
        elif theme == "机器人":
            gap["key_unknowns"] = [
                "机构资金流入规模（capital_flow不足）",
                "产业政策支持（policy_change缺失）",
                "产业链验证（industry_signal缺失）",
            ]
        elif theme == "高股息":
            gap["key_unknowns"] = [
                "股息率变化趋势（financial_result缺失）",
                "资金切换速度（capital_flow跟踪不足）",
            ]

        # Upgrade conditions
        if belief:
            conf = belief.get("confidence", 0)
            if conf < 0.5:
                gap["needed_to_upgrade"] = {
                    "threshold": 0.6,
                    "current_gap": f"{conf:.2f} → 0.60",
                    "missing": f"+{max(0, len(missing))} evidence type(s)",
                }
        elif truth.get("status") == "insufficient_evidence":
            gap["needed_to_upgrade"] = {"threshold": "established_truth", "missing": "more diverse evidence"}
        else:
            gap["gap_reason"] = "no belief formed yet"

        # Gap reason summary
        if belief and truth:
            t_conf = truth.get("confidence", 0)
            b_conf = belief.get("confidence", 0)
            gap["gap_reason"] = f"Belief ({b_conf:.2f}) < Truth ({t_conf:.2f}) — gap penalty applied"
        elif belief:
            gap["gap_reason"] = "Belief formed with gap penalty"
        elif truth:
            gap["gap_reason"] = f"Truth exists ({truth.get('status')}) but no belief yet"

        return gap

    # ── State Comparison ──

    def _compute_changes(self, current: dict, yesterday: dict | None) -> dict:
        """Compare today's state to yesterday's."""
        changes = {}

        for theme in THEMES:
            now = current.get(theme, {})
            before = (yesterday or {}).get("themes", {}).get(theme, {})

            now_belief = now.get("belief")
            before_belief = before.get("belief")

            theme_change = {
                "belief_change": None,
                "evidence_delta": 0,
                "truth_status_change": None,
                "direction": "unchanged",
            }

            # Belief confidence change
            if now_belief and before_belief:
                now_conf = now_belief.get("confidence", 0)
                before_conf = before_belief.get("confidence", 0)
                diff = round(now_conf - before_conf, 4)
                theme_change["belief_change"] = {
                    "from": before_conf,
                    "to": now_conf,
                    "diff": diff,
                }
                if diff > 0.005:
                    theme_change["direction"] = "strengthening"
                elif diff < -0.005:
                    theme_change["direction"] = "weakening"
                else:
                    theme_change["direction"] = "stable"
            elif now_belief and not before_belief:
                theme_change["direction"] = "new_belief"
                theme_change["belief_change"] = {"from": None, "to": now_belief.get("confidence", 0)}
            elif not now_belief and before_belief:
                theme_change["direction"] = "lost_belief"

            # Evidence count delta
            before_ev = len(before.get("evidence", []) or [])
            now_ev = len(now.get("evidence", []) or [])
            theme_change["evidence_delta"] = now_ev - before_ev

            # Truth status change
            before_status = before.get("truth_status", "none")
            now_status = now.get("truth_status", "none")
            if before_status != now_status:
                theme_change["truth_status_change"] = f"{before_status} → {now_status}"

            changes[theme] = theme_change

        return changes

    # ── Persistence ──

    def _load_yesterday_state(self) -> dict | None:
        """Load previous day's state for comparison."""
        state_dir = os.path.join(self.data_dir, "state")
        state_file = os.path.join(state_dir, "latest.json")
        if os.path.exists(state_file):
            try:
                with open(state_file) as f:
                    return json.load(f)
            except (json.JSONDecodeError, IOError):
                pass
        return None

    def _day_number(self, yesterday_state: dict | None) -> int:
        """Compute the run day number (increment from previous)."""
        if yesterday_state and "day" in yesterday_state:
            return yesterday_state["day"] + 1
        return 1

    def _save_state(self, state: dict) -> None:
        """Persist the state for tomorrow's comparison."""
        state_dir = os.path.join(self.data_dir, "state")
        os.makedirs(state_dir, exist_ok=True)

        # Save as latest.json (overwrites)
        path = os.path.join(state_dir, "latest.json")
        with open(path, "w") as f:
            json.dump(state, f, ensure_ascii=False, indent=2, default=str)

        # Also save date-stamped version
        dated_path = os.path.join(state_dir, f"state_{state['date']}.json")
        with open(dated_path, "w") as f:
            json.dump(state, f, ensure_ascii=False, indent=2, default=str)

    # ── Helpers ──

    def _get_theme_beliefs(self, theme: str) -> list[dict]:
        """Get beliefs for a theme."""
        s = self._stores[theme]
        beliefs = []
        for b in s["belief_store"].list():
            if b.name and theme in b.name:
                beliefs.append({
                    "id": b.id,
                    "statement": b.statement,
                    "confidence": b.confidence,
                    "status": b.status,
                    "origin_type": b.origin_type,
                    "source_truth_id": b.source_truth_id,
                    "invalidation_conditions": b.invalidation_conditions,
                    "evidence_ids": b.evidence_ids,
                })
        return beliefs

    @staticmethod
    def _evidence_type(obs: dict) -> str:
        """Map observation to evidence type."""
        source = obs.get("source", "")
        if "longhu" in source:
            return "capital_flow"
        elif "etf_flow" in source:
            return "market_structure"
        elif "northbound" in source:
            return "company_event"
        return "capital_flow"


# ── Report Generator ─────────────────────────────────────────────────────

def generate_report(state: dict) -> str:
    """生成中文认知状态报告，优先可读性和决策可理解性。"""
    lines = []
    day = state.get("day", "?")
    date_str = state["date"]
    themes = state.get("themes", {})
    changes = state.get("changes", {})

    # ── 标题区 ──
    lines.append(f"🧠 CogniEvo 认知状态报告 · 第 {day} 天")
    lines.append(f"📅 {date_str}")
    lines.append("")

    # ── Section 1: 总览仪表板 ──
    dir_icons = {
        "strengthening": "📈 强化中",
        "weakening": "📉 减弱中",
        "stable": "➡️ 稳定",
        "new_belief": "🆕 新形成",
        "lost_belief": "❌ 信念丢失",
        "unchanged": "➡️ 无变化",
        "insufficient_evidence": "⏸ 证据不足",
    }

    lines.append("┌─ 1️⃣ 主题总览 ────────────────────────────────────┐")
    lines.append("")

    for theme, config in THEMES.items():
        ts = themes.get(theme, {})
        belief = ts.get("belief")
        change = changes.get(theme, {})
        direction = change.get("direction", "unchanged")
        direction_label = dir_icons.get(direction, direction)

        # 一行主题状态管线
        status_indicators = []

        # 是否有信念
        if belief:
            conf = belief.get("confidence", 0)
            status_indicators.append(f"信念 {conf:.2f}")
        else:
            status_indicators.append("无信念")

        # Truth 状态
        truth_s = ts.get("truth_status", "none")
        truth_labels = {
            "forming": "Truth 形成中",
            "formed": "Truth 已形成",
            "stable": "Truth 稳定",
            "insufficient": "Truth 不足",
            "none": "无 Truth",
        }
        status_indicators.append(truth_labels.get(truth_s, truth_s))

        # 证据数量
        ev_list = ts.get("evidence", [])
        status_indicators.append(f"{len(ev_list)} 条证据")

        line = f"  {direction_label} · {' · '.join(status_indicators)}"
        lines.append(f"  **{theme}** ({config['purpose']})")
        lines.append(f"  {line}")

        # 信念变化方向（昨日→今日）
        if change.get("belief_change"):
            bc = change["belief_change"]
            if bc.get("from") is not None:
                diff = bc.get("diff", 0)
                if diff > 0:
                    arrow = "📈"
                elif diff < 0:
                    arrow = "📉"
                else:
                    arrow = "➡️"
                lines.append(f"  {arrow} 置信度: {bc['from']:.4f} → {bc['to']:.4f} ({diff:+.4f})")
            else:
                lines.append(f"  🆕 新信念, 置信度 {bc['to']:.4f}")

        # 信念陈述（仅当有信念时显示）
        if belief:
            stmt = belief.get("statement", "")
            if stmt:
                # 控制在60字内
                display = stmt[:64] + ("…" if len(stmt) > 64 else "")
                lines.append(f"  💬 {display}")

        # 今日新增证据
        ev_delta = change.get("evidence_delta", 0)
        if ev_delta:
            lines.append(f"  📥 新增 {ev_delta:+d} 条证据")

        lines.append("")

    # ── Section 2: 证据概览 ──
    lines.append("┌─ 2️⃣ 今日证据概览 ─────────────────────────────────┐")
    lines.append("")

    obs_summary = state.get("observations_summary", {})
    obs_total = obs_summary.get("total", 0)
    obs_classified = obs_summary.get("classified", 0)
    obs_unclassified = obs_summary.get("unclassified", 0)
    lines.append(f"  共采集 {obs_total} 条观察，分类 {obs_classified} 条，未分类 {obs_unclassified} 条")
    if obs_unclassified:
        lines.append(f"  ⚠️ 有 {obs_unclassified} 条观察未归类到任何主题")
    lines.append("")

    for theme in THEMES:
        ts = themes.get(theme, {})
        ev_list = ts.get("evidence", [])
        if ev_list:
            positive = sum(1 for e in ev_list if e.get("impact") == "positive")
            negative = sum(1 for e in ev_list if e.get("impact") == "negative")
            types = list(set(e.get("type", "?") for e in ev_list if "type" in e))
            lines.append(f"  **{theme}**: {len(ev_list)} 条证据（🟢 利好 {positive} · 🔴 利空 {negative}）")
            lines.append(f"    📂 来源类型: {' · '.join(types)}")
        else:
            lines.append(f"  **{theme}**: 暂无证据")

    lines.append("")

    # ── Section 3: 信念风险与失效条件 ──
    risk_found = False
    for theme in THEMES:
        ts = themes.get(theme, {})
        belief = ts.get("belief")
        if belief:
            inv = belief.get("invalidation_conditions", [])
            if inv:
                if not risk_found:
                    lines.append("┌─ 3️⃣ 信念风险 ─────────────────────────────────────┐")
                    lines.append("")
                    risk_found = True
                lines.append(f"  ⚠️ **{theme}** 如果出现以下情况，当前信念将失效：")
                for cond in inv:
                    if isinstance(cond, dict):
                        lines.append(f"    · {cond.get('condition_text', str(cond))}")
                    else:
                        lines.append(f"    · {cond}")
                lines.append("")

    # ── Section 4: 认知盲区（知道自己不知道什么） ──
    gap_found = False
    for theme in THEMES:
        ts = themes.get(theme, {})
        gap = ts.get("cognitive_gap", {})
        key_unknowns = gap.get("key_unknowns", [])
        missing_types = gap.get("missing_evidence_types", [])
        gap_reason = gap.get("gap_reason", "")
        upgrade = gap.get("needed_to_upgrade")

        if key_unknowns or missing_types or gap_reason or upgrade:
            if not gap_found:
                lines.append("┌─ 4️⃣ 认知盲区 ─────────────────────────────────────┐")
                lines.append("")
                gap_found = True
            lines.append(f"  ❓ **{theme}** 不知道什么：")
            for u in key_unknowns:
                lines.append(f"    · {u}")
            if missing_types:
                lines.append(f"    缺失证据类型: {' · '.join(missing_types)}")
            if gap_reason:
                lines.append(f"    原因: {gap_reason}")
            if upgrade:
                lines.append(f"    要提升需要: {upgrade.get('missing', '?')}")
            lines.append("")

    # ── Section 5: 昨日 vs 今日 ──
    lines.append("┌─ 5️⃣ 昨日 → 今日 ──────────────────────────────────┐")
    lines.append("")

    for theme, change in changes.items():
        direction = change.get("direction", "unchanged")
        label = dir_icons.get(direction, direction)
        evidence_text = ""
        ev_delta = change.get("evidence_delta", 0)
        if ev_delta:
            evidence_text = f" · 新增 {ev_delta:+d} 条证据"
        lines.append(f"  **{theme}**: {label}{evidence_text}")

        if change.get("belief_change"):
            bc = change["belief_change"]
            if bc.get("from") is not None:
                diff = bc.get("diff", 0)
                if diff > 0:
                    arrow = "📈"
                elif diff < 0:
                    arrow = "📉"
                else:
                    arrow = "➡️"
                lines.append(f"  {arrow} 昨日 {bc['from']:.4f} → 今日 {bc['to']:.4f}")
        lines.append("")

    # ── 分隔线 ──
    lines.append("—" * 48)
    lines.append(f"✅ 认知状态报告 · 第 {day} 天 · 完成于 {__import__('datetime').datetime.now().strftime('%H:%M')}")

    return "\n".join(lines)


# ── CLI ──────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Sprint 3D — 多主题认知状态引擎，每日生成中文认知报告"
    )
    parser.add_argument("--date", type=str, default=None)
    parser.add_argument("--data-dir", type=str, default=None)

    args = parser.parse_args()
    target_date = date.fromisoformat(args.date) if args.date else date.today()
    data_dir = args.data_dir or os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "data"
    )

    engine = CognitionStateEngine(data_dir=data_dir, target_date=target_date)
    state = engine.run()

    report = generate_report(state)
    print(report)

    # Save report to snapshot dir
    snapshots_dir = os.path.join(data_dir, "snapshots")
    os.makedirs(snapshots_dir, exist_ok=True)
    report_path = os.path.join(snapshots_dir, f"cognition_state_{target_date.isoformat()}.md")
    with open(report_path, "w") as f:
        f.write(report)
    json_path = os.path.join(snapshots_dir, f"cognition_state_{target_date.isoformat()}.json")
    with open(json_path, "w") as f:
        json.dump(state, f, ensure_ascii=False, indent=2, default=str)

    print(f"\n📝  Report saved: {report_path}")


if __name__ == "__main__":
    main()
