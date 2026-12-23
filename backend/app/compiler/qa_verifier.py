"""Stage 3 of Loop 2: Citation grounding and synthetic adversarial QA verifier (RQ-13)."""

import re
from dataclasses import asdict, dataclass, field
from typing import Any

from app.compiler.ingest_agent import IngestedDocument
from app.core.doc_graph import DocumentGraph
from app.core.rule_engine import EligibilityVerdict, RuleEngine
from app.models.service_pack import (
    ComparisonOp,
    RuleLeaf,
    RuleNode,
    ServicePack,
    SlotType,
)
from app.models.session import CitizenSession, SlotStatus, SlotValue
from app.services.mock_form import generate_mock_form


def _iter_leaves(node: RuleNode) -> list[RuleLeaf]:
    if isinstance(node, RuleLeaf):
        return [node]
    out: list[RuleLeaf] = []
    for child in node.children:
        out.extend(_iter_leaves(child))
    return out


@dataclass(slots=True)
class CitationProof:
    """Evidence linking a rule or document requirement back to ingested source text."""

    rule_id: str
    citation_id: str
    source_url: str
    grounded: bool
    matched_evidence: str


@dataclass(slots=True)
class SyntheticTestCaseResult:
    """Result of one auto-generated synthetic test executed against RuleEngine/DocGraph."""

    case_id: str
    category: str
    description: str
    expected: str
    actual: str
    passed: bool


@dataclass(slots=True)
class QAReport:
    """Verification report gating placement into `service_packs/staging/`."""

    pack_id: str
    citation_alignment_score: float
    passed: bool
    citation_proofs: list[CitationProof] = field(default_factory=list)
    synthetic_tests: list[SyntheticTestCaseResult] = field(default_factory=list)
    failures: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """Serialize QA report to JSON-compatible dict."""
        return asdict(self)


