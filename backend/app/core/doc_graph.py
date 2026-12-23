"""Conditional document checklist and prerequisite pack sequencer (RQ-05)."""

from dataclasses import dataclass, field
from typing import Any

from app.core.rule_engine import RuleEngine
from app.models.service_pack import DocumentRequirement, RejectionWarning, ServicePack


@dataclass(slots=True)
class SequencedStep:
    """One ordered step in a prerequisite-aware application plan."""

    step_number: int
    pack_id: str
    pack_name_en: str
    title: str
    reason: str
    depends_on_pack_id: str | None = None
    required_documents: list[DocumentRequirement] = field(default_factory=list)
    carried_slots: dict[str, Any] = field(default_factory=dict)
    missing_slots: list[str] = field(default_factory=list)


@dataclass(slots=True)
class DocumentPlan:
    """Personalized document checklist, warnings, and Step 1 -> Step 2 plan."""

    required_documents: list[DocumentRequirement] = field(default_factory=list)
    skipped_documents: list[DocumentRequirement] = field(default_factory=list)
    pending_condition_documents: list[DocumentRequirement] = field(default_factory=list)
    expired_document_ids: list[str] = field(default_factory=list)
    prerequisite_pack_ids: list[str] = field(default_factory=list)
    steps: list[SequencedStep] = field(default_factory=list)
    warnings: list[RejectionWarning] = field(default_factory=list)


