"""EvidenceStore — append-only persistence for InvestmentEvidence objects.

Evidence is immutable. Written once, never modified.
Thread-safe via file locking.
"""

from __future__ import annotations

import json
import os
import fcntl
from typing import Any

from evidence.models.investment_evidence import InvestmentEvidence, EvidenceType, EvidenceImpact


class EvidenceStore:
    """Append-only JSONL store for evidence objects."""

    def __init__(self, file_path: str):
        self.file_path = os.path.abspath(file_path)
        os.makedirs(os.path.dirname(self.file_path), exist_ok=True)

        if not os.path.exists(self.file_path):
            with open(self.file_path, "w") as f:
                f.write("")

        self._cache: list[InvestmentEvidence] | None = None

    # ── Write ──

    def save(self, evidence: InvestmentEvidence) -> str:
        """Persist one evidence object. Returns its ID."""
        data = evidence.to_dict()
        line = json.dumps(data, ensure_ascii=False) + "\n"

        with open(self.file_path, "a") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            f.write(line)
            fcntl.flock(f, fcntl.LOCK_UN)

        self._cache = None
        return evidence.id

    def save_many(self, evidences: list[InvestmentEvidence]) -> list[str]:
        """Batch persist evidence objects. Returns list of IDs."""
        ids = []
        lines = []
        for ev in evidences:
            lines.append(json.dumps(ev.to_dict(), ensure_ascii=False) + "\n")
            ids.append(ev.id)

        with open(self.file_path, "a") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            f.writelines(lines)
            fcntl.flock(f, fcntl.LOCK_UN)

        self._cache = None
        return ids

    # ── Read ──

    def list(self, filters: dict[str, Any] | None = None) -> list[InvestmentEvidence]:
        """Load all evidence, optionally filtered.

        Supported filters (exact match):
            evidence_type, impact, source_quality, supports

        Supported filters (range):
            timestamp_gte, timestamp_lte (ISO date strings)
        """
        all_ev = self._load_cache()
        if not filters:
            return list(all_ev)

        results = []
        for ev in all_ev:
            match = True
            for key, value in filters.items():
                if key == "timestamp_gte":
                    if ev.timestamp[:10] < value:
                        match = False
                elif key == "timestamp_lte":
                    if ev.timestamp[:10] > value:
                        match = False
                elif callable(value):
                    attr = getattr(ev, key, None)
                    if not value(attr):
                        match = False
                else:
                    attr = getattr(ev, key, None)
                    if attr != value:
                        match = False
            if match:
                results.append(ev)
        return results

    def get(self, ev_id: str) -> InvestmentEvidence | None:
        """Fetch a single evidence by ID."""
        for ev in self._load_cache():
            if ev.id == ev_id:
                return ev
        return None

    def count(self, filters: dict[str, Any] | None = None) -> int:
        return len(self.list(filters))

    def latest(self, n: int = 10) -> list[InvestmentEvidence]:
        """Return the N most recent evidence entries."""
        all_ev = self._load_cache()
        return list(reversed(all_ev))[:n]

    def by_supports(self, theme: str) -> list[InvestmentEvidence]:
        """All evidence supporting a specific theme/belief context."""
        return self.list({"supports": theme})

    def by_type(self, ev_type: str) -> list[InvestmentEvidence]:
        """All evidence of a specific type."""
        return self.list({"evidence_type": ev_type})

    def by_observation(self, obs_id: str) -> list[InvestmentEvidence]:
        """All evidence that references a specific observation."""
        all_ev = self._load_cache()
        return [ev for ev in all_ev if obs_id in ev.observation_ids]

    # ── Internal ──

    def _load_cache(self) -> list[InvestmentEvidence]:
        if self._cache is not None:
            return self._cache

        evidences = []
        if os.path.exists(self.file_path) and os.path.getsize(self.file_path) > 0:
            with open(self.file_path) as f:
                for line in f:
                    line = line.strip()
                    if line:
                        try:
                            data = json.loads(line)
                            evidences.append(InvestmentEvidence.from_dict(data))
                        except (json.JSONDecodeError, KeyError):
                            continue
        self._cache = evidences
        return evidences
