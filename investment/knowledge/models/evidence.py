"""BeliefEvidence — immutable append-only evidence record.

A single piece of information that supports or contradicts a Belief.
Evidence is the fundamental unit of the Knowledge Persistence Layer.

Invariants (from SPRINT_1A_DESIGN.md I2):
- Evidence is IMMUTABLE after creation. No update, no delete.
- Evidence is APPEND-ONLY. Errors are preserved as historical record.
- Evidence does NOT self-evaluate. Weight/relevance are Engine concerns.
"""

from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from typing import Literal


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _new_id() -> str:
    import uuid
    return f"ev_{uuid.uuid4().hex[:12]}"


TargetType = Literal["theme", "company", "thesis", "market"]
Impact = Literal["positive", "negative", "neutral"]
SourceType = Literal[
    "institutional_flow",       # 龙虎榜 / 北向 / ETF
    "industry_data",            # 产业数据（订单、价格、产能）
    "macro_data",               # 宏观数据（CPI、PMI、利率）
    "policy",                   # 政策
    "news",                     # 新闻
    "company_filing",           # 公司公告/财报
    "market_data",              # 市场数据（价格、成交量）
    "expert_opinion",           # 专家观点
    "manual_input",             # 人工输入
]


@dataclass
class BeliefEvidence:
    """A single piece of evidence supporting or challenging a belief.

    Attributes match belief_evidence.schema.json (Draft).
    Adjustments from Sprint 1A will inform final schema.
    """

    # Identity
    evidence_id: str = field(default_factory=_new_id)

    # What this evidence is about
    target_type: TargetType = "theme"
    target_id: str = ""            # The specific entity ID this evidence refers to

    # Source attribution
    source: SourceType = "manual_input"
    source_detail: str = ""        # Human-readable: "龙虎榜2026-07-22" / "财报Q2"

    # Impact assessment (descriptive, not evaluated by Store)
    impact: Impact = "neutral"     # Does this evidence support (+) or challenge (-) the target?
    content: str = ""              # Free-text: what the evidence actually says

    # Temporal
    timestamp: str = field(default_factory=_now)      # When the evidence was observed
    created_at: str = field(default_factory=_now)     # When the evidence was recorded

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "BeliefEvidence":
        return cls(**data)

    def __post_init__(self):
        """Validation rules that don't depend on external state."""
        if self.evidence_id and not self.evidence_id.startswith("ev_"):
            raise ValueError(f"Evidence ID must start with 'ev_', got: {self.evidence_id}")
        if self.target_type not in ("theme", "company", "thesis", "market"):
            raise ValueError(f"Invalid target_type: {self.target_type}")
        if self.impact not in ("positive", "negative", "neutral"):
            raise ValueError(f"Invalid impact: {self.impact}")
