"""ThemeBelief — the foundational belief entity in the Knowledge Persistence Layer.

A ThemeBelief captures a persistent judgment about an investment theme.
It is the root of the investment cognition tree: themes precede companies.

Key design decisions (from SPRINT_1A_DESIGN.md):
- Theme before Company: themes are the root cognitive entity
- Confidence ≠ Score: confidence measures belief strength, not investment value
- Evidence is referenced via IDs, not embedded (shared across entities)
- parent_belief_id captures cognitive hierarchy, NOT industry classification
- related_entities supports companies, ETFs, chains, indices (type-generic)
- Full version history for every change (future Learning Engine input)

Immutable fields (from SPRINT_1A_DESIGN.md Section 7):
- id, created_at, initial_statement, name — never change after creation
- statement, confidence, status, evidence_ids, related_entities — mutable
"""

from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from typing import Any

from knowledge.models.belief_version import BeliefVersion
from knowledge.models.evidence import Impact


# ADR-007 unified belief lifecycle
BELIEF_LIFECYCLE_STATUSES = [
    "hypothesis",          # Initial: tentative, low confidence
    "validated_belief",    # Promoted from hypothesis with sufficient evidence
    "strengthening",       # Confidence increasing, evidence accumulating
    "weakening",           # Confidence decreasing, contradictory evidence
    "invalidated",         # Core assumptions disproven
    "archived",            # Historical: no longer actively tracked
]

# Valid lifecycle transitions
VALID_TRANSITIONS = {
    "hypothesis":         ["validated_belief", "invalidated", "archived"],
    "validated_belief":   ["strengthening", "weakening", "invalidated", "archived"],
    "strengthening":      ["validated_belief", "weakening", "invalidated", "archived"],
    "weakening":          ["validated_belief", "invalidated", "archived"],
    "invalidated":        ["archived"],
    "archived":           [],  # Terminal state
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class ThemeBelief:
    """A persistent belief about an investment theme.

    This is the first and most important model in the Knowledge Layer.
    CompanyBelief and InvestmentThesis will follow the same pattern.
    """

    # ── Identity (IMMUTABLE after creation) ──
    id: str = ""                          # "theme_ai_infrastructure"
    name: str = ""                        # "AI基础设施"
    initial_statement: str = ""           # Original belief text (immutable record)

    # ── Core content (MUTABLE) ──
    statement: str = ""                   # Current belief text: "AI基础设施进入扩张阶段"
    status: str = "hypothesis"            # ADR-007 lifecycle status
    confidence: float = 0.0               # 0.0 ~ 1.0 — belief strength, not investment value

    # ── Relationships ──
    evidence_ids: list[str] = field(default_factory=list)         # References to BeliefEvidence
    parent_belief_id: str | None = None                           # Cognitive hierarchy parent
    related_entities: list[dict] = field(default_factory=list)    # [{"entity_type": "company", "id": "000977", "relevance": 0.83}]

    # ── Cognitive origin (Sprint 3B) ──
    origin_type: str = "human_created"              # truth_derived, human_created, imported, learned
    source_truth_id: str | None = None              # ID of the truth that generated this belief (if truth_derived)

    # ── Lifecycle ──
    invalidation_conditions: list[dict] = field(default_factory=list)  # [{"condition_text": "资本开支下降", "effect": "abandon"}]

    # ── Temporal ──
    created_at: str = field(default_factory=_now)   # IMMUTABLE
    updated_at: str = field(default_factory=_now)
    version: int = 1
    history: list[BeliefVersion] = field(default_factory=list)

    def to_dict(self) -> dict:
        """Serialize to dict, converting history to dicts."""
        d = asdict(self)
        d["history"] = [v.to_dict() for v in self.history]
        return d

    @classmethod
    def from_dict(cls, data: dict) -> "ThemeBelief":
        """Deserialize from dict, converting history from dicts."""
        data = dict(data)
        if "history" in data and data["history"]:
            data["history"] = [BeliefVersion.from_dict(v) for v in data["history"]]
        return cls(**data)

    def __post_init__(self):
        """Validation that doesn't depend on external state."""
        # Validate ID prefix
        if self.id and not self.id.startswith("theme_"):
            raise ValueError(f"ThemeBelief ID must start with 'theme_', got: {self.id}")

        # Validate status
        if self.status not in BELIEF_LIFECYCLE_STATUSES:
            raise ValueError(
                f"Invalid status '{self.status}'. Must be one of: {BELIEF_LIFECYCLE_STATUSES}"
            )

        # Validate confidence range
        if not 0.0 <= self.confidence <= 1.0:
            raise ValueError(f"Confidence must be in [0.0, 1.0], got: {self.confidence}")

        # Validate version
        if self.version < 1:
            raise ValueError(f"Version must be ≥1, got: {self.version}")

    def add_version(self, version: BeliefVersion):
        """Append a version to history and update metadata."""
        self.history.append(version)
        self.version = version.version
        self.updated_at = version.timestamp

    def get_version(self, version_number: int) -> BeliefVersion | None:
        """Get a specific version by number."""
        for v in self.history:
            if v.version == version_number:
                return v
        return None

    def validate_transition(self, new_status: str) -> bool:
        """Check if a status transition is valid per ADR-007."""
        allowed = VALID_TRANSITIONS.get(self.status, [])
        return new_status in allowed
