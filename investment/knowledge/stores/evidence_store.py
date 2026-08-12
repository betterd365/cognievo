"""EvidenceStore — append-only immutable persistence for BeliefEvidence.

Invariants (from SPRINT_1A_DESIGN.md):
- I2: Evidence is append-only. No update, no delete.
- I4: Store is PASSIVE. It NEVER evaluates evidence weight or relevance.
- I6: Schema changes are forward-only (new fields = None for old records).

Persistence: JSON Lines (`.jsonl`) under `.knowledge/evidence.jsonl`.
"""

from __future__ import annotations

import json
import os
import fcntl


DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "..", ".knowledge")
EVIDENCE_FILE = os.path.join(DATA_DIR, "evidence.jsonl")


class EvidenceStore:
    """Append-only immutable store for BeliefEvidence."""

    def __init__(self, filepath: str = EVIDENCE_FILE):
        self.filepath = filepath
        os.makedirs(os.path.dirname(filepath), exist_ok=True)
        self._cache: dict[str, dict] | None = None  # Lazy-loaded

    def add(self, evidence: "BeliefEvidence") -> str:
        """Append a new evidence entry. NO validation of content.

        Returns the evidence_id (for convenience).
        """
        from knowledge.models.evidence import BeliefEvidence

        line = json.dumps(evidence.to_dict(), ensure_ascii=False)
        with open(self.filepath, "a", encoding="utf-8") as f:
            fcntl.flock(f.fileno(), fcntl.LOCK_EX)
            f.write(line + "\n")
            f.flush()
        # Invalidate cache on write
        if self._cache is not None:
            self._cache[evidence.evidence_id] = evidence.to_dict()
        return evidence.evidence_id

    def get(self, evidence_id: str) -> "BeliefEvidence | None":
        """Retrieve by ID."""
        from knowledge.models.evidence import BeliefEvidence

        cache = self._load_cache()
        data = cache.get(evidence_id)
        if data is None:
            return None
        return BeliefEvidence.from_dict(data)

    def list(self, filters: dict | None = None) -> list["BeliefEvidence"]:
        """Filter by any field. Returns all if no filters."""
        from knowledge.models.evidence import BeliefEvidence

        cache = self._load_cache()
        results = []
        for data in cache.values():
            if self._matches(data, filters):
                results.append(BeliefEvidence.from_dict(data))
        return results

    def list_by_target(self, target_type: str, target_id: str) -> list["BeliefEvidence"]:
        """Quick filter by target_type + target_id."""
        return self.list({"target_type": target_type, "target_id": target_id})

    def count(self) -> int:
        """Total number of evidence entries."""
        return len(self._load_cache())

    def _load_cache(self) -> dict[str, dict]:
        """Lazy-load all evidence into memory.

        For Sprint 1A (few hundred objects), this is fine.
        Upgrade to indexed query in Sprint 3+.
        """
        if self._cache is not None:
            return self._cache

        self._cache = {}
        if not os.path.exists(self.filepath):
            return self._cache

        with open(self.filepath, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    try:
                        data = json.loads(line)
                        eid = data.get("evidence_id", "")
                        if eid:
                            self._cache[eid] = data
                    except json.JSONDecodeError:
                        continue
        return self._cache

    def _matches(self, data: dict, filters: dict | None) -> bool:
        """Check if an evidence entry matches all filter criteria."""
        if not filters:
            return True
        for key, value in filters.items():
            if key not in data:
                return False
            if data[key] != value:
                return False
        return True

    def clear_cache(self):
        """Reset cache (useful for testing)."""
        self._cache = None
