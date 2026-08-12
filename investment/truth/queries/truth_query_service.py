"""TruthQueryService — read-only queries for ThemeTruth objects.

Answers:
- "What truths has the system established?"
- "What evidence supports this truth?"

Does NOT answer:
- "What stock should I buy?"
- "Which theme is best?"
"""

from __future__ import annotations

from typing import Any

from truth.models.theme_truth import ThemeTruth
from truth.stores.truth_store import TruthStore


class TruthQueryService:
    """Read-only query layer for theme truths."""

    def __init__(self, truth_store: TruthStore):
        self._store = truth_store

    # ── Status-based ──

    def established(self) -> list[ThemeTruth]:
        """All established truths."""
        return self._store.by_status("established_truth")

    def candidates(self) -> list[ThemeTruth]:
        """All truth candidates."""
        return self._store.by_status("truth_candidate")

    def insufficient(self) -> list[ThemeTruth]:
        """Themes with insufficient evidence."""
        return self._store.by_status("insufficient_evidence")

    def active(self) -> list[ThemeTruth]:
        """Active truths (candidate + established)."""
        return self._store.active()

    # ── Theme-based ──

    def for_theme(self, theme: str) -> ThemeTruth | None:
        """Most recent truth for a specific theme."""
        return self._store.latest_for_theme(theme)

    def history_for_theme(self, theme: str) -> list[ThemeTruth]:
        """All truth assessments for a theme (chronological)."""
        all_t = [t for t in self._store.list() if t.theme == theme]
        return sorted(all_t, key=lambda t: t.last_assessed)

    # ── Cross-theme ──

    def all_themes(self) -> list[str]:
        """List all themes that have been assessed."""
        themes: set[str] = set()
        for t in self._store.list():
            themes.add(t.theme)
        return sorted(themes)

    def summary(self) -> dict[str, Any]:
        """High-level truth landscape."""
        all_t = self._store.list()

        by_status = {}
        for t in all_t:
            by_status[t.status] = by_status.get(t.status, 0) + 1

        active_list = self.active()

        return {
            "total_assessments": len(all_t),
            "by_status": by_status,
            "active_truths": len(active_list),
            "established": len(by_status.get("established_truth", [])),
            "candidates": len(by_status.get("truth_candidate", [])),
            "themes_covered": len(set(t.theme for t in all_t)),
        }

    # ── Formatting ──

    def format_truth_landscape(self) -> str:
        """Human-readable overview of all truths."""
        active = self.active()
        if not active:
            return "暂无活跃事实判断"

        lines = ["📋 当前事实判断总览", ""]

        established = [t for t in active if t.status == "established_truth"]
        candidates = [t for t in active if t.status == "truth_candidate"]

        if established:
            lines.append("🟢 已确立事实:")
            for t in sorted(established, key=lambda x: -x.confidence):
                lines.append(
                    f"  [{t.theme}] {t.statement[:60]} "
                    f"(conf {t.confidence:.2f}, {t.evidence_count} ev, {t.source_diversity} sources)"
                )
            lines.append("")

        if candidates:
            lines.append("🟡 候选事实:")
            for t in sorted(candidates, key=lambda x: -x.confidence):
                lines.append(
                    f"  [{t.theme}] {t.statement[:60]} "
                    f"(conf {t.confidence:.2f}, {t.evidence_count} ev)"
                )
            lines.append("")

        return "\n".join(lines)

    def format_truth_detail(self, truth: ThemeTruth) -> str:
        """Human-readable detail for a single truth."""
        return "\n".join([
            f"📌 事实详情: {truth.id}",
            f"  主题: {truth.theme}",
            f"  状态: {truth.status_label()}",
            f"  声明: {truth.statement}",
            f"  置信度: {truth.confidence:.2f} (证据支持强度)",
            f"  证据数: {truth.evidence_count} (支持 {len(truth.supporting_evidence)}, 反对 {len(truth.contradicting_evidence)})",
            f"  来源多样性: {truth.source_diversity} 个类型",
            f"  最后评估: {truth.last_assessed[:10]}",
            f"  创建时间: {truth.created_at[:16]}",
        ])

    def format_truth_history(self, theme: str) -> str:
        """Chronological history of truth assessments for a theme."""
        history = self.history_for_theme(theme)
        if not history:
            return f"「{theme}」暂无评估历史"

        lines = [f"⏳ 事实评估历史: {theme}", ""]
        for t in history:
            icon = {
                "insufficient_evidence": "🔴",
                "truth_candidate": "🟡",
                "established_truth": "🟢",
                "invalidated": "⚫",
            }.get(t.status, "⚪")
            lines.append(
                f"  {icon} [{t.last_assessed[:10]}] {t.status_label():<12} "
                f"conf {t.confidence:.2f} | {t.statement[:50]}"
            )

        return "\n".join(lines)
