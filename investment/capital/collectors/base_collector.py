"""BaseCollector — abstract interface for capital data source adapters.

Each collector:
1. Fetches raw data from an external source
2. Returns the raw data dict
3. Does NOT normalize, analyze, or interpret
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date
from typing import Any


class CollectorError(Exception):
    """Raised when a collector fails to fetch data."""
    pass


class BaseCollector(ABC):
    """Abstract base for all capital data collectors.

    Subclasses must implement:
    - source_name: string identifier (e.g. 'longhu')
    - collect(): fetch and return raw data as list of dicts

    The collector's job ends at raw data delivery. Normalization happens
    in a separate layer (CapitalNormalizer).
    """

    @property
    @abstractmethod
    def source_name(self) -> str:
        """Source identifier matching CapitalObservation.VALID_SOURCES."""
        ...

    @abstractmethod
    def collect(self, target_date: date | None = None) -> list[dict[str, Any]]:
        """Fetch raw data from the external source.

        Args:
            target_date: Date to fetch data for. None = today/latest.

        Returns:
            List of raw data dicts, one per observation event.

        Raises:
            CollectorError: if data cannot be fetched.
        """
        ...

    def validate_raw(self, raw: dict[str, Any]) -> bool:
        """Validate that a raw data record has minimum required fields.

        Override in subclass with specific validation.
        """
        return True
