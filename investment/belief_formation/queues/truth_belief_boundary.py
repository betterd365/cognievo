"""TruthBeliefBoundary — cognitive boundary between Truth and Belief layers.

This is NOT a message queue. It is the persistence layer for
cognitive boundary objects (BeliefProposals).

Constraint 1: Every proposal is a unique cognitive artifact, not a
data processing job. The boundary enforces that Truth never directly
modifies Belief.

Design:
- Append-only JSONL store
- Each proposal is retrieved, reviewed, and acted upon individually
- No batch processing, no auto-consume
"""

from __future__ import annotations

import json
import os
import fcntl
from typing import Any

from belief_formation.models.belief_proposal import BeliefProposal, ProposalStatus


class TruthBeliefBoundary:
    """The formal boundary between Truth Assessment and Belief Formation.

    Proposals cross this boundary individually, as cognitive artifacts.
    """

    def __init__(self, file_path: str):
        self.file_path = os.path.abspath(file_path)
        os.makedirs(os.path.dirname(self.file_path), exist_ok=True)

        if not os.path.exists(self.file_path):
            with open(self.file_path, "w") as f:
                f.write("")

        self._cache: list[BeliefProposal] | None = None

    # ── Write (append only) ──

    def submit(self, proposal: BeliefProposal) -> str:
        """Submit a proposal across the cognitive boundary.

        The proposal is stored as an immutable artifact. It can be
        reviewed, accepted, rejected, or expired — but never deleted.
        """
        line = json.dumps(proposal.to_dict(), ensure_ascii=False) + "\n"

        with open(self.file_path, "a") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            f.write(line)
            fcntl.flock(f, fcntl.LOCK_UN)

        self._cache = None
        return proposal.id

    # ── Read ──

    def list(self, filters: dict[str, Any] | None = None) -> list[BeliefProposal]:
        """List proposals, optionally filtered by exact attribute match."""
        all_p = self._load_cache()
        if not filters:
            return list(all_p)

        results = []
        for p in all_p:
            match = True
            for key, value in filters.items():
                if callable(value):
                    attr = getattr(p, key, None)
                    if not value(attr):
                        match = False
                else:
                    attr = getattr(p, key, None)
                    if attr != value:
                        match = False
            if match:
                results.append(p)
        return results

    def get(self, proposal_id: str) -> BeliefProposal | None:
        """Get the MOST RECENT version of a proposal."""
        found = None
        for p in self._load_cache():
            if p.id == proposal_id:
                found = p  # keep overwriting to get the last (most recent) occurrence
        return found

    def count(self, status: str | None = None) -> int:
        if status:
            return len(self.list({"status": status}))
        return len(self._load_cache())

    # ── Lifecycle management ──

    def mark_accept(self, proposal_id: str) -> BeliefProposal | None:
        """Accept a proposal (it will be used to create/update a Belief)."""
        return self._update_status(proposal_id, "accepted")

    def mark_reject(self, proposal_id: str, reason: str) -> BeliefProposal | None:
        """Reject a proposal. All rejections must carry a reason."""
        return self._update_status(proposal_id, "rejected", extra_fields={"rejection_reason": reason})

    def mark_expire(self, proposal_id: str) -> BeliefProposal | None:
        """Expire a proposal (truth invalidated or TTL exceeded)."""
        return self._update_status(proposal_id, "expired")

    def _update_status(self, proposal_id: str, new_status: str, extra_fields: dict | None = None) -> BeliefProposal | None:
        """Update a proposal's status by rewriting the store.

        Proposals are immutable artifacts. Status changes are recorded
        by writing a new entry with updated status (old entry preserved).
        """
        p = self.get(proposal_id)
        if not p:
            return None

        # Create updated version
        data = p.to_dict()
        data["status"] = new_status
        data["reviewed_at"] = _now_iso()
        if extra_fields:
            data.update(extra_fields)
        updated = BeliefProposal.from_dict(data)

        # Append (old entry remains in the log)
        self.submit(updated)
        return updated

    # ── Query helpers ──

    def pending(self) -> list[BeliefProposal]:
        """Proposals awaiting review."""
        return self.list({"status": "pending"})

    def active(self) -> list[BeliefProposal]:
        """Proposals that are still actionable."""
        return self.list(lambda s: s.status in ("pending", "reviewable"))

    def history_for_truth(self, truth_id: str) -> list[BeliefProposal]:
        return self.list({"truth_id": truth_id})

    def summary(self) -> dict[str, Any]:
        all_p = self._load_cache()
        by_status = {}
        for p in all_p:
            by_status[p.status] = by_status.get(p.status, 0) + 1
        return {
            "total": len(all_p),
            "by_status": by_status,
        }

    # ── Internal ──

    def _load_cache(self) -> list[BeliefProposal]:
        if self._cache is not None:
            return self._cache

        proposals = []
        if os.path.exists(self.file_path) and os.path.getsize(self.file_path) > 0:
            with open(self.file_path) as f:
                for line in f:
                    line = line.strip()
                    if line:
                        try:
                            data = json.loads(line)
                            proposals.append(BeliefProposal.from_dict(data))
                        except (json.JSONDecodeError, KeyError):
                            continue
        self._cache = proposals
        return proposals


def _now_iso() -> str:
    from datetime import datetime, timezone
    return datetime.now(timezone.utc).isoformat()
