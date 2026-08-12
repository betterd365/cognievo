"""CapitalNormalizer — transforms raw collector data into CapitalObservations.

The normalizer is the bridge between "raw external data" and "system-internal facts".
It does NOT interpret, analyze, or recommend — only translates format.
"""

from __future__ import annotations

from typing import Any

from capital.models.capital_observation import CapitalObservation


class NormalizationError(Exception):
    """Raised when a raw record cannot be normalized."""
    pass


class CapitalNormalizer:
    """Transforms raw collector records into standardized CapitalObservations."""

    def normalize(self, raw: dict[str, Any]) -> list[CapitalObservation]:
        """Normalize a raw record into one or more CapitalObservations.

        Delegates to source-specific handlers.
        """
        source = raw.get("source", "")
        handler = self._get_handler(source)
        return handler(raw)

    def normalize_many(
        self, raw_records: list[dict[str, Any]]
    ) -> list[CapitalObservation]:
        """Batch normalize."""
        results = []
        for raw in raw_records:
            results.extend(self.normalize(raw))
        return results

    # ── Source Handlers ──

    def _get_handler(self, source: str):
        handlers = {
            "longhu": self._normalize_longhu,
            "etf_flow": self._normalize_etf,
            "northbound": self._normalize_northbound,
        }
        handler = handlers.get(source)
        if handler is None:
            raise NormalizationError(f"No normalizer for source '{source}'")
        return handler

    def _normalize_longhu(self, raw: dict) -> list[CapitalObservation]:
        """龙虎榜 → CapitalObservation(s)."""
        results = []
        name = raw.get("stock_name", "")
        trade_date = raw.get("trade_date", "")
        net = raw.get("net_amount", 0.0)

        # Net buy/sell
        if net > 0:
            results.append(CapitalObservation(
                source="longhu",
                observation_type="institution_net_buy",
                entity=name,
                value=abs(net),
                confidence=0.75,
                timestamp=trade_date,
                raw=raw,
            ))
        elif net < 0:
            results.append(CapitalObservation(
                source="longhu",
                observation_type="institution_net_sell",
                entity=name,
                value=abs(net),
                confidence=0.75,
                timestamp=trade_date,
                raw=raw,
            ))

        # Gross buy
        gross_buy = raw.get("institution_buy", 0.0)
        if gross_buy > 0:
            results.append(CapitalObservation(
                source="longhu",
                observation_type="institution_gross_buy",
                entity=name,
                value=gross_buy,
                confidence=0.70,
                timestamp=trade_date,
                raw=raw,
            ))

        # Gross sell
        gross_sell = raw.get("institution_sell", 0.0)
        if gross_sell > 0:
            results.append(CapitalObservation(
                source="longhu",
                observation_type="institution_gross_sell",
                entity=name,
                value=gross_sell,
                confidence=0.70,
                timestamp=trade_date,
                raw=raw,
            ))

        return results

    def _normalize_etf(self, raw: dict) -> list[CapitalObservation]:
        """ETF flow → CapitalObservation(s)."""
        results = []
        name = raw.get("etf_name", "")
        trade_date = raw.get("trade_date", "")
        net_flow = raw.get("net_flow", 0.0)

        # Net flow
        if net_flow > 0:
            results.append(CapitalObservation(
                source="etf_flow",
                observation_type="etf_net_inflow",
                entity=name,
                entity_type="etf",
                value=abs(net_flow),
                confidence=0.80,
                timestamp=trade_date,
                raw=raw,
            ))
        elif net_flow < 0:
            results.append(CapitalObservation(
                source="etf_flow",
                observation_type="etf_net_outflow",
                entity=name,
                entity_type="etf",
                value=abs(net_flow),
                confidence=0.80,
                timestamp=trade_date,
                raw=raw,
            ))

        # Total volume
        total_vol = raw.get("total_volume", 0.0)
        if total_vol > 0:
            results.append(CapitalObservation(
                source="etf_flow",
                observation_type="etf_total_flow",
                entity=name,
                entity_type="etf",
                value=total_vol,
                confidence=0.85,
                timestamp=trade_date,
                raw=raw,
            ))

        return results

    def _normalize_northbound(self, raw: dict) -> list[CapitalObservation]:
        """北向资金 → CapitalObservation(s)."""
        results = []
        name = raw.get("stock_name", "")
        trade_date = raw.get("trade_date", "")
        net_buy = raw.get("net_buy", 0.0)

        # Net buy/sell
        if net_buy > 0:
            results.append(CapitalObservation(
                source="northbound",
                observation_type="northbound_net_buy",
                entity=name,
                value=abs(net_buy),
                confidence=0.70,
                timestamp=trade_date,
                raw=raw,
            ))

        # Gross buy
        gross_buy = raw.get("gross_buy", 0.0)
        if gross_buy > 0:
            results.append(CapitalObservation(
                source="northbound",
                observation_type="northbound_gross_buy",
                entity=name,
                value=gross_buy,
                confidence=0.65,
                timestamp=trade_date,
                raw=raw,
            ))

        # Gross sell
        gross_sell = raw.get("gross_sell", 0.0)
        if gross_sell > 0:
            results.append(CapitalObservation(
                source="northbound",
                observation_type="northbound_gross_sell",
                entity=name,
                value=gross_sell,
                confidence=0.65,
                timestamp=trade_date,
                raw=raw,
            ))

        return results
