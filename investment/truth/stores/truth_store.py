"""TruthStore — append-only persistence for ThemeTruth objects.

Truths are immutable once created. Re-assessment produces a new version
with updated state rather than mutating the old one.
"""

from __future__ import annotations

import json
import os
import fcntl
from typing import Any

from truth.models.theme_truth import ThemeTruth, TRUTH_STATUSES, TruthStatus


class TruthStore:
    """Append-only JSONL store for ThemeTruth objects."""

    def __init__(self, file_path: str):
        self.file_path = os.path.abspath(file_path)
        os.makedirs(os.path.dirname(self.file_path), exist_ok=True)

        if not os.path.exists(self.file_path):
            with open(self.file_path, "w") as f:
                f.write("")

        self._cache: list[ThemeTruth] | None = None

    # ── Write ──

    def save(self, truth: ThemeTruth) -> str:
        """Persist a truth. Returns its ID."""
        data = truth.to_dict()
        line = json.dumps(data, ensure_ascii=False) + "\n"

        with open(self.file_path, "a") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            f.write(line)
            fcntl.flock(f, fcntl.LOCK_UN)

        self._cache = None
        return truth.id

    def save_many(self, truths: list[ThemeTruth]) -> list[str]:
        ids = []
        lines = []
        for t in truths:
            lines.append(json.dumps(t.to_dict(), ensure_ascii=False) + "\n")
            ids.append(t.id)

        with open(self.file_path, "a") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            f.writelines(lines)
            fcntl.flock(f, fcntl.LOCK_UN)

        self._cache = None
        return ids

    # ── Read ──

    def list(self, filters: dict[str, Any] | None = None) -> list[ThemeTruth]:
        """Load all truths, optionally filtered.

        Filters (exact match): theme, status
        Filters (range): confidence_gte, confidence_lte
        """
        all_t = self._load_cache()
        if not filters:
            return list(all_t)

        results = []
        for t in all_t:
            match = True
            for key, value in filters.items():
                if key == "confidence_gte":
                    if t.confidence < value:
                        match = False
                elif key == "confidence_lte":
                    if t.confidence > value:
                        match = False
                elif callable(value):
                    attr = getattr(t, key, None)
                    if not value(attr):
                        match = False
                else:
                    attr = getattr(t, key, None)
                    if attr != value:
                        match = False
            if match:
                results.append(t)
        return results

    def get(self, truth_id: str) -> ThemeTruth | None:
        for t in self._load_cache():
            if t.id == truth_id:
                return t
        return None

    def count(self, filters: dict[str, Any] | None = None) -> int:
        return len(self.list(filters))

    def latest_for_theme(self, theme: str) -> ThemeTruth | None:
        """The most recent truth assessment for a specific theme."""
        all_t = [t for t in self._load_cache() if t.theme == theme]
        if not all_t:
            return None
        return max(all_t, key=lambda t: t.last_assessed)

    def by_status(self, status: str) -> list[ThemeTruth]:
        return self.list({"status": status})

    def active(self) -> list[ThemeTruth]:
        """Truths that are currently active (not invalidated)."""
        return [
            t for t in self._load_cache()
            if t.status != TruthStatus.INVALIDATED
        ]

    # ── Internal ──

    def _load_cache(self) -> list[ThemeTruth]:
        if self._cache is not None:
            return self._cache

        truths = []
        if os.path.exists(self.file_path) and os.path.getsize(self.file_path) > 0:
            with open(self.file_path) as f:
                for line in f:
                    line = line.strip()
                    if line:
                        try:
                            data = json.loads(line)
                            truths.append(ThemeTruth.from_dict(data))
                        except (json.JSONDecodeError, KeyError):
                            continue
        self._cache = truths
        return truths
