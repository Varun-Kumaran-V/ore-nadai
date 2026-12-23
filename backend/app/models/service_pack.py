"""Universal Service Pack Pydantic v2 schema for Indian public services."""

from datetime import datetime
from enum import StrEnum
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class PackStatus(StrEnum):
    """Lifecycle status of a Service Pack (Loop 1 only serves LIVE)."""

    STAGING = "STAGING"
    LIVE = "LIVE"


class OfficialSource(BaseModel):
    """Official Government Order (GO), circular, or verified portal reference."""

    model_config = ConfigDict(extra="forbid")

    citation_id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    url: str = Field(min_length=1)
    issued_date: str | None = None
    document_type: Literal["GO", "circular", "portal", "gazette", "faq"] = "portal"
    excerpt: str | None = None
    needs_human_spot_check: bool = False


class SlotType(StrEnum):
    """Supported typed slot values for deterministic validation."""

    INT = "int"
    FLOAT = "float"
    CURRENCY_INR = "currency_inr"
    BOOL = "bool"
    STRING = "string"
    ENUM = "enum"


class UnitNormalization(BaseModel):
    """Deterministic conversion factors from spoken units to a canonical unit."""

    model_config = ConfigDict(extra="forbid")

    canonical_unit: str = Field(min_length=1)
    multipliers: dict[str, float] = Field(default_factory=dict)
    needs_human_spot_check: bool = False

    def normalize(self, value: float | int, unit: str | None = None) -> float:
        """Convert a numeric value from `unit` into `canonical_unit`."""
        if unit is None:
            return float(value)
        key = unit.strip().lower()
        if key == self.canonical_unit.strip().lower():
            return float(value)
        if key not in self.multipliers:
            raise ValueError(f"Unsupported unit '{unit}' for canonical unit '{self.canonical_unit}'")
        return float(value) * self.multipliers[key]


class BilingualQuestionTemplates(BaseModel):
    """Citizen-facing question templates across supported Indian languages."""

    model_config = ConfigDict(extra="forbid")

    en: str = Field(min_length=1)
    ta: str = Field(min_length=1)
    tanglish: str = Field(min_length=1)
    hi: str = Field(min_length=1)
    hinglish: str = Field(min_length=1)


