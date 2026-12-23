"""Deterministic JSON-logic eligibility evaluator (zero LLM math, RQ-04)."""

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any, Literal

from app.models.service_pack import (
    ComparisonOp,
    LogicalOp,
    RuleGroup,
    RuleLeaf,
    RuleNode,
    ServicePack,
    SlotDefinition,
    SlotType,
)
from app.models.session import SlotStatus, SlotValue


class EligibilityVerdict(StrEnum):
    """Deterministic eligibility outcome emitted by RuleEngine."""

    ELIGIBLE = "ELIGIBLE"
    INELIGIBLE = "INELIGIBLE"
    PROVISIONAL = "PROVISIONAL"


@dataclass(slots=True)
class RuleTraceEntry:
    """Audit trace for a single atomic leaf rule evaluation."""

    rule_id: str
    rule_kind: Literal["inclusion", "exclusion"]
    description: str
    slot: str
    operator: str
    expected_value: Any
    actual_value: Any
    outcome: Literal["PASS", "FAIL", "UNKNOWN"]
    citation_id: str
    needs_human_spot_check: bool = False


@dataclass(slots=True)
class RuleEvaluationResult:
    """Complete deterministic eligibility result with rule trace and citations."""

    verdict: EligibilityVerdict
    trace: list[RuleTraceEntry] = field(default_factory=list)
    passed_rules: list[str] = field(default_factory=list)
    failed_rules: list[str] = field(default_factory=list)
    unknown_rules: list[str] = field(default_factory=list)
    citations: list[str] = field(default_factory=list)
    failed_citations: list[str] = field(default_factory=list)
    normalized_slots: dict[str, Any] = field(default_factory=dict)


def _unwrap_slot_entry(raw: Any) -> tuple[Any, str | None]:
    """Extract `(value, unit)` from raw dicts, scalars, or `SlotValue` objects."""
    if isinstance(raw, SlotValue):
        if raw.status in (SlotStatus.MISSING, SlotStatus.UNKNOWN_BY_USER):
            return None, None
        raw = raw.value

    if isinstance(raw, dict) and "value" in raw:
        return raw.get("value"), raw.get("unit")

    return raw, None


def _coerce_value(slot_def: SlotDefinition, value: Any, unit: str | None) -> Any:
    """Coerce and unit-normalize a slot value against its `SlotDefinition`."""
    if value is None:
        return None

    if slot_def.unit_normalization is not None and isinstance(value, (int, float)):
        normalized = slot_def.unit_normalization.normalize(value, unit)
        if slot_def.type == SlotType.INT:
            return int(round(normalized))
        return float(normalized)

    if slot_def.type == SlotType.INT:
        if isinstance(value, bool):
            raise ValueError(f"Slot '{slot_def.name}' expects int, got bool")
        return int(value)

    if slot_def.type in (SlotType.FLOAT, SlotType.CURRENCY_INR):
        if isinstance(value, bool):
            raise ValueError(f"Slot '{slot_def.name}' expects numeric value, got bool")
        return float(value)

    if slot_def.type == SlotType.BOOL:
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            low = value.strip().lower()
            if low in ("true", "yes", "1"):
                return True
            if low in ("false", "no", "0"):
                return False
        raise ValueError(f"Slot '{slot_def.name}' expects bool, got {value!r}")

    if slot_def.type in (SlotType.STRING, SlotType.ENUM):
        text = str(value).strip()
        if slot_def.allowed_values is not None:
            allowed_map = {item.lower(): item for item in slot_def.allowed_values}
            if text.lower() not in allowed_map:
                raise ValueError(
                    f"Slot '{slot_def.name}' value {text!r} not in {slot_def.allowed_values}"
                )
            return allowed_map[text.lower()]
        return text

    return value


