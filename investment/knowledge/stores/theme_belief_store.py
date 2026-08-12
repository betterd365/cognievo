"""ThemeBeliefStore — CRUD + versioning persistence for ThemeBelief.

This is the primary store of the Knowledge Persistence Layer.

Invariants (from SPRINT_1A_DESIGN.md):
- I1: Store does NOT produce cognition. No scoring, ranking, evaluation.
- I3: Belief history is IMMUTABLE. No rewrite, no purge.
- I5: Memory objects cannot generate decisions. Query-only at output.
- I6: Schema changes are forward-only.

Persistence: JSON Lines under `.knowledge/`:
  - `.knowledge/themes.jsonl` — current state of all ThemeBeliefs
  - `.knowledge/versions/theme_versions.jsonl` — append-only version log
"""

from __future__ import annotations

import json
import os
import fcntl
from copy import deepcopy
from datetime import datetime, timezone


DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "..", ".knowledge")
THEMES_FILE = os.path.join(DATA_DIR, "themes.jsonl")
VERSIONS_DIR = os.path.join(DATA_DIR, "versions")
THEME_VERSIONS_FILE = os.path.join(VERSIONS_DIR, "theme_versions.jsonl")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class ThemeBeliefStore:
    """Persistence for ThemeBelief objects with auto-versioning."""

    def __init__(self, filepath: str = THEMES_FILE,
                 versions_filepath: str = THEME_VERSIONS_FILE):
        self.filepath = filepath
        self.versions_filepath = versions_filepath
        os.makedirs(os.path.dirname(filepath), exist_ok=True)
        os.makedirs(VERSIONS_DIR, exist_ok=True)
        self._cache: dict[str, dict] | None = None

    # ── CRUD ──

    def create(self, theme: "ThemeBelief") -> str:
        """Persist a new ThemeBelief. Returns its ID.

        The first version is automatically recorded.
        """
        from knowledge.models.theme_belief import ThemeBelief

        cache = self._load_cache()
        if theme.id in cache:
            raise ValueError(f"ThemeBelief '{theme.id}' already exists")

        # Ensure first version is recorded
        if not theme.history:
            from knowledge.models.belief_version import BeliefVersion
            v = BeliefVersion(
                version=1,
                changed_by="manual",
                change_reason="Initial creation",
                new_confidence=theme.confidence,
                new_status=theme.status,
                snapshot=theme.to_dict(),
            )
            theme.add_version(v)

        # Write to themes file (current state)
        self._write_theme(theme.to_dict())

        # Append version to version log
        if theme.history:
            self._append_version(theme.id, theme.history[-1].to_dict())

        cache[theme.id] = theme.to_dict()
        return theme.id

    def get(self, theme_id: str) -> "ThemeBelief | None":
        """Retrieve a ThemeBelief by ID."""
        from knowledge.models.theme_belief import ThemeBelief

        cache = self._load_cache()
        data = cache.get(theme_id)
        if data is None:
            return None
        # Reconstruct — merge with version history for point-in-time accuracy
        return self._reconstruct(theme_id)

    def update(self, theme_id: str, changes: dict,
               _at_timestamp: str | None = None) -> "ThemeBelief":
        """Apply changes to a ThemeBelief. Auto-increments version.

        Args:
            theme_id: The belief to update.
            changes: Dict of fields to change.
                Supported: confidence, status, statement, evidence_ids,
                          related_entities, invalidation_conditions,
                          parent_belief_id
            _at_timestamp: Optional ISO timestamp override. Used by
                tests to simulate time passing. Store is still passive —
                it records the timestamp given, does not generate content.

        Returns:
            Updated ThemeBelief with new version appended.
        """
        from knowledge.models.theme_belief import ThemeBelief
        from knowledge.models.belief_version import BeliefVersion

        cache = self._load_cache()
        data = cache.get(theme_id)
        if data is None:
            raise ValueError(f"ThemeBelief '{theme_id}' not found")

        theme = ThemeBelief.from_dict(data)
        old_version = theme.version
        new_version = old_version + 1

        # Capture previous state for version record
        prev_confidence = theme.confidence
        prev_status = theme.status
        prev_evidence = list(theme.evidence_ids)

        # Apply allowed changes only
        allowed_fields = {
            "confidence", "status", "statement", "evidence_ids",
            "related_entities", "invalidation_conditions", "parent_belief_id",
        }
        for key, value in changes.items():
            if key not in allowed_fields:
                raise ValueError(f"Field '{key}' is not updatable or does not exist")
            setattr(theme, key, value)

        # Validate transition if status changed
        if "status" in changes and changes["status"] != prev_status:
            if not self._is_valid_transition(prev_status, changes["status"]):
                raise ValueError(
                    f"Invalid status transition: '{prev_status}' → '{changes['status']}'"
                )

        # Determine what evidence changed
        new_evidence = set(theme.evidence_ids)
        old_evidence = set(prev_evidence)
        evidence_added = list(new_evidence - old_evidence)
        evidence_removed = list(old_evidence - new_evidence)

        # Build change description
        reason_parts = []
        if "confidence" in changes:
            delta = changes["confidence"] - prev_confidence
            reason_parts.append(f"confidence {prev_confidence:.2f}→{changes['confidence']:.2f}")
        if "status" in changes:
            reason_parts.append(f"status {prev_status}→{changes['status']}")
        if evidence_added:
            reason_parts.append(f"+{len(evidence_added)} evidence")
        if evidence_removed:
            reason_parts.append(f"-{len(evidence_removed)} evidence")
        change_reason = "; ".join(reason_parts) if reason_parts else "updated"

        # Create version record
        version = BeliefVersion(
            version=new_version,
            changed_by=changes.get("_changed_by", "manual"),
            previous_confidence=prev_confidence,
            new_confidence=theme.confidence,
            previous_status=prev_status,
            new_status=theme.status,
            change_reason=change_reason,
            evidence_added=evidence_added,
            evidence_removed=evidence_removed,
            timestamp=_at_timestamp or _now(),
            snapshot=theme.to_dict(),
        )
        theme.add_version(version)

        # Persist
        self._write_theme(theme.to_dict())
        self._append_version(theme_id, version.to_dict())
        cache[theme_id] = theme.to_dict()

        return theme

    def delete(self, theme_id: str) -> bool:
        """Hard delete. Consider archive() for logical deletion."""
        cache = self._load_cache()
        if theme_id not in cache:
            return False
        del cache[theme_id]
        self._rewrite_all(list(cache.values()))
        return True

    def list(self, filters: dict | None = None) -> list["ThemeBelief"]:
        """List ThemeBeliefs with optional filters."""
        from knowledge.models.theme_belief import ThemeBelief

        cache = self._load_cache()
        results = []
        for data in cache.values():
            if self._matches(data, filters):
                try:
                    results.append(ThemeBelief.from_dict(data))
                except Exception:
                    continue
        return results

    # ── ThemeBelief-specific ──

    def archive(self, theme_id: str,
                _at_timestamp: str | None = None) -> "ThemeBelief":
        """Set status='archived'. Keeps the object queryable."""
        return self.update(theme_id, {"status": "archived"}, _at_timestamp=_at_timestamp)

    def get_history(self, theme_id: str) -> list["BeliefVersion"]:
        """Return full version history, oldest first."""
        from knowledge.models.belief_version import BeliefVersion

        versions = []
        if not os.path.exists(self.versions_filepath):
            return versions

        with open(self.versions_filepath, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    data = json.loads(line)
                    if data.get("theme_id") == theme_id:
                        versions.append(BeliefVersion.from_dict(data["version"]))
                except (json.JSONDecodeError, KeyError):
                    continue

        versions.sort(key=lambda v: v.version)
        return versions

    def get_at_date(self, theme_id: str, date: str) -> "ThemeBelief | None":
        """Reconstruct belief state at a specific date from version history.

        Args:
            theme_id: The belief to reconstruct.
            date: ISO date string (e.g., "2026-07-22") or partial ISO timestamp.

        Returns:
            ThemeBelief at that date, or None if not found.
        """
        from knowledge.models.theme_belief import ThemeBelief

        versions = self.get_history(theme_id)
        if not versions:
            return None

        # Find the latest version at or before the given date
        target_version = None
        for v in reversed(versions):
            if v.timestamp[:len(date)] <= date:
                target_version = v
                break

        if target_version is None or not target_version.snapshot:
            return None

        return ThemeBelief.from_dict(target_version.snapshot)

    def list_by_status(self, status: str) -> list["ThemeBelief"]:
        """Quick filter by ADR-007 lifecycle status."""
        return self.list({"status": status})

    def list_by_statuses(self, statuses: list[str]) -> list["ThemeBelief"]:
        """Filter by multiple statuses (OR logic)."""
        return self.list({"status": lambda s: s in statuses})

    def list_at_date(self, date_str: str) -> list["ThemeBelief"]:
        """Reconstruct all beliefs as they existed at a specific date.
        
        This is the bulk version of get_at_date. It iterates all known
        belief IDs and reconstructs each at the given date.
        """
        cache = self._load_cache()
        results = []
        for tid in cache:
            theme = self.get_at_date(tid, date_str)
            if theme is not None:
                results.append(theme)
        return results

    # ── Private helpers ──

    def _load_cache(self) -> dict[str, dict]:
        """Lazy-load all themes from the JSONL file."""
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
                        tid = data.get("id", "")
                        if tid:
                            self._cache[tid] = data
                    except json.JSONDecodeError:
                        continue
        return self._cache

    def _write_theme(self, data: dict):
        """Write a theme to the JSONL file (upsert by ID)."""
        theme_id = data.get("id", "")
        cache = self._load_cache()
        cache[theme_id] = data
        self._rewrite_all(list(cache.values()))

    def _rewrite_all(self, themes: list[dict]):
        """Rewrite the entire themes file (necessary for update semantics)."""
        with open(self.filepath, "w", encoding="utf-8") as f:
            fcntl.flock(f.fileno(), fcntl.LOCK_EX)
            for theme in themes:
                # Strip history from current state file (stored separately in version log)
                write_data = {k: v for k, v in theme.items() if k != "history"}
                f.write(json.dumps(write_data, ensure_ascii=False) + "\n")
            f.flush()

    def _append_version(self, theme_id: str, version_data: dict):
        """Append a version record to the version log."""
        record = json.dumps({
            "theme_id": theme_id,
            "version": version_data,
        }, ensure_ascii=False)
        with open(self.versions_filepath, "a", encoding="utf-8") as f:
            fcntl.flock(f.fileno(), fcntl.LOCK_EX)
            f.write(record + "\n")
            f.flush()

    def _reconstruct(self, theme_id: str) -> "ThemeBelief | None":
        """Reconstruct a ThemeBelief with full history merged.

        The themes.jsonl stores current state (without history).
        The versions file stores the full version log.
        We merge them for the complete object.
        """
        from knowledge.models.theme_belief import ThemeBelief

        cache = self._load_cache()
        data = cache.get(theme_id)
        if data is None:
            return None

        theme = ThemeBelief.from_dict(data)
        theme.history = self.get_history(theme_id)
        if theme.history:
            theme.version = theme.history[-1].version
        return theme

    def _matches(self, data: dict, filters: dict | None) -> bool:
        if not filters:
            return True
        for key, value in filters.items():
            if key not in data:
                return False
            if callable(value):
                if not value(data[key]):
                    return False
            elif data[key] != value:
                return False
        return True

    @staticmethod
    def _is_valid_transition(from_status: str, to_status: str) -> bool:
        from knowledge.models.theme_belief import VALID_TRANSITIONS
        allowed = VALID_TRANSITIONS.get(from_status, [])
        return to_status in allowed

    def clear_cache(self):
        """Reset cache (useful for testing)."""
        self._cache = None