class SlotDefinition(BaseModel):
    """Typed slot metadata, bounds, normalization, and question templates."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1)
    type: SlotType
    description: str = ""
    unit: str | None = None
    unit_normalization: UnitNormalization | None = None
    required: bool = True
    high_stakes: bool = False
    shared_across_packs: bool = False
    min_value: float | None = None
    max_value: float | None = None
    allowed_values: list[str] | None = None
    question_templates: BilingualQuestionTemplates
    metadata: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_bounds_and_enum(self) -> "SlotDefinition":
        """Ensure min/max bounds are consistent and enum slots have choices."""
        if (
            self.min_value is not None
            and self.max_value is not None
            and self.min_value > self.max_value
        ):
            raise ValueError(f"Slot '{self.name}' has min_value > max_value")
        if self.type == SlotType.ENUM and not self.allowed_values:
            raise ValueError(f"Enum slot '{self.name}' must define non-empty allowed_values")
        return self


class ComparisonOp(StrEnum):
    """Deterministic comparison operators supported by RuleEngine."""

    EQ = "eq"
    NE = "ne"
    LT = "lt"
    LTE = "lte"
    GT = "gt"
    GTE = "gte"
    IN = "in"
    NOT_IN = "not_in"
    EXISTS = "exists"
    IS_TRUE = "is_true"
    IS_FALSE = "is_false"


class LogicalOp(StrEnum):
    """Boolean tree combinators supported by RuleEngine."""

    ALL = "all"
    ANY = "any"
    NOT = "not"


class RuleLeaf(BaseModel):
    """Atomic deterministic rule with mandatory official citation ID."""

    model_config = ConfigDict(extra="forbid")

    kind: Literal["leaf"] = "leaf"
    rule_id: str = Field(min_length=1)
    description: str = Field(min_length=1)
    slot: str = Field(min_length=1)
    op: ComparisonOp
    value: Any = None
    citation_id: str = Field(min_length=1)
    is_exclusion: bool = False
    metadata: dict[str, Any] = Field(default_factory=dict)


class RuleGroup(BaseModel):
    """Boolean combination node over child rule leaves or nested groups."""

    model_config = ConfigDict(extra="forbid")

    kind: Literal["group"] = "group"
    rule_id: str = Field(min_length=1)
    description: str = ""
    op: LogicalOp
    children: list["RuleNode"] = Field(min_length=1)
    is_exclusion: bool = False

    @model_validator(mode="after")
    def validate_not_arity(self) -> "RuleGroup":
        """Ensure `not` groups wrap exactly one child node."""
        if self.op == LogicalOp.NOT and len(self.children) != 1:
            raise ValueError(f"RuleGroup '{self.rule_id}' with op='not' must have 1 child")
        return self


RuleNode = Annotated[RuleLeaf | RuleGroup, Field(discriminator="kind")]
RuleGroup.model_rebuild()


class EligibilityRulesSpec(BaseModel):
    """Structured inclusion tree and explicit exclusion rules."""

    model_config = ConfigDict(extra="forbid")

    inclusion: RuleGroup
    exclusions: list[RuleNode] = Field(default_factory=list)


class ExpiryRule(BaseModel):
    """Validity window and renewal trigger for time-sensitive documents."""

    model_config = ConfigDict(extra="forbid")

    max_age_days: int = Field(gt=0)
    age_slot: str | None = None
    expired_flag_slot: str | None = None
    description_en: str = ""
    needs_human_spot_check: bool = False


class DocumentRequirement(BaseModel):
    """Mandatory or conditional document requirement with optional prerequisite link."""

    model_config = ConfigDict(extra="forbid")

    doc_id: str = Field(min_length=1)
    name_en: str = Field(min_length=1)
    name_ta: str = Field(min_length=1)
    name_hi: str = Field(min_length=1)
    mandatory: bool = True
    condition: RuleNode | None = None
    prerequisite_pack_id: str | None = None
    prerequisite_slot_name: str | None = None
    expiry_rule: ExpiryRule | None = None
    accepted_formats: list[str] = Field(default_factory=list)
    citation_id: str | None = None
    notes_en: str = ""


class RejectionWarning(BaseModel):
    """Common rejection trap warning (e.g., Aadhaar-bank mismatch, NPCI seeding)."""

    model_config = ConfigDict(extra="forbid")

    warning_id: str = Field(min_length=1)
    severity: Literal["info", "warning", "critical"] = "warning"
    always_warn: bool = False
    condition: RuleNode | None = None
    message_en: str = Field(min_length=1)
    message_ta: str = Field(min_length=1)
    message_hi: str = Field(min_length=1)
    remediation_en: str = Field(min_length=1)


class DocumentGraphSpec(BaseModel):
    """Document checklist rules, prerequisite links, expiry, and rejection warnings."""

    model_config = ConfigDict(extra="forbid")

    documents: list[DocumentRequirement] = Field(default_factory=list)
    rejection_warnings: list[RejectionWarning] = Field(default_factory=list)


class MockFormField(BaseModel):
    """Field definition for bilingual watermarked draft application forms."""

    model_config = ConfigDict(extra="forbid")

    field_id: str = Field(min_length=1)
    slot_name: str = Field(min_length=1)
    label_en: str = Field(min_length=1)
    label_ta: str = Field(min_length=1)
    label_hi: str = Field(min_length=1)
    pii_masking: Literal["none", "mask_last4", "redact_always"] = "none"
    required: bool = True


class MockFormSchema(BaseModel):
    """Schema for watermarked mock applications (RQ-07)."""

    model_config = ConfigDict(extra="forbid")

    form_id: str = Field(min_length=1)
    title_en: str = Field(min_length=1)
    title_ta: str = Field(min_length=1)
    title_hi: str = Field(min_length=1)
    draft_watermark: str = "DRAFT / MOCK APPLICATION — NOT OFFICIALLY SUBMITTED"
    fields: list[MockFormField] = Field(default_factory=list)

    @field_validator("draft_watermark")
    @classmethod
    def validate_watermark(cls, value: str) -> str:
        """Enforce mandatory unofficial draft watermark text."""
        upper = value.upper()
        if "DRAFT" not in upper or "NOT OFFICIALLY SUBMITTED" not in upper:
            raise ValueError(
                "draft_watermark must explicitly state DRAFT and NOT OFFICIALLY SUBMITTED"
            )
        return value


class HelplineEntry(BaseModel):
    """Verified helpline contact for citizen referral."""

    model_config = ConfigDict(extra="forbid")

    number: str = Field(min_length=1)
    label: str = Field(min_length=1)
    hours: str = "Working hours"


class GrievancePath(BaseModel):
    """Grievance or escalation channel for stuck/rejected/disputed cases."""

    model_config = ConfigDict(extra="forbid")

    scenario: str = Field(min_length=1)
    authority: str = Field(min_length=1)
    portal_or_contact: str = Field(min_length=1)
    instructions_en: str = Field(min_length=1)


class ReferralsSpec(BaseModel):
    """Official portal, e-Sevai/CSC instructions, helplines, and grievance paths."""

    model_config = ConfigDict(extra="forbid")

    portal_url: str = Field(min_length=1)
    portal_name: str = Field(min_length=1)
    service_center_type: str = "e-Sevai / CSC"
    helpline_numbers: list[HelplineEntry] = Field(default_factory=list)
    csc_esevai_instructions_en: str = Field(min_length=1)
    csc_esevai_instructions_ta: str = ""
    csc_esevai_instructions_hi: str = ""
    grievance_paths: list[GrievancePath] = Field(default_factory=list)
    escalation_contacts: dict[str, str] = Field(default_factory=dict)


def _iter_leaves(node: RuleNode) -> list[RuleLeaf]:
    """Recursively collect all RuleLeaf nodes inside a RuleNode tree."""
    if isinstance(node, RuleLeaf):
        return [node]
    leaves: list[RuleLeaf] = []
    for child in node.children:
        leaves.extend(_iter_leaves(child))
    return leaves


class ServicePack(BaseModel):
    """Universal versioned Service Pack schema for Loop 1 and Loop 2."""

    model_config = ConfigDict(extra="forbid")

    pack_id: str = Field(min_length=1)
    version: str = Field(min_length=1)
    status: PackStatus = PackStatus.STAGING
    name_en: str = Field(min_length=1)
    name_ta: str = Field(min_length=1)
    name_hi: str = Field(min_length=1)
    description_en: str = ""
    jurisdiction: str = Field(min_length=1)
    last_verified_at: datetime
    official_sources: list[OfficialSource] = Field(min_length=1)
    hotwords: list[str] = Field(default_factory=list, max_length=50)
    slots: list[SlotDefinition] = Field(default_factory=list)
    eligibility_rules: EligibilityRulesSpec
    document_graph: DocumentGraphSpec
    mock_form_schema: MockFormSchema
    referrals: ReferralsSpec
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("status", mode="before")
    @classmethod
    def normalize_status(cls, value: Any) -> Any:
        """Accept case-insensitive `STAGING` or `LIVE` strings."""
        if isinstance(value, str):
            return value.strip().upper()
        return value

    @field_validator("hotwords")
    @classmethod
    def validate_hotwords(cls, values: list[str]) -> list[str]:
        """Ensure hotwords are non-empty and within the 50-term Saaras v4 limit."""
        cleaned = [term.strip() for term in values if term.strip()]
        if len(cleaned) > 50:
            raise ValueError("hotwords must contain at most 50 terms")
        return list(dict.fromkeys(cleaned))

    @model_validator(mode="after")
    def validate_cross_references(self) -> "ServicePack":
        """Validate citation IDs and slot references across rules and document graph."""
        source_ids = {src.citation_id for src in self.official_sources}
        slot_names = {slot.name for slot in self.slots}

        all_rule_nodes: list[RuleNode] = [
            self.eligibility_rules.inclusion,
            *self.eligibility_rules.exclusions,
        ]
        for node in all_rule_nodes:
            for leaf in _iter_leaves(node):
                if leaf.citation_id not in source_ids:
                    raise ValueError(
                        f"Rule '{leaf.rule_id}' references unknown citation_id '{leaf.citation_id}'"
                    )
                if leaf.slot not in slot_names:
                    raise ValueError(
                        f"Rule '{leaf.rule_id}' references undeclared slot '{leaf.slot}'"
                    )

        for doc in self.document_graph.documents:
            if doc.citation_id and doc.citation_id not in source_ids:
                raise ValueError(
                    f"Document '{doc.doc_id}' references unknown citation_id '{doc.citation_id}'"
                )
            if doc.condition is not None:
                for leaf in _iter_leaves(doc.condition):
                    if leaf.citation_id not in source_ids:
                        raise ValueError(
                            f"Doc condition '{doc.doc_id}' references unknown citation_id '{leaf.citation_id}'"
                        )
                    if leaf.slot not in slot_names:
                        raise ValueError(
                            f"Doc condition '{doc.doc_id}' references undeclared slot '{leaf.slot}'"
                        )

        for warning in self.document_graph.rejection_warnings:
            if warning.condition is not None:
                for leaf in _iter_leaves(warning.condition):
                    if leaf.citation_id not in source_ids:
                        raise ValueError(
                            f"Warning '{warning.warning_id}' references unknown citation_id '{leaf.citation_id}'"
                        )
                    if leaf.slot not in slot_names:
                        raise ValueError(
                            f"Warning '{warning.warning_id}' references undeclared slot '{leaf.slot}'"
                        )

        return self

    @property
    def required_slots(self) -> list[str]:
        """Return names of mandatory slots required before eligibility evaluation."""
        return [slot.name for slot in self.slots if slot.required]

    def get_slot(self, name: str) -> SlotDefinition | None:
        """Look up a slot definition by name."""
        for slot in self.slots:
            if slot.name == name:
                return slot
        return None