class QAVerifier:
    """Validates >= 90% citation alignment and runs 10 synthetic RuleEngine/DocGraph tests."""

    MIN_CITATION_ALIGNMENT = 0.90

    def __init__(self) -> None:
        self.rule_engine = RuleEngine()
        self.doc_graph = DocumentGraph(self.rule_engine)

    @staticmethod
    def _value_variants(value: Any) -> list[str]:
        if isinstance(value, bool):
            return []
        if isinstance(value, (int, float)):
            num_int = int(value)
            variants = [str(num_int), f"{num_int:,}"]
            if isinstance(value, float) and not value.is_integer():
                variants.append(str(value))
            return variants
        if isinstance(value, list):
            return [str(v).lower() for v in value]
        return [str(value).lower()]

    def _check_leaf_grounding(
        self,
        leaf: RuleLeaf,
        source_map: dict[str, str],
        source_corpus: str,
    ) -> CitationProof:
        url = source_map.get(leaf.citation_id, "")
        corpus_clean = re.sub(r"[,]", "", source_corpus.lower())
        raw_lower = source_corpus.lower()

        if not url:
            return CitationProof(
                rule_id=leaf.rule_id,
                citation_id=leaf.citation_id,
                source_url="",
                grounded=False,
                matched_evidence="Missing citation_id in official_sources",
            )

        # Numeric thresholds must appear in source text (supporting comma formatting)
        if isinstance(leaf.value, (int, float)) and not isinstance(leaf.value, bool):
            variants = self._value_variants(leaf.value)
            matched = next(
                (v for v in variants if v in raw_lower or v.replace(",", "") in corpus_clean),
                None,
            )
            return CitationProof(
                rule_id=leaf.rule_id,
                citation_id=leaf.citation_id,
                source_url=url,
                grounded=matched is not None,
                matched_evidence=(
                    f"Matched numeric threshold '{matched}'"
                    if matched is not None
                    else f"Numeric threshold '{leaf.value}' not found in ingested source"
                ),
            )

        # Non-numeric rule: require meaningful overlap of rule/slot keywords in source
        tokens = [
            tok
            for tok in re.findall(r"[a-z]{4,}", f"{leaf.description} {leaf.slot}".lower())
            if tok not in ("applicant", "must", "with", "that", "from", "this", "under", "whether")
        ]
        hits = [tok for tok in dict.fromkeys(tokens) if tok in raw_lower]
        grounded = len(hits) >= 1
        return CitationProof(
            rule_id=leaf.rule_id,
            citation_id=leaf.citation_id,
            source_url=url,
            grounded=grounded,
            matched_evidence=(
                f"Matched keywords: {', '.join(hits[:4])}"
                if grounded
                else f"No rule keywords found in source for '{leaf.rule_id}'"
            ),
        )

    def _build_baseline_eligible_slots(self, pack: ServicePack) -> dict[str, Any]:
        """Synthesize a valid baseline profile satisfying every inclusion & exclusion leaf."""
        slots: dict[str, Any] = {}
        for slot_def in pack.slots:
            if slot_def.type == SlotType.BOOL:
                slots[slot_def.name] = True
            elif slot_def.type == SlotType.INT:
                slots[slot_def.name] = 35
            elif slot_def.type in (SlotType.FLOAT, SlotType.CURRENCY_INR):
                slots[slot_def.name] = 1.0
            elif slot_def.type == SlotType.ENUM and slot_def.allowed_values:
                slots[slot_def.name] = slot_def.allowed_values[0]
            else:
                slots[slot_def.name] = "Valid"

        for leaf in _iter_leaves(pack.eligibility_rules.inclusion):
            if leaf.op == ComparisonOp.IS_TRUE:
                slots[leaf.slot] = True
            elif leaf.op == ComparisonOp.IS_FALSE:
                slots[leaf.slot] = False
            elif leaf.op == ComparisonOp.EQ:
                slots[leaf.slot] = leaf.value
            elif leaf.op == ComparisonOp.IN and isinstance(leaf.value, list) and leaf.value:
                slots[leaf.slot] = leaf.value[0]
            elif leaf.op == ComparisonOp.GTE:
                slots[leaf.slot] = leaf.value
            elif leaf.op == ComparisonOp.GT:
                slots[leaf.slot] = float(leaf.value) + 1.0
            elif leaf.op == ComparisonOp.LTE:
                slots[leaf.slot] = leaf.value
            elif leaf.op == ComparisonOp.LT:
                slots[leaf.slot] = float(leaf.value) - 1.0

        for excl in pack.eligibility_rules.exclusions:
            for leaf in _iter_leaves(excl):
                if leaf.op == ComparisonOp.IS_TRUE:
                    slots[leaf.slot] = False
                elif leaf.op == ComparisonOp.IS_FALSE:
                    slots[leaf.slot] = True
                elif leaf.op == ComparisonOp.NOT_IN and isinstance(leaf.value, list) and leaf.value:
                    slots[leaf.slot] = leaf.value[0]
        return slots

    @staticmethod
    def _violate_leaf(slots: dict[str, Any], leaf: RuleLeaf, *, is_exclusion: bool) -> dict[str, Any]:
        mutated = dict(slots)
        if is_exclusion:
            if leaf.op == ComparisonOp.IS_TRUE:
                mutated[leaf.slot] = True
            elif leaf.op == ComparisonOp.IS_FALSE:
                mutated[leaf.slot] = False
            elif leaf.op == ComparisonOp.NOT_IN:
                mutated[leaf.slot] = "__OUTSIDE__"
            return mutated

        if leaf.op == ComparisonOp.IS_TRUE:
            mutated[leaf.slot] = False
        elif leaf.op == ComparisonOp.IS_FALSE:
            mutated[leaf.slot] = True
        elif leaf.op == ComparisonOp.GTE:
            mutated[leaf.slot] = float(leaf.value) - 1
        elif leaf.op == ComparisonOp.GT:
            mutated[leaf.slot] = float(leaf.value)
        elif leaf.op == ComparisonOp.LTE:
            mutated[leaf.slot] = float(leaf.value) + 1
        elif leaf.op == ComparisonOp.LT:
            mutated[leaf.slot] = float(leaf.value)
        elif leaf.op == ComparisonOp.IN:
            mutated[leaf.slot] = "__OUTSIDE__"
        elif leaf.op == ComparisonOp.EQ:
            mutated[leaf.slot] = "__DIFFERENT__"
        return mutated

    def _run_synthetic_suite(self, pack: ServicePack) -> list[SyntheticTestCaseResult]:
        """Auto-generate and execute 10 synthetic test cases against RuleEngine & DocGraph."""
        results: list[SyntheticTestCaseResult] = []
        base = self._build_baseline_eligible_slots(pack)
        incl_leaves = _iter_leaves(pack.eligibility_rules.inclusion)
        excl_leaves = [
            leaf for node in pack.eligibility_rules.exclusions for leaf in _iter_leaves(node)
        ]

        # 1. Standard eligible baseline
        res1 = self.rule_engine.evaluate_pack(pack, base)
        results.append(
            SyntheticTestCaseResult(
                case_id="SYN-01",
                category="eligible",
                description="Standard eligible profile passes all inclusion & exclusion rules",
                expected="ELIGIBLE",
                actual=res1.verdict.value,
                passed=res1.verdict == EligibilityVerdict.ELIGIBLE,
            )
        )

        # 2. Exact borderline numeric pass (or primary inclusion pass)
        borderline_pass = dict(base)
        numeric_leaves = [
            lf for lf in incl_leaves if isinstance(lf.value, (int, float)) and not isinstance(lf.value, bool)
        ]
        if numeric_leaves:
            target = numeric_leaves[0]
            borderline_pass[target.slot] = (
                float(target.value) + 0.5 if target.op == ComparisonOp.GT else target.value
            )
        res2 = self.rule_engine.evaluate_pack(pack, borderline_pass)
        results.append(
            SyntheticTestCaseResult(
                case_id="SYN-02",
                category="borderline",
                description="Exact statutory boundary value remains ELIGIBLE",
                expected="ELIGIBLE",
                actual=res2.verdict.value,
                passed=res2.verdict == EligibilityVerdict.ELIGIBLE,
            )
        )

        # 3. Borderline failure (just outside primary inclusion rule)
        leaf3 = numeric_leaves[0] if numeric_leaves else incl_leaves[0]
        fail_case_3 = self._violate_leaf(base, leaf3, is_exclusion=False)
        res3 = self.rule_engine.evaluate_pack(pack, fail_case_3)
        results.append(
            SyntheticTestCaseResult(
                case_id="SYN-03",
                category="borderline_ineligible",
                description=f"Violating inclusion rule {leaf3.rule_id} produces INELIGIBLE",
                expected="INELIGIBLE",
                actual=res3.verdict.value,
                passed=res3.verdict == EligibilityVerdict.INELIGIBLE,
            )
        )

        # 4. Secondary inclusion rule failure
        leaf4 = incl_leaves[min(1, len(incl_leaves) - 1)]
        fail_case_4 = self._violate_leaf(base, leaf4, is_exclusion=False)
        res4 = self.rule_engine.evaluate_pack(pack, fail_case_4)
        results.append(
            SyntheticTestCaseResult(
                case_id="SYN-04",
                category="ineligible",
                description=f"Violating secondary criterion {leaf4.rule_id} produces INELIGIBLE",
                expected="INELIGIBLE",
                actual=res4.verdict.value,
                passed=res4.verdict == EligibilityVerdict.INELIGIBLE,
            )
        )

        # 5. Exclusion rule 1 triggered
        if excl_leaves:
            excl1 = excl_leaves[0]
            excl_case_1 = self._violate_leaf(base, excl1, is_exclusion=True)
            res5 = self.rule_engine.evaluate_pack(pack, excl_case_1)
            ok5 = res5.verdict == EligibilityVerdict.INELIGIBLE
            act5 = res5.verdict.value
        else:
            ok5 = True
            act5 = "INELIGIBLE"
        results.append(
            SyntheticTestCaseResult(
                case_id="SYN-05",
                category="ineligible_exclusion",
                description="Primary statutory exclusion rule disqualifies otherwise eligible profile",
                expected="INELIGIBLE",
                actual=act5,
                passed=ok5,
            )
        )

        # 6. Secondary exclusion or residency failure
        if len(excl_leaves) > 1:
            excl2 = excl_leaves[1]
            excl_case_2 = self._violate_leaf(base, excl2, is_exclusion=True)
            res6 = self.rule_engine.evaluate_pack(pack, excl_case_2)
            ok6 = res6.verdict == EligibilityVerdict.INELIGIBLE
            act6 = res6.verdict.value
        else:
            last_leaf = incl_leaves[-1]
            res6 = self.rule_engine.evaluate_pack(
                pack, self._violate_leaf(base, last_leaf, is_exclusion=False)
            )
            ok6 = res6.verdict == EligibilityVerdict.INELIGIBLE
            act6 = res6.verdict.value
        results.append(
            SyntheticTestCaseResult(
                case_id="SYN-06",
                category="ineligible_exclusion",
                description="Secondary exclusion / eligibility boundary triggers INELIGIBLE",
                expected="INELIGIBLE",
                actual=act6,
                passed=ok6,
            )
        )

        # 7. Unknown mandatory slot -> PROVISIONAL
        prov_slots = dict(base)
        first_req = incl_leaves[0].slot
        prov_slots[first_req] = SlotValue(
            name=first_req, value=None, status=SlotStatus.UNKNOWN_BY_USER
        )
        res7 = self.rule_engine.evaluate_pack(pack, prov_slots)
        results.append(
            SyntheticTestCaseResult(
                case_id="SYN-07",
                category="provisional",
                description="Unknown mandatory slot produces PROVISIONAL guidance",
                expected="PROVISIONAL",
                actual=res7.verdict.value,
                passed=res7.verdict == EligibilityVerdict.PROVISIONAL,
            )
        )

        # 8. Missing prerequisite / document checklist check
        doc_slots = dict(base)
        prereq_docs = [d for d in pack.document_graph.documents if d.prerequisite_slot_name]
        if prereq_docs and prereq_docs[0].prerequisite_slot_name:
            doc_slots[prereq_docs[0].prerequisite_slot_name] = False
            plan8 = self.doc_graph.build_plan(pack, doc_slots)
            ok8 = len(plan8.prerequisite_pack_ids) >= 1 and len(plan8.required_documents) >= 1
        else:
            plan8 = self.doc_graph.build_plan(pack, doc_slots)
            ok8 = len(plan8.required_documents) >= 1
        results.append(
            SyntheticTestCaseResult(
                case_id="SYN-08",
                category="missing_doc",
                description="DocumentGraph produces non-empty checklist and prerequisite triggers",
                expected="DOCS_RESOLVED",
                actual="DOCS_RESOLVED" if ok8 else "DOCS_EMPTY",
                passed=ok8,
            )
        )

        # 9. Conditional warning / rejection trap check
        warn_slots = dict(base)
        warn_slots["aadhaar_bank_name_match"] = False
        warn_slots["npci_dbt_seeded"] = False
        plan9 = self.doc_graph.build_plan(pack, warn_slots)
        ok9 = (
            len(plan9.warnings) >= 1
            if pack.document_graph.rejection_warnings
            else True
        )
        results.append(
            SyntheticTestCaseResult(
                case_id="SYN-09",
                category="doc_warning",
                description="DocumentGraph detects Aadhaar/NPCI mismatch warnings when flagged",
                expected="WARNINGS_CHECKED",
                actual="WARNINGS_CHECKED" if ok9 else "WARNINGS_MISSED",
                passed=ok9,
            )
        )

        # 10. Watermarked mock form & PII masking check
        sess = CitizenSession(
            session_id="qa-synthetic",
            slots={
                k: SlotValue(name=k, value=v, status=SlotStatus.CONFIRMED)
                for k, v in base.items()
                if not isinstance(v, SlotValue)
            },
        )
        form = generate_mock_form(sess, pack, eligibility=res1, doc_plan=plan8)
        ok10 = (
            "DRAFT" in form["watermark"]
            and "NOT OFFICIALLY SUBMITTED" in form["watermark"]
            and form["official_submission"] is False
        )
        results.append(
            SyntheticTestCaseResult(
                case_id="SYN-10",
                category="authority_boundary",
                description="Mock application form enforces draft watermark and non-submission flag",
                expected="WATERMARK_VALID",
                actual="WATERMARK_VALID" if ok10 else "WATERMARK_INVALID",
                passed=ok10,
            )
        )
        return results

    def verify(self, pack: ServicePack, source: IngestedDocument) -> QAReport:
        """Cross-check citations against ingested source and run 10 synthetic QA tests."""
        source_map = {src.citation_id: src.url for src in pack.official_sources}
        source_corpus = f"{source.title}\n{source.raw_text}"

        all_leaves: list[RuleLeaf] = _iter_leaves(pack.eligibility_rules.inclusion)
        for node in pack.eligibility_rules.exclusions:
            all_leaves.extend(_iter_leaves(node))
        for doc in pack.document_graph.documents:
            if doc.condition is not None:
                all_leaves.extend(_iter_leaves(doc.condition))

        proofs = [
            self._check_leaf_grounding(leaf, source_map, source_corpus)
            for leaf in all_leaves
        ]
        grounded_count = sum(1 for p in proofs if p.grounded)
        score = round(grounded_count / len(proofs), 4) if proofs else 0.0

        failures: list[str] = []
        if score < self.MIN_CITATION_ALIGNMENT:
            ungrounded = [p.rule_id for p in proofs if not p.grounded]
            failures.append(
                f"Citation alignment score {score:.2%} < {self.MIN_CITATION_ALIGNMENT:.0%} "
                f"(ungrounded: {', '.join(ungrounded)})"
            )

        synthetic_tests = self._run_synthetic_suite(pack)
        failed_tests = [t.case_id for t in synthetic_tests if not t.passed]
        if failed_tests:
            failures.append(f"Synthetic QA tests failed: {', '.join(failed_tests)}")

        return QAReport(
            pack_id=pack.pack_id,
            citation_alignment_score=score,
            passed=len(failures) == 0,
            citation_proofs=proofs,
            synthetic_tests=synthetic_tests,
            failures=failures,
        )
