"""ObservationEvidenceLinker — maps Observations to Evidence contexts.

The linker manages the association between Observations (raw facts) and
Evidence (facts with cognitive context). It operates on entity-name overlap
and explicit mapping rules — NOT on theme classification.

Sprint 2B constraint: No automatic theme classification.
The linker provides suggestions but requires explicit confirmation for creation.
"""

from __future__ import annotations

from typing import Any

from evidence.models.investment_evidence import InvestmentEvidence, EvidenceType, EvidenceImpact
from evidence.services.evidence_integration_service import EvidenceIntegrationService


class LinkerError(Exception):
    """Raised when linking fails."""
    pass


# Known entity → theme mappings (manual, curated)
# This is the V1 mapping table. Sprint 3 will make this dynamic.
ENTITY_THEME_MAP: dict[str, str] = {
    "浪潮信息": "AI基础设施",
    "中科曙光": "AI基础设施",
    "寒武纪":   "AI基础设施",
    "AI主题ETF": "AI基础设施",
    "半导体ETF": "半导体国产替代",
    "紫光国微": "半导体国产替代",
    "北方华创": "半导体国产替代",
    "中微公司": "半导体国产替代",
    "宁德时代": "新能源产业链",
    "比亚迪":   "新能源产业链",
    "阳光电源": "新能源产业链",
    "茅台":     "核心消费",
    "贵州茅台": "核心消费",
    "中国平安": "金融蓝筹",
    "招商银行": "金融蓝筹",
}


class ObservationEvidenceLinker:
    """Maps Observations to cognitive contexts (themes).

    The linker is a bridge between the factual layer (capital/) and the
    cognitive layer (evidence/). It creates evidence entries from observations
    by determining what cognitive theme an observation relates to.
    """

    def __init__(self, ev_service: EvidenceIntegrationService):
        self._ev_service = ev_service

    def suggest_themes(self, entity_name: str) -> list[str]:
        """Suggest which themes an entity maps to.

        Returns an empty list if no mapping is known.
        """
        theme = ENTITY_THEME_MAP.get(entity_name)
        return [theme] if theme else []

    def link_observation(
        self,
        observation: Any,
        *,
        supports: str | None = None,
        evidence_type: str | None = None,
        statement: str | None = None,
        impact: str = "neutral",
    ) -> InvestmentEvidence:
        """Link an observation to a cognitive context, creating evidence.

        Args:
            observation: A CapitalObservation object
            supports: Theme/belief context. If None, auto-suggested from entity name.
            evidence_type: Evidence type. If None, inferred from observation source.
            statement: Evidence statement. Auto-generated if None.
            impact: Directional signal (positive/negative/neutral).

        Returns:
            The created InvestmentEvidence object.
        """
        from capital.models.capital_observation import CapitalObservation

        if not isinstance(observation, CapitalObservation):
            raise LinkerError("Observation must be a CapitalObservation instance")

        entity = observation.entity

        # Auto-suggest if not provided
        if supports is None:
            themes = self.suggest_themes(entity)
            supports = themes[0] if themes else None

        if evidence_type is None:
            evidence_type = self._infer_evidence_type(observation)

        if statement is None:
            statement = self._generate_statement(observation, supports)

        if impact == "neutral":
            impact = self._infer_impact(observation)

        return self._ev_service.create_from_observation(
            observation=observation,
            evidence_type=evidence_type,
            statement=statement,
            supports=supports,
            impact=impact,
        )

    def link_observation_batch(
        self,
        observations: list[Any],
    ) -> list[InvestmentEvidence]:
        """Batch link multiple observations, one evidence per observation."""
        results = []
        for obs in observations:
            result = self.link_observation(obs)
            results.append(result)
        return results

    # ── Internal ──

    def _infer_evidence_type(self, observation: Any) -> str:
        """Map observation source to evidence type."""
        source_to_type = {
            "longhu": "capital_flow",
            "etf_flow": "capital_flow",
            "northbound": "capital_flow",
            "market_data": "market_structure",
        }
        return source_to_type.get(observation.source, "capital_flow")

    def _generate_statement(self, observation: Any, supports: str | None) -> str:
        """Auto-generate an evidence statement from an observation."""
        source = observation.source
        amount = observation.value
        unit = observation.value_unit

        # Format the amount
        if abs(amount) >= 1_000_000_000:
            amount_str = f"{amount / 1_000_000_000:.1f}B{unit}"
        elif abs(amount) >= 1_000_000:
            amount_str = f"{amount / 1_000_000:.1f}M{unit}"
        else:
            amount_str = f"{amount:,.0f}{unit}"

        # Source-specific phrasing
        if source == "longhu":
            direction = "买入" if "buy" in observation.observation_type else "卖出"
            base = f"机构{direction} {observation.entity} {amount_str}"
        elif source == "etf_flow":
            flow_word = "流入" if "inflow" in observation.observation_type else "流出"
            base = f"ETF资金{flow_word} {observation.entity} {amount_str}"
        elif source == "northbound":
            direction = "净买入" if "buy" in observation.observation_type else "净卖出"
            base = f"北向{direction} {observation.entity} {amount_str}"
        else:
            base = f"{observation.entity}: {observation.type_label()} {amount_str}"

        if supports:
            base += f" — 支持「{supports}」"

        return base

    def _infer_impact(self, observation: Any) -> str:
        """Infer impact direction from observation type."""
        positive_types = {
            "institution_net_buy", "institution_gross_buy",
            "etf_net_inflow",
            "northbound_net_buy", "northbound_gross_buy",
        }
        negative_types = {
            "institution_net_sell", "institution_gross_sell",
            "etf_net_outflow",
            "northbound_net_sell", "northbound_gross_sell",
        }
        if observation.observation_type in positive_types:
            return "positive"
        elif observation.observation_type in negative_types:
            return "negative"
        return "neutral"