def _compare_values(op: ComparisonOp, actual: Any, expected: Any) -> bool | None:
    """Evaluate a deterministic comparison with Kleene 3-valued missingness."""
    if op == ComparisonOp.EXISTS:
        return actual is not None

    if actual is None:
        return None

    if op == ComparisonOp.IS_TRUE:
        return actual is True
    if op == ComparisonOp.IS_FALSE:
        return actual is False

    if isinstance(actual, str) and isinstance(expected, str):
        lhs = actual.strip().lower()
        rhs = expected.strip().lower()
        if op == ComparisonOp.EQ:
            return lhs == rhs
        if op == ComparisonOp.NE:
            return lhs != rhs

    if op == ComparisonOp.EQ:
        return bool(actual == expected)
    if op == ComparisonOp.NE:
        return bool(actual != expected)
    if op == ComparisonOp.LT:
        return bool(actual < expected)
    if op == ComparisonOp.LTE:
        return bool(actual <= expected)
    if op == ComparisonOp.GT:
        return bool(actual > expected)
    if op == ComparisonOp.GTE:
        return bool(actual >= expected)
    if op == ComparisonOp.IN:
        if isinstance(actual, str):
            return actual.strip().lower() in [str(item).strip().lower() for item in expected]
        return actual in expected
    if op == ComparisonOp.NOT_IN:
        if isinstance(actual, str):
            return actual.strip().lower() not in [str(item).strip().lower() for item in expected]
        return actual not in expected

    raise ValueError(f"Unsupported comparison operator: {op}")


def _combine_all(values: list[bool | None]) -> bool | None:
    """Kleene 3-valued logical AND."""
    if any(v is False for v in values):
        return False
    if all(v is True for v in values):
        return True
    return None


def _combine_any(values: list[bool | None]) -> bool | None:
    """Kleene 3-valued logical OR."""
    if any(v is True for v in values):
        return True
    if all(v is False for v in values):
        return False
    return None


