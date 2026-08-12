"""CapitalObservationStore — append-only persistence for capital observations.

Observations are immutable facts. They are written once and never modified.
This store supports query by source, entity, type, and date range.
"""

from __future__ import annotations

import json
import os
import fcntl
from typing import Any

from capital.models.capital_observation import CapitalObservation


class CapitalObservationStore:
    """Append-only JSONL store for capital observations.

    Thread-safe via file locking. Observations are never deleted or updated.
    """

    def __init__(self, file_path: str):
        self.file_path = os.path.abspath(file_path)
        os.makedirs(os.path.dirname(self.file_path), exist_ok=True)

        # Ensure file exists
        if not os.path.exists(self.file_path):
            with open(self.file_path, "w") as f:
                f.write("")

        self._cache: list[CapitalObservation] | None = None

    # ── Write ──

    def save(self, observation: CapitalObservation) -> str:
        """Persist one observation. Returns its ID.

        Thread-safe. Appends to JSONL with file locking.
        """
        data = observation.to_dict()
        line = json.dumps(data, ensure_ascii=False) + "\n"

        with open(self.file_path, "a") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            f.write(line)
            fcntl.flock(f, fcntl.LOCK_UN)

        # Invalid cache
        self._cache = None
        return observation.id

    def save_many(self, observations: list[CapitalObservation]) -> list[str]:
        """Batch persist observations. Returns list of IDs."""
        ids = []
        lines = []
        for obs in observations:
            lines.append(json.dumps(obs.to_dict(), ensure_ascii=False) + "\n")
            ids.append(obs.id)

        with open(self.file_path, "a") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            f.writelines(lines)
            fcntl.flock(f, fcntl.LOCK_UN)

        self._cache = None
        return ids

    # ── Read ──

    def list(self, filters: dict[str, Any] | None = None) -> list[CapitalObservation]:
        """Load all observations, optionally filtered.

        Filters support exact match on: source, observation_type, entity,
        entity_type, value_unit. Also supports date range with:
        'timestamp_gte' and 'timestamp_lte' (ISO date strings).
        """
        all_obs = self._load_cache()
        if not filters:
            return list(all_obs)

        results = []
        for obs in all_obs:
            match = True
            for key, value in filters.items():
                if key == "timestamp_gte":
                    if obs.timestamp[:10] < value:
                        match = False
                elif key == "timestamp_lte":
                    if obs.timestamp[:10] > value:
                        match = False
                elif key == "value_min":
                    if obs.value < value:
                        match = False
                elif key == "value_max":
                    if obs.value > value:
                        match = False
                elif callable(value):
                    attr = getattr(obs, key, None)
                    if not value(attr):
                        match = False
                else:
                    attr = getattr(obs, key, None)
                    if attr != value:
                        match = False
            if match:
                results.append(obs)
        return results

    def get(self, obs_id: str) -> CapitalObservation | None:
        """Fetch a single observation by ID."""
        for obs in self._load_cache():
            if obs.id == obs_id:
                return obs
        return None

    def count(self, filters: dict[str, Any] | None = None) -> int:
        """Fast count, optionally filtered."""
        return len(self.list(filters))

    def latest(self, n: int = 10) -> list[CapitalObservation]:
        """Return the N most recent observations."""
        all_obs = self._load_cache()
        return list(reversed(all_obs))[:n]

    def summary_by_source(self) -> dict[str, int]:
        """Count of observations grouped by source."""
        counts: dict[str, int] = {}
        for obs in self._load_cache():
            counts[obs.source] = counts.get(obs.source, 0) + 1
        return counts

    def summary_by_type(self) -> dict[str, int]:
        """Count of observations grouped by type."""
        counts: dict[str, int] = {}
        for obs in self._load_cache():
            type_label = obs.type_label()
            counts[type_label] = counts.get(type_label, 0) + 1
        return counts

    # ── Internal ──

    def _load_cache(self) -> list[CapitalObservation]:
        if self._cache is not None:
            return self._cache

        observations = []
        if os.path.exists(self.file_path) and os.path.getsize(self.file_path) > 0:
            with open(self.file_path) as f:
                for line in f:
                    line = line.strip()
                    if line:
                        try:
                            data = json.loads(line)
                            observations.append(CapitalObservation.from_dict(data))
                        except (json.JSONDecodeError, KeyError):
                            continue
        self._cache = observations
        return observations

    def _clear_cache(self):
        self._cache = None