class DocumentGraph:
    """Filters conditional documents, detects expiry/warnings, and sequences prerequisites."""

    def __init__(self, rule_engine: RuleEngine | None = None) -> None:
        self._rule_engine = rule_engine or RuleEngine()

    def _filter_pack_documents(
        self, pack: ServicePack, normalized_slots: dict[str, Any]
    ) -> tuple[
        list[DocumentRequirement],
        list[DocumentRequirement],
        list[DocumentRequirement],
        list[str],
    ]:
        """Partition pack documents into required, skipped, pending-condition, and expired."""
        required: list[DocumentRequirement] = []
        skipped: list[DocumentRequirement] = []
        pending: list[DocumentRequirement] = []
        expired_ids: list[str] = []

        for doc in pack.document_graph.documents:
            if doc.condition is None:
                include = True
            else:
                cond_val = self._rule_engine.evaluate_node(doc.condition, normalized_slots)
                if cond_val is True:
                    include = True
                elif cond_val is False:
                    skipped.append(doc)
                    continue
                else:
                    pending.append(doc)
                    continue

            if include:
                required.append(doc)
                if self._is_document_expired(doc, normalized_slots):
                    expired_ids.append(doc.doc_id)

        return required, skipped, pending, expired_ids

    @staticmethod
    def _is_document_expired(doc: DocumentRequirement, slots: dict[str, Any]) -> bool:
        """Check deterministic expiry thresholds for a document requirement."""
        rule = doc.expiry_rule
        if rule is None:
            return False
        if rule.expired_flag_slot and slots.get(rule.expired_flag_slot) is True:
            return True
        if rule.age_slot and slots.get(rule.age_slot) is not None:
            return float(slots[rule.age_slot]) > float(rule.max_age_days)
        return False

    def _needs_prerequisite(
        self, doc: DocumentRequirement, slots: dict[str, Any]
    ) -> bool:
        """Determine whether a document's prerequisite Service Pack must run first."""
        if doc.prerequisite_pack_id is None:
            return False
        if self._is_document_expired(doc, slots):
            return True
        if doc.prerequisite_slot_name is None:
            return True
        return slots.get(doc.prerequisite_slot_name) is not True

    def _collect_warnings(
        self, pack: ServicePack, normalized_slots: dict[str, Any]
    ) -> list[RejectionWarning]:
        """Collect active rejection warnings based on `always_warn` or slot conditions."""
        active: list[RejectionWarning] = []
        for warning in pack.document_graph.rejection_warnings:
            if warning.always_warn:
                active.append(warning)
                continue
            if warning.condition is not None:
                matched = self._rule_engine.evaluate_node(warning.condition, normalized_slots)
                if matched is True:
                    active.append(warning)
        return active

    @staticmethod
    def _carry_shared_slots(
        source_pack: ServicePack,
        target_pack: ServicePack,
        normalized_slots: dict[str, Any],
    ) -> tuple[dict[str, Any], list[str]]:
        """Carry shared slot values from `source_pack` into `target_pack`."""
        source_shared = {
            s.name for s in source_pack.slots if s.shared_across_packs
        }
        target_slot_names = {s.name for s in target_pack.slots}
        carried: dict[str, Any] = {}
        for name in source_shared & target_slot_names:
            val = normalized_slots.get(name)
            if val is not None:
                carried[name] = val
        # Also include any slots already present in normalized_slots matching target_pack
        for name in target_slot_names:
            if name not in carried and normalized_slots.get(name) is not None:
                carried[name] = normalized_slots[name]

        missing = [
            s.name
            for s in target_pack.slots
            if s.required and carried.get(s.name) is None
        ]
        return carried, missing

    def build_plan(
        self,
        pack: ServicePack,
        raw_slots: dict[str, Any],
        available_packs: dict[str, ServicePack] | None = None,
    ) -> DocumentPlan:
        """Build personalized checklist, warnings, and Step 1 -> Step 2 prerequisite plan."""
        normalized_slots = self._rule_engine.normalize_slots(pack, raw_slots)
        required, skipped, pending, expired_ids = self._filter_pack_documents(
            pack, normalized_slots
        )
        warnings = self._collect_warnings(pack, normalized_slots)

        packs_map = dict(available_packs or {})
        packs_map[pack.pack_id] = pack

        # Resolve prerequisite chain (cycle-safe DFS post-order)
        ordered_prereq_ids: list[str] = []
        visited: set[str] = {pack.pack_id}

        def _visit_prereqs(current_pack: ServicePack, current_docs: list[DocumentRequirement]) -> None:
            for doc in current_docs:
                prereq_id = doc.prerequisite_pack_id
                if not prereq_id or not self._needs_prerequisite(doc, normalized_slots):
                    continue
                if prereq_id in visited:
                    continue
                visited.add(prereq_id)
                prereq_pack = packs_map.get(prereq_id)
                if prereq_pack is not None:
                    prereq_norm = self._rule_engine.normalize_slots(prereq_pack, raw_slots)
                    prereq_docs, _, _, _ = self._filter_pack_documents(prereq_pack, prereq_norm)
                    _visit_prereqs(prereq_pack, prereq_docs)
                ordered_prereq_ids.append(prereq_id)

        _visit_prereqs(pack, required)

        steps: list[SequencedStep] = []
        prev_pack_id: str | None = None

        for idx, prereq_id in enumerate(ordered_prereq_ids, start=1):
            prereq_pack = packs_map.get(prereq_id)
            if prereq_pack is None:
                steps.append(
                    SequencedStep(
                        step_number=idx,
                        pack_id=prereq_id,
                        pack_name_en=prereq_id,
                        title=f"Complete Prerequisite ({prereq_id})",
                        reason=f"Required prerequisite pack {prereq_id} before {pack.pack_id}.",
                        depends_on_pack_id=prev_pack_id,
                    )
                )
            else:
                prereq_norm = self._rule_engine.normalize_slots(prereq_pack, raw_slots)
                prereq_docs, _, _, _ = self._filter_pack_documents(prereq_pack, prereq_norm)
                carried, missing = self._carry_shared_slots(pack, prereq_pack, normalized_slots)
                steps.append(
                    SequencedStep(
                        step_number=idx,
                        pack_id=prereq_pack.pack_id,
                        pack_name_en=prereq_pack.name_en,
                        title=f"Step {idx}: Obtain {prereq_pack.name_en}",
                        reason=(
                            f"Prerequisite document missing or expired for {pack.pack_id}; "
                            f"shared slots carried over automatically."
                        ),
                        depends_on_pack_id=prev_pack_id,
                        required_documents=prereq_docs,
                        carried_slots=carried,
                        missing_slots=missing,
                    )
                )
            prev_pack_id = prereq_id

        final_step_num = len(steps) + 1
        final_missing = [
            s.name
            for s in pack.slots
            if s.required and normalized_slots.get(s.name) is None
        ]
        steps.append(
            SequencedStep(
                step_number=final_step_num,
                pack_id=pack.pack_id,
                pack_name_en=pack.name_en,
                title=f"Step {final_step_num}: Apply for {pack.name_en}",
                reason=(
                    f"Proceed after completing prerequisite {', '.join(ordered_prereq_ids)}."
                    if ordered_prereq_ids
                    else f"All prerequisites satisfied for {pack.pack_id}."
                ),
                depends_on_pack_id=prev_pack_id,
                required_documents=required,
                carried_slots=normalized_slots,
                missing_slots=final_missing,
            )
        )

        return DocumentPlan(
            required_documents=required,
            skipped_documents=skipped,
            pending_condition_documents=pending,
            expired_document_ids=expired_ids,
            prerequisite_pack_ids=ordered_prereq_ids,
            steps=steps,
            warnings=warnings,
        )