class RuleEngine:
    """Deterministic evaluator for statutory Service Pack rules (RQ-04)."""

    def normalize_slots(
        self, pack: ServicePack, raw_slots: dict[str, Any]
    ) -> dict[str, Any]:
        """Normalize raw/unit-tagged/SlotValue inputs using the pack's slot schema."""
        normalized: dict[str, Any] = {}
        for slot_def in pack.slots:
            if slot_def.name not in raw_slots:
                continue
            val, unit = _unwrap_slot_entry(raw_slots[slot_def.name])
            coerced = _coerce_value(slot_def, val, unit)
            if coerced is not None and isinstance(coerced, (int, float)):
                if slot_def.min_value is not None and coerced < slot_def.min_value:
                    raise ValueError(
                        f"Slot '{slot_def.name}' value {coerced} < min_value {slot_def.min_value}"
                    )
                if slot_def.max_value is not None and coerced > slot_def.max_value:
                    raise ValueError(
                        f"Slot '{slot_def.name}' value {coerced} > max_value {slot_def.max_value}"
                    )
            normalized[slot_def.name] = coerced

        # Preserve any undeclared extra slot scalars without crashing
        for key, raw_val in raw_slots.items():
            if key not in normalized:
                val, _ = _unwrap_slot_entry(raw_val)
                normalized[key] = val

        return normalized

    def evaluate_node(
        self,
        node: RuleNode,
        slots: dict[str, Any],
        *,
        trace: list[RuleTraceEntry] | None = None,
        rule_kind: Literal["inclusion", "exclusion"] = "inclusion",
    ) -> bool | None:
        """Evaluate a RuleLeaf or RuleGroup tree using 3-valued logic."""
        if isinstance(node, RuleLeaf):
            actual = slots.get(node.slot)
            raw_result = _compare_values(node.op, actual, node.value)

            if trace is not None:
                if raw_result is None:
                    outcome: Literal["PASS", "FAIL", "UNKNOWN"] = "UNKNOWN"
                elif rule_kind == "exclusion":
                    # Triggering an exclusion (True) means rule check FAILED (citizen excluded).
                    outcome = "FAIL" if raw_result else "PASS"
                else:
                    outcome = "PASS" if raw_result else "FAIL"

                trace.append(
                    RuleTraceEntry(
                        rule_id=node.rule_id,
                        rule_kind=rule_kind,
                        description=node.description,
                        slot=node.slot,
                        operator=node.op.value,
                        expected_value=node.value,
                        actual_value=actual,
                        outcome=outcome,
                        citation_id=node.citation_id,
                        needs_human_spot_check=bool(
                            node.metadata.get("needs_human_spot_check", False)
                        ),
                    )
                )
            return raw_result

        assert isinstance(node, RuleGroup)
        if node.op == LogicalOp.NOT:
            sub_trace: list[RuleTraceEntry] | None = [] if trace is not None else None
            val = self.evaluate_node(
                node.children[0], slots, trace=sub_trace, rule_kind=rule_kind
            )
            if trace is not None and sub_trace is not None:
                for entry in sub_trace:
                    if entry.outcome == "PASS":
                        entry.outcome = "FAIL"
                    elif entry.outcome == "FAIL":
                        entry.outcome = "PASS"
                trace.extend(sub_trace)
            return None if val is None else not val

        if node.op == LogicalOp.ANY:
            child_traces: list[list[RuleTraceEntry] | None] = [
                [] if trace is not None else None for _ in node.children
            ]
            child_results = [
                self.evaluate_node(child, slots, trace=ctrace, rule_kind=rule_kind)
                for child, ctrace in zip(node.children, child_traces, strict=True)
            ]
            combined = _combine_any(child_results)
            if trace is not None:
                for res, ctrace in zip(child_results, child_traces, strict=True):
                    if ctrace is None:
                        continue
                    if combined is True and res is not True:
                        continue
                    trace.extend(ctrace)
            return combined

        child_results = [
            self.evaluate_node(child, slots, trace=trace, rule_kind=rule_kind)
            for child in node.children
        ]
        if node.op == LogicalOp.ALL:
            return _combine_all(child_results)
        raise ValueError(f"Unsupported logical operator: {node.op}")

    def evaluate_pack(
        self, pack: ServicePack, raw_slots: dict[str, Any]
    ) -> RuleEvaluationResult:
        """Evaluate all inclusion and exclusion rules deterministically."""
        normalized = self.normalize_slots(pack, raw_slots)
        trace: list[RuleTraceEntry] = []

        inclusion_ok = self.evaluate_node(
            pack.eligibility_rules.inclusion,
            normalized,
            trace=trace,
            rule_kind="inclusion",
        )

        exclusion_hits: list[bool | None] = [
            self.evaluate_node(
                excl_node,
                normalized,
                trace=trace,
                rule_kind="exclusion",
            )
            for excl_node in pack.eligibility_rules.exclusions
        ]

        any_excluded = any(hit is True for hit in exclusion_hits)
        any_exclusion_unknown = any(hit is None for hit in exclusion_hits)

        if any_excluded or inclusion_ok is False:
            verdict = EligibilityVerdict.INELIGIBLE
        elif inclusion_ok is True and not any_exclusion_unknown:
            verdict = EligibilityVerdict.ELIGIBLE
        else:
            verdict = EligibilityVerdict.PROVISIONAL

        passed_rules = [entry.rule_id for entry in trace if entry.outcome == "PASS"]
        failed_rules = [entry.rule_id for entry in trace if entry.outcome == "FAIL"]
        unknown_rules = [entry.rule_id for entry in trace if entry.outcome == "UNKNOWN"]
        citations = list(dict.fromkeys(entry.citation_id for entry in trace))
        failed_citations = list(
            dict.fromkeys(entry.citation_id for entry in trace if entry.outcome == "FAIL")
        )

        return RuleEvaluationResult(
            verdict=verdict,
            trace=trace,
            passed_rules=passed_rules,
            failed_rules=failed_rules,
            unknown_rules=unknown_rules,
            citations=citations,
            failed_citations=failed_citations,
            normalized_slots=normalized,
        )
