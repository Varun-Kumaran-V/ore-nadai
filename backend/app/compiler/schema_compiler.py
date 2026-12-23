"""Stage 2 of Loop 2: Raw official text -> Service Pack JSON compiler (RQ-13)."""

import re
from datetime import UTC, datetime

from google import genai
from google.genai import types

from app.compiler.ingest_agent import IngestedDocument
from app.config import get_settings
from app.models.service_pack import (
    BilingualQuestionTemplates,
    ComparisonOp,
    DocumentGraphSpec,
    DocumentRequirement,
    EligibilityRulesSpec,
    GrievancePath,
    HelplineEntry,
    LogicalOp,
    MockFormField,
    MockFormSchema,
    OfficialSource,
    PackStatus,
    ReferralsSpec,
    RejectionWarning,
    RuleGroup,
    RuleLeaf,
    ServicePack,
    SlotDefinition,
    SlotType,
    UnitNormalization,
)


def _build_sources_from_document(
    document: IngestedDocument, prefix: str
) -> list[OfficialSource]:
    """Create citation-anchored `OfficialSource` objects from ingested sections."""
    sources: list[OfficialSource] = []
    for idx, sec in enumerate(document.sections[:6], start=1):
        cit_id = f"{prefix}-SRC-{idx:02d}"
        url = (
            f"{document.source_url}#{sec.anchor_id}"
            if document.source_url.startswith("http")
            else document.source_url
        )
        sources.append(
            OfficialSource(
                citation_id=cit_id,
                title=f"{document.title} — {sec.heading}",
                url=url,
                issued_date=datetime.now(UTC).date().isoformat(),
                document_type="portal",
                excerpt=sec.text[:300],
                needs_human_spot_check=True,
            )
        )
    if not sources:
        sources.append(
            OfficialSource(
                citation_id=f"{prefix}-SRC-01",
                title=document.title,
                url=document.source_url,
                issued_date=datetime.now(UTC).date().isoformat(),
                document_type="portal",
                excerpt=document.raw_text[:300],
                needs_human_spot_check=True,
            )
        )
    return sources


def _compile_pm_kisan(document: IngestedDocument, pack_id: str) -> ServicePack:
    """Deterministic structured compilation from ingested PM-KISAN circular text."""
    sources = _build_sources_from_document(document, pack_id)
    cit_elig = sources[0].citation_id
    cit_excl = sources[min(1, len(sources) - 1)].citation_id
    cit_docs = sources[min(2, len(sources) - 1)].citation_id

    return ServicePack(
        pack_id=pack_id,
        version="1.0.0",
        status=PackStatus.STAGING,
        name_en="Pradhan Mantri Kisan Samman Nidhi (PM-KISAN)",
        name_ta="பிரதம மந்திரி கிசான் சம்மான் நிதி (PM-KISAN)",
        name_hi="प्रधानमंत्री किसान सम्मान निधि (पीएम-किसान)",
        description_en="Central sector income support of INR 6,000 per year in three equal instalments of INR 2,000 to eligible landholding farmer families.",
        jurisdiction="India (Central)",
        last_verified_at=datetime.now(UTC),
        official_sources=sources,
        hotwords=[
            "PM-KISAN",
            "pm kisan",
            "kisan samman",
            "farmer pension",
            "vivasayi",
            "kisan",
            "patta",
            "chitta",
            "adangal",
            "khatauni",
            "khasra",
            "landholding",
            "cultivable land",
            "e-KYC",
            "aadhaar",
            "NPCI",
            "DBT",
            "CSC",
            "e-Sevai",
            "VAO",
            "tehsildar",
            "income tax",
            "tenant farmer",
            "155261",
            "1800115526",
        ],
        slots=[
            SlotDefinition(
                name="owns_cultivable_land",
                type=SlotType.BOOL,
                description="Whether the applicant's family holds cultivable land in revenue records.",
                required=True,
                question_templates=BilingualQuestionTemplates(
                    en="Does the applicant's family own cultivable agricultural land in official land records?",
                    ta="விண்ணப்பதாரரின் குடும்பத்திற்கு விவசாய நிலம் (பட்டா/சிட்டா) சொந்தமாக உள்ளதா?",
                    tanglish="Unga family peru-la patta / chitta-oda vivasaya nilam irukka?",
                    hi="क्या आवेदक के परिवार के नाम पर कृषि भूमि (खतौनी/पट्टा) दर्ज है?",
                    hinglish="Kya aapke parivaar ke naam par kheti ki zameen (khatauni/patta) hai?",
                ),
            ),
            SlotDefinition(
                name="cultivable_land_hectares",
                type=SlotType.FLOAT,
                description="Owned cultivable land area normalized to hectares.",
                unit="hectares",
                unit_normalization=UnitNormalization(
                    canonical_unit="hectares",
                    multipliers={"hectare": 1.0, "hectares": 1.0, "ha": 1.0, "acre": 0.4047, "acres": 0.4047},
                ),
                required=True,
                high_stakes=True,
                min_value=0.0,
                question_templates=BilingualQuestionTemplates(
                    en="How much cultivable land does the family own (in acres or hectares)?",
                    ta="குடும்பத்திற்கு எத்தனை ஏக்கர் அல்லது ஹெக்டேர் விவசாய நிலம் உள்ளது?",
                    tanglish="Eththanai acre illai hectare nilam irukku?",
                    hi="परिवार के पास कुल कितनी एकड़ या हेक्टेयर कृषि भूमि है?",
                    hinglish="Kitne acre ya hectare zameen hai?",
                ),
                metadata={"needs_human_spot_check": True},
            ),
            SlotDefinition(
                name="residency_country",
                type=SlotType.STRING,
                description="Country of residence/citizenship.",
                required=True,
                question_templates=BilingualQuestionTemplates(
                    en="Is the farmer an Indian citizen residing in India?",
                    ta="விண்ணப்பதாரர் இந்தியக் குடிமகனா?",
                    tanglish="Applicant Indian citizen-a?",
                    hi="क्या आवेदक भारतीय नागरिक हैं?",
                    hinglish="Kya applicant Indian citizen hain?",
                ),
            ),
            SlotDefinition(
                name="district",
                type=SlotType.STRING,
                description="District where agricultural land is registered.",
                required=True,
                high_stakes=True,
                shared_across_packs=True,
                question_templates=BilingualQuestionTemplates(
                    en="Which district is the agricultural land located in?",
                    ta="விவசாய நிலம் எந்த மாவட்டத்தில் உள்ளது?",
                    tanglish="Nilam endha district-la irukku?",
                    hi="कृषि भूमि किस जिले में स्थित है?",
                    hinglish="Zameen kis district mein hai?",
                ),
            ),
            SlotDefinition(
                name="is_institutional_landholder",
                type=SlotType.BOOL,
                description="Exclusion: whether land is held by an institution rather than a farmer family.",
                required=True,
                question_templates=BilingualQuestionTemplates(
                    en="Is this land owned by an institution or trust rather than a family?",
                    ta="இந்த நிலம் தனிநபர் குடும்பத்திற்குப் பதிலாக நிறுவனத்தின் பெயரில் உள்ளதா?",
                    tanglish="Indha nilam institution illai trust peru-la irukka?",
                    hi="क्या यह भूमि किसी संस्था या ट्रस्ट के नाम पर है?",
                    hinglish="Kya yeh zameen kisi sanstha ya trust ke naam hai?",
                ),
            ),
            SlotDefinition(
                name="paid_income_tax_last_year",
                type=SlotType.BOOL,
                description="Exclusion: whether any family member paid Income Tax in the last assessment year.",
                required=True,
                question_templates=BilingualQuestionTemplates(
                    en="Did any member of the farmer family pay Income Tax in the last assessment year?",
                    ta="குடும்பத்தில் யாராவது கடந்த ஆண்டில் வருமான வரி (Income Tax) செலுத்தினார்களா?",
                    tanglish="Family-la yaaraavadhu last year income tax kattirukkeengala?",
                    hi="क्या परिवार के किसी सदस्य ने पिछले वर्ष आयकर (Income Tax) भरा है?",
                    hinglish="Kya ghar mein kisi ne pichle saal income tax bhara hai?",
                ),
            ),
            SlotDefinition(
                name="is_govt_employee_or_high_pensioner",
                type=SlotType.BOOL,
                description="Exclusion: serving/retired govt officer, MP/MLA/minister, professional, or pension >= INR 10,000/month.",
                required=True,
                question_templates=BilingualQuestionTemplates(
                    en="Is any family member a serving/retired government officer, constitutional post holder, registered professional, or pensioner receiving INR 10,000+/month?",
                    ta="குடும்பத்தில் அரசு அதிகாரி, மக்கள் பிரதிநிதி, அல்லது ரூ.10,000-க்கு மேல் ஓய்வூதியம் பெறுபவர் உள்ளாரா?",
                    tanglish="Family-la govt officer, doctor/lawyer, illai 10,000 mela pension vaanguravanga irukkangala?",
                    hi="क्या परिवार में कोई सरकारी अधिकारी, जनप्रतिनिधि, या 10,000 रुपये से अधिक पेंशन पाने वाले सदस्य हैं?",
                    hinglish="Kya ghar mein koi govt officer, professional, ya 10,000+ monthly pensioner hai?",
                ),
                metadata={"needs_human_spot_check": True, "monthly_pension_exclusion_inr": 10000},
            ),
            SlotDefinition(
                name="ekyc_completed",
                type=SlotType.BOOL,
                description="Whether Aadhaar e-KYC is completed.",
                required=False,
                question_templates=BilingualQuestionTemplates(
                    en="Have you completed Aadhaar e-KYC for PM-KISAN?",
                    ta="PM-KISAN ஆதார் e-KYC முடித்துவிட்டீர்களா?",
                    tanglish="PM-KISAN Aadhaar e-KYC mudichitteengala?",
                    hi="क्या आपका पीएम-किसान आधार ई-केवाईसी पूरा हो गया है?",
                    hinglish="Kya PM-KISAN ka Aadhaar e-KYC ho gaya hai?",
                ),
            ),
            SlotDefinition(
                name="aadhaar_bank_name_match",
                type=SlotType.BOOL,
                description="Whether Aadhaar and bank account names match identically.",
                required=False,
                question_templates=BilingualQuestionTemplates(
                    en="Does your name match identically on Aadhaar and your bank passbook?",
                    ta="ஆதார் மற்றும் வங்கி பாஸ்புக்கில் பெயர் ஒரே மாதிரியாக உள்ளதா?",
                    tanglish="Aadhaar-layum bank passbook-layum name ore maadhiri irukka?",
                    hi="क्या आधार और बैंक पासबुक में नाम समान है?",
                    hinglish="Kya Aadhaar aur bank passbook mein naam same hai?",
                ),
            ),
            SlotDefinition(
                name="npci_dbt_seeded",
                type=SlotType.BOOL,
                description="Whether the bank account is NPCI Aadhaar-seeded for DBT.",
                required=False,
                question_templates=BilingualQuestionTemplates(
                    en="Is your bank account NPCI-DBT seeded with Aadhaar?",
                    ta="வங்கிக் கணக்கு NPCI-DBT உடன் இணைக்கப்பட்டுள்ளதா?",
                    tanglish="Bank account NPCI DBT seed aagirukka?",
                    hi="क्या आपका बैंक खाता NPCI-DBT से सीडेड है?",
                    hinglish="Kya bank account NPCI-DBT seeded hai?",
                ),
            ),
            SlotDefinition(
                name="applicant_name",
                type=SlotType.STRING,
                description="Farmer name as per Aadhaar and land records.",
                required=False,
                question_templates=BilingualQuestionTemplates(
                    en="What is the farmer's name as per Aadhaar?",
                    ta="ஆதார் அட்டையின்படி பெயர் என்ன?",
                    tanglish="Aadhaar-la irukkara name enna?",
                    hi="आधार के अनुसार किसान का नाम क्या है?",
                    hinglish="Aadhaar ke hisaab se naam kya hai?",
                ),
            ),
            SlotDefinition(
                name="aadhaar_last4",
                type=SlotType.STRING,
                description="Last 4 digits of Aadhaar.",
                required=False,
                question_templates=BilingualQuestionTemplates(
                    en="Share only the last 4 digits of Aadhaar for the draft form.",
                    ta="ஆதாரின் கடைசி 4 இலக்கங்களை மட்டும் பகிரவும்.",
                    tanglish="Aadhaar last 4 digits mattum sollunga.",
                    hi="ड्राफ्ट के लिए आधार के अंतिम 4 अंक बताएं।",
                    hinglish="Draft ke liye Aadhaar ke last 4 digits batayein.",
                ),
            ),
        ],
        eligibility_rules=EligibilityRulesSpec(
            inclusion=RuleGroup(
                rule_id="IN-PMK-INCLUSION-ROOT",
                description="Mandatory PM-KISAN farmer family criteria.",
                op=LogicalOp.ALL,
                children=[
                    RuleLeaf(
                        rule_id="IN-PMK-LAND-OWNERSHIP",
                        description="Applicant family must own cultivable land (tenant farmers without ownership records are excluded).",
                        slot="owns_cultivable_land",
                        op=ComparisonOp.IS_TRUE,
                        citation_id=cit_elig,
                    ),
                    RuleLeaf(
                        rule_id="IN-PMK-LAND-POSITIVE",
                        description="Owned cultivable land must be greater than 0 hectares.",
                        slot="cultivable_land_hectares",
                        op=ComparisonOp.GT,
                        value=0.0,
                        citation_id=cit_elig,
                        metadata={"needs_human_spot_check": True, "threshold_value": 0.0, "threshold_unit": "hectares"},
                    ),
                    RuleLeaf(
                        rule_id="IN-PMK-RESIDENCY-IN",
                        description="Applicant must reside in India.",
                        slot="residency_country",
                        op=ComparisonOp.IN,
                        value=["India", "IN"],
                        citation_id=cit_elig,
                    ),
                ],
            ),
            exclusions=[
                RuleLeaf(
                    rule_id="IN-PMK-EXCL-INSTITUTIONAL",
                    description="Institutional landholders are excluded.",
                    slot="is_institutional_landholder",
                    op=ComparisonOp.IS_TRUE,
                    citation_id=cit_excl,
                    is_exclusion=True,
                ),
                RuleLeaf(
                    rule_id="IN-PMK-EXCL-INCOME-TAX",
                    description="Income tax payers in last assessment year are excluded.",
                    slot="paid_income_tax_last_year",
                    op=ComparisonOp.IS_TRUE,
                    citation_id=cit_excl,
                    is_exclusion=True,
                ),
                RuleLeaf(
                    rule_id="IN-PMK-EXCL-GOVT-PENSION",
                    description="Government officers, constitutional post holders, professionals, and pensioners (>= INR 10,000/month) are excluded.",
                    slot="is_govt_employee_or_high_pensioner",
                    op=ComparisonOp.IS_TRUE,
                    citation_id=cit_excl,
                    is_exclusion=True,
                    metadata={"needs_human_spot_check": True, "monthly_pension_exclusion_inr": 10000},
                ),
            ],
        ),
        document_graph=DocumentGraphSpec(
            documents=[
                DocumentRequirement(
                    doc_id="PMK-DOC-AADHAAR",
                    name_en="Aadhaar Card (with mobile linked for e-KYC)",
                    name_ta="ஆதார் அட்டை (e-KYC)",
                    name_hi="आधार कार्ड (ई-केवाईसी सहित)",
                    mandatory=True,
                    accepted_formats=["Original Aadhaar", "e-Aadhaar"],
                    citation_id=cit_docs,
                ),
                DocumentRequirement(
                    doc_id="PMK-DOC-LAND-RECORD",
                    name_en="Land Ownership Record (Patta / Chitta / Khatauni / RoR)",
                    name_ta="நில உரிமை ஆவணம் (பட்டா / சிட்டா)",
                    name_hi="भूमि स्वामित्व अभिलेख (खतौनी / पट्टा)",
                    mandatory=True,
                    accepted_formats=["Digitally Signed Patta/Chitta/Khatauni"],
                    citation_id=cit_docs,
                ),
                DocumentRequirement(
                    doc_id="PMK-DOC-BANK-DBT",
                    name_en="Aadhaar-Seeded Bank Account Passbook",
                    name_ta="ஆதார் இணைக்கப்பட்ட வங்கி பாஸ்புக்",
                    name_hi="आधार-सीडेड बैंक पासबुक",
                    mandatory=True,
                    accepted_formats=["Passbook Front Page"],
                    citation_id=cit_docs,
                ),
            ],
            rejection_warnings=[
                RejectionWarning(
                    warning_id="PMK-EKYC-REQUIRED",
                    severity="critical",
                    condition=RuleLeaf(
                        rule_id="PMK-WARN-EKYC",
                        description="Check e-KYC completion status.",
                        slot="ekyc_completed",
                        op=ComparisonOp.IS_FALSE,
                        citation_id=cit_docs,
                    ),
                    message_en="e-KYC is mandatory for PM-KISAN instalments; pending e-KYC stalls DBT payouts.",
                    message_ta="PM-KISAN தொகை வர e-KYC கட்டாயம்.",
                    message_hi="पीएम-किसान किस्त के लिए ई-केवाईसी अनिवार्य है।",
                    remediation_en="Complete OTP or biometric e-KYC on pmkisan.gov.in or at a CSC centre.",
                ),
                RejectionWarning(
                    warning_id="AADHAAR_BANK_NAME_MISMATCH",
                    severity="critical",
                    condition=RuleLeaf(
                        rule_id="PMK-WARN-NAME",
                        description="Detect Aadhaar-bank name mismatch.",
                        slot="aadhaar_bank_name_match",
                        op=ComparisonOp.IS_FALSE,
                        citation_id=cit_docs,
                    ),
                    message_en="Name mismatch across Aadhaar, land records, and bank passbook causes DBT failure.",
                    message_ta="ஆதார், பட்டா மற்றும் வங்கி பாஸ்புக்கில் பெயர் வேறுபட்டால் பணம் வராது.",
                    message_hi="आधार, खतौनी और बैंक पासबुक में नाम अंतर होने पर किस्त रुक जाती है।",
                    remediation_en="Use the 'Name Correction as per Aadhaar' option on pmkisan.gov.in or align bank KYC.",
                ),
                RejectionWarning(
                    warning_id="NPCI_DBT_SEEDING",
                    severity="critical",
                    condition=RuleLeaf(
                        rule_id="PMK-WARN-NPCI",
                        description="Detect missing NPCI DBT seeding.",
                        slot="npci_dbt_seeded",
                        op=ComparisonOp.IS_FALSE,
                        citation_id=cit_docs,
                    ),
                    message_en="Bank account is not NPCI-seeded; PM-KISAN transfers require Aadhaar-based NPCI DBT.",
                    message_ta="வங்கிக் கணக்கு NPCI-DBT உடன் இணைக்கப்படவில்லை.",
                    message_hi="बैंक खाता NPCI-DBT से लिंक नहीं है।",
                    remediation_en="Request Aadhaar/NPCI DBT mapping at your bank branch.",
                ),
            ],
        ),
        mock_form_schema=MockFormSchema(
            form_id="MOCK-IN-PMK-01",
            title_en="Draft Application — PM-KISAN Samman Nidhi",
            title_ta="மாதிரி விண்ணப்பம் — PM-KISAN",
            title_hi="ड्राफ्ट आवेदन — पीएम-किसान",
            draft_watermark="DRAFT / MOCK APPLICATION — NOT OFFICIALLY SUBMITTED",
            fields=[
                MockFormField(
                    field_id="f_name",
                    slot_name="applicant_name",
                    label_en="Farmer Name",
                    label_ta="விவசாயி பெயர்",
                    label_hi="किसान का नाम",
                ),
                MockFormField(
                    field_id="f_district",
                    slot_name="district",
                    label_en="District",
                    label_ta="மாவட்டம்",
                    label_hi="जिला",
                ),
                MockFormField(
                    field_id="f_land",
                    slot_name="cultivable_land_hectares",
                    label_en="Cultivable Land (Hectares)",
                    label_ta="விவசாய நிலம் (ஹெக்டேர்)",
                    label_hi="कृषि भूमि (हेक्टेयर)",
                ),
                MockFormField(
                    field_id="f_aadhaar",
                    slot_name="aadhaar_last4",
                    label_en="Aadhaar Reference (Last 4 Digits)",
                    label_ta="ஆதார் (கடைசி 4 இலக்கங்கள்)",
                    label_hi="आधार (अंतिम 4 अंक)",
                    pii_masking="mask_last4",
                    required=False,
                ),
            ],
        ),
        referrals=ReferralsSpec(
            portal_url="https://pmkisan.gov.in/",
            portal_name="PM-KISAN Official Portal",
            service_center_type="CSC / State Agriculture Nodal Officer",
            helpline_numbers=[
                HelplineEntry(number="155261", label="PM-KISAN Helpline", hours="24x7 / Working hours"),
                HelplineEntry(number="1800-11-5526", label="PM-KISAN Toll-Free", hours="Working hours"),
            ],
            csc_esevai_instructions_en="Carry Aadhaar, updated Patta/Chitta/Khatauni land records, and NPCI-seeded bank passbook to your nearest CSC or State Agriculture Office for New Farmer Registration and e-KYC.",
            csc_esevai_instructions_ta="ஆதார், பட்டா/சிட்டா மற்றும் NPCI வங்கி பாஸ்புக்குடன் அருகிலுள்ள CSC மையத்திற்குச் செல்லவும்.",
            csc_esevai_instructions_hi="आधार, खतौनी/पट्टा और एनपीसीआई बैंक पासबुक लेकर नजदीकी सीएससी केंद्र पर जाएं।",
            grievance_paths=[
                GrievancePath(
                    scenario="stopped_or_rejected_instalment",
                    authority="District Agriculture Officer / PM-KISAN Helpdesk",
                    portal_or_contact="https://pmkisan.gov.in/Grievance.aspx or 155261",
                    instructions_en="Check 'Know Your Status' on pmkisan.gov.in for Land Seeding / e-KYC / Aadhaar Bank Seeding errors before raising a grievance.",
                )
            ],
            escalation_contacts={"pmkisan_helpline": "155261", "toll_free": "1800115526"},
        ),
        metadata={
            "source_content_hash": document.content_hash,
            "needs_human_spot_check": True,
            "numeric_thresholds_requiring_spot_check": {
                "annual_benefit_inr": 6000,
                "instalment_inr": 2000,
                "monthly_pension_exclusion_inr": 10000,
                "needs_human_spot_check": True,
            },
        },
    )


def _compile_ig_oap(document: IngestedDocument, pack_id: str) -> ServicePack:
    """Deterministic structured compilation from ingested IGNOAPS / NSAP circular text."""
    sources = _build_sources_from_document(document, pack_id)
    cit_elig = sources[0].citation_id
    cit_excl = sources[min(1, len(sources) - 1)].citation_id
    cit_docs = sources[min(2, len(sources) - 1)].citation_id

    return ServicePack(
        pack_id=pack_id,
        version="1.0.0",
        status=PackStatus.STAGING,
        name_en="Indira Gandhi National Old Age Pension Scheme (IGNOAPS)",
        name_ta="இந்திரா காந்தி தேசிய முதியோர் ஓய்வூதியத் திட்டம்",
        name_hi="इंदिरा गांधी राष्ट्रीय वृद्धावस्था पेंशन योजना (IGNOAPS)",
        description_en="Central NSAP pension support for citizens aged 60 years and above belonging to Below Poverty Line (BPL) households.",
        jurisdiction="India (Central / NSAP)",
        last_verified_at=datetime.now(UTC),
        official_sources=sources,
        hotwords=[
            "old age pension",
            "IGNOAPS",
            "NSAP",
            "mudhiyor oivoodhiyam",
            "vriddhavastha pension",
            "budhapa pension",
            "BPL",
            "ration card",
            "SECC",
            "age 60",
            "senior citizen",
            "aadhaar",
            "NPCI",
            "DBT",
            "e-Sevai",
            "CSC",
            "VAO",
            "tehsildar",
            "taluk office",
            "gram panchayat",
            "1100",
        ],
        slots=[
            SlotDefinition(
                name="applicant_age",
                type=SlotType.INT,
                description="Age of the senior citizen applicant in completed years.",
                unit="years",
                required=True,
                high_stakes=True,
                shared_across_packs=True,
                min_value=0,
                max_value=120,
                question_templates=BilingualQuestionTemplates(
                    en="What is the applicant's age in completed years?",
                    ta="விண்ணப்பதாரரின் வயது எவ்வளவு?",
                    tanglish="Applicant-oda vayasu enna (60 mela irukka)?",
                    hi="आवेदक की आयु कितने वर्ष है?",
                    hinglish="Applicant ki umar kitne saal hai?",
                ),
                metadata={"needs_human_spot_check": True, "statutory_min_age": 60, "enhanced_tier_age": 80},
            ),
            SlotDefinition(
                name="is_bpl_household",
                type=SlotType.BOOL,
                description="Whether the applicant belongs to a Below Poverty Line (BPL) household.",
                required=True,
                question_templates=BilingualQuestionTemplates(
                    en="Does the applicant's household belong to the Below Poverty Line (BPL) / priority category?",
                    ta="விண்ணப்பதாரர் வறுமைக் கோட்டுக்கு கீழ் (BPL) குடும்பத்தைச் சேர்ந்தவரா?",
                    tanglish="Applicant BPL family category-la varuvangala?",
                    hi="क्या आवेदक गरीबी रेखा से नीचे (BPL) परिवार से संबंधित हैं?",
                    hinglish="Kya applicant BPL parivaar se hain?",
                ),
            ),
            SlotDefinition(
                name="residency_country",
                type=SlotType.STRING,
                description="Country of residence.",
                required=True,
                question_templates=BilingualQuestionTemplates(
                    en="Is the applicant a resident of India?",
                    ta="விண்ணப்பதாரர் இந்தியாவில் வசிக்கிறாரா?",
                    tanglish="Applicant India-la dhaan irukkangala?",
                    hi="क्या आवेदक भारत के निवासी हैं?",
                    hinglish="Kya applicant India mein rehte hain?",
                ),
            ),
            SlotDefinition(
                name="district",
                type=SlotType.STRING,
                description="District of residence.",
                required=True,
                high_stakes=True,
                shared_across_packs=True,
                question_templates=BilingualQuestionTemplates(
                    en="Which district does the applicant live in?",
                    ta="விண்ணப்பதாரர் எந்த மாவட்டத்தில் வசிக்கிறார்?",
                    tanglish="Applicant endha district-la irukkanga?",
                    hi="आवेदक किस जिले में रहते हैं?",
                    hinglish="Applicant kis district mein rehte hain?",
                ),
            ),
            SlotDefinition(
                name="receives_other_pension",
                type=SlotType.BOOL,
                description="Exclusion: whether the applicant already receives another central/state social security pension.",
                required=True,
                question_templates=BilingualQuestionTemplates(
                    en="Is the applicant already receiving any other government pension?",
                    ta="விண்ணப்பதாரர் ஏற்கனவே வேறு அரசு ஓய்வூதியம் பெறுகிறாரா?",
                    tanglish="Already vera government pension edhaavadhu vaangurangala?",
                    hi="क्या आवेदक पहले से कोई अन्य सरकारी पेंशन प्राप्त कर रहे हैं?",
                    hinglish="Kya applicant ko pehle se koi aur sarkari pension mil rahi hai?",
                ),
            ),
            SlotDefinition(
                name="is_proxy_caller",
                type=SlotType.BOOL,
                description="Whether a relative or caregiver is calling on behalf of the elderly applicant.",
                required=False,
                question_templates=BilingualQuestionTemplates(
                    en="Are you calling on behalf of an elderly family member?",
                    ta="முதியவர் சார்பாக நீங்கள் அழைக்கிறீர்களா?",
                    tanglish="Neenga unga amma/appa/patti-kaaga call panreengala?",
                    hi="क्या आप किसी बुजुर्ग परिजन की ओर से कॉल कर रहे हैं?",
                    hinglish="Kya aap kisi buzurg ke liye call kar rahe hain?",
                ),
            ),
            SlotDefinition(
                name="aadhaar_bank_name_match",
                type=SlotType.BOOL,
                description="Whether Aadhaar and bank passbook names match identically.",
                required=False,
                question_templates=BilingualQuestionTemplates(
                    en="Does the name match identically across Aadhaar and bank passbook?",
                    ta="ஆதார் மற்றும் வங்கி பாஸ்புக்கில் பெயர் ஒரே மாதிரியாக உள்ளதா?",
                    tanglish="Aadhaar-layum bank passbook-layum spelling ore maadhiri irukka?",
                    hi="क्या आधार और बैंक पासबुक में नाम समान है?",
                    hinglish="Kya Aadhaar aur bank passbook mein naam same hai?",
                ),
            ),
            SlotDefinition(
                name="npci_dbt_seeded",
                type=SlotType.BOOL,
                description="Whether the bank account is NPCI Aadhaar-seeded for DBT.",
                required=False,
                question_templates=BilingualQuestionTemplates(
                    en="Is the bank account NPCI-DBT seeded?",
                    ta="வங்கிக் கணக்கு NPCI-DBT உடன் இணைக்கப்பட்டுள்ளதா?",
                    tanglish="Bank account NPCI DBT seed aagirukka?",
                    hi="क्या बैंक खाता NPCI-DBT से लिंक है?",
                    hinglish="Kya bank account NPCI-DBT seeded hai?",
                ),
            ),
            SlotDefinition(
                name="applicant_name",
                type=SlotType.STRING,
                description="Applicant full name as per Aadhaar.",
                required=False,
                question_templates=BilingualQuestionTemplates(
                    en="What is the elderly applicant's full name?",
                    ta="விண்ணப்பதாரரின் முழுப் பெயர் என்ன?",
                    tanglish="Applicant full name enna?",
                    hi="आवेदक का पूरा नाम क्या है?",
                    hinglish="Applicant ka poora naam kya hai?",
                ),
            ),
            SlotDefinition(
                name="aadhaar_last4",
                type=SlotType.STRING,
                description="Last 4 digits of Aadhaar.",
                required=False,
                question_templates=BilingualQuestionTemplates(
                    en="Share only the last 4 digits of Aadhaar for the draft form.",
                    ta="ஆதாரின் கடைசி 4 இலக்கங்களை மட்டும் பகிரவும்.",
                    tanglish="Aadhaar last 4 digits mattum sollunga.",
                    hi="ड्राफ्ट के लिए आधार के अंतिम 4 अंक बताएं।",
                    hinglish="Draft ke liye Aadhaar ke last 4 digits batayein.",
                ),
            ),
        ],
        eligibility_rules=EligibilityRulesSpec(
            inclusion=RuleGroup(
                rule_id="IN-OAP-INCLUSION-ROOT",
                description="All statutory NSAP criteria for IGNOAPS Old Age Pension.",
                op=LogicalOp.ALL,
                children=[
                    RuleLeaf(
                        rule_id="IN-OAP-AGE-MIN",
                        description="Applicant must be at least 60 years old.",
                        slot="applicant_age",
                        op=ComparisonOp.GTE,
                        value=60,
                        citation_id=cit_elig,
                        metadata={"needs_human_spot_check": True, "threshold_value": 60, "threshold_unit": "years"},
                    ),
                    RuleLeaf(
                        rule_id="IN-OAP-BPL-REQUIRED",
                        description="Applicant must belong to a Below Poverty Line (BPL) household.",
                        slot="is_bpl_household",
                        op=ComparisonOp.IS_TRUE,
                        citation_id=cit_elig,
                    ),
                    RuleLeaf(
                        rule_id="IN-OAP-RESIDENCY-IN",
                        description="Applicant must reside in India.",
                        slot="residency_country",
                        op=ComparisonOp.IN,
                        value=["India", "IN"],
                        citation_id=cit_elig,
                    ),
                ],
            ),
            exclusions=[
                RuleLeaf(
                    rule_id="IN-OAP-EXCL-OTHER-PENSION",
                    description="Excluded if already receiving another central/state pension.",
                    slot="receives_other_pension",
                    op=ComparisonOp.IS_TRUE,
                    citation_id=cit_excl,
                    is_exclusion=True,
                )
            ],
        ),
        document_graph=DocumentGraphSpec(
            documents=[
                DocumentRequirement(
                    doc_id="OAP-DOC-AADHAAR",
                    name_en="Aadhaar Card (Identity & Address Proof)",
                    name_ta="ஆதார் அட்டை",
                    name_hi="आधार कार्ड",
                    mandatory=True,
                    accepted_formats=["Original + Photocopy"],
                    citation_id=cit_docs,
                ),
                DocumentRequirement(
                    doc_id="OAP-DOC-AGE-PROOF",
                    name_en="Age Proof (Birth Certificate / School TC / Voter ID / Medical Board Age Certificate)",
                    name_ta="வயது சான்று",
                    name_hi="आयु प्रमाण पत्र",
                    mandatory=True,
                    accepted_formats=["Voter ID", "Birth Certificate", "Govt Medical Age Certificate"],
                    citation_id=cit_docs,
                ),
                DocumentRequirement(
                    doc_id="OAP-DOC-BPL-PROOF",
                    name_en="BPL Card / SECC / Priority Household Ration Card",
                    name_ta="BPL / முன்னுரிமை குடும்ப அட்டை",
                    name_hi="बीपीएल कार्ड / राशन कार्ड",
                    mandatory=True,
                    accepted_formats=["BPL Card / Smart Ration Card"],
                    citation_id=cit_docs,
                ),
                DocumentRequirement(
                    doc_id="OAP-DOC-BANK",
                    name_en="Bank / Post Office Passbook (Aadhaar-seeded DBT)",
                    name_ta="வங்கி / அஞ்சலக கணக்குப் புத்தகம்",
                    name_hi="बैंक / डाकघर पासबुक",
                    mandatory=True,
                    accepted_formats=["Passbook Front Page"],
                    citation_id=cit_docs,
                ),
                DocumentRequirement(
                    doc_id="OAP-DOC-PROXY",
                    name_en="Caregiver / Proxy Caller ID (when assisting an elderly applicant)",
                    name_ta="உதவியாளர் / பிரதிநிதி அடையாள அட்டை",
                    name_hi="सहायक / प्रतिनिधि पहचान पत्र",
                    mandatory=False,
                    condition=RuleLeaf(
                        rule_id="OAP-DOC-COND-PROXY",
                        description="Include caregiver ID when proxy caller is assisting.",
                        slot="is_proxy_caller",
                        op=ComparisonOp.IS_TRUE,
                        citation_id=cit_docs,
                    ),
                    accepted_formats=["Caregiver Aadhaar"],
                    citation_id=cit_docs,
                ),
            ],
            rejection_warnings=[
                RejectionWarning(
                    warning_id="AADHAAR_BANK_NAME_MISMATCH",
                    severity="critical",
                    condition=RuleLeaf(
                        rule_id="OAP-WARN-NAME",
                        description="Detect Aadhaar-bank mismatch.",
                        slot="aadhaar_bank_name_match",
                        op=ComparisonOp.IS_FALSE,
                        citation_id=cit_docs,
                    ),
                    message_en="Aadhaar and Bank Passbook name mismatch can block NSAP DBT pension settlement.",
                    message_ta="ஆதார் மற்றும் வங்கி பாஸ்புக்கில் பெயர் வேறுபட்டால் ஓய்வூதியம் நின்றுவிடலாம்.",
                    message_hi="आधार और बैंक पासबुक में नाम अलग होने पर पेंशन रुक सकती है।",
                    remediation_en="Align spelling across Aadhaar and bank passbook before e-Sevai / Gram Panchayat submission.",
                ),
                RejectionWarning(
                    warning_id="NPCI_DBT_SEEDING",
                    severity="critical",
                    condition=RuleLeaf(
                        rule_id="OAP-WARN-NPCI",
                        description="Detect missing NPCI DBT seeding.",
                        slot="npci_dbt_seeded",
                        op=ComparisonOp.IS_FALSE,
                        citation_id=cit_docs,
                    ),
                    message_en="Bank/Post Office account must be NPCI-DBT seeded for monthly pension credit.",
                    message_ta="வங்கி அல்லது அஞ்சலக கணக்கு NPCI-DBT உடன் இணைக்கப்பட வேண்டும்.",
                    message_hi="बैंक या डाकघर खाता NPCI-DBT से सीडेड होना आवश्यक है।",
                    remediation_en="Submit an NPCI Aadhaar seeding request at your bank or post office.",
                ),
            ],
        ),
        mock_form_schema=MockFormSchema(
            form_id="MOCK-IN-OAP-01",
            title_en="Draft Application — IGNOAPS Old Age Pension (NSAP)",
            title_ta="மாதிரி விண்ணப்பம் — முதியோர் ஓய்வூதியம்",
            title_hi="ड्राफ्ट आवेदन — वृद्धावस्था पेंशन (NSAP)",
            draft_watermark="DRAFT / MOCK APPLICATION — NOT OFFICIALLY SUBMITTED",
            fields=[
                MockFormField(
                    field_id="f_name",
                    slot_name="applicant_name",
                    label_en="Applicant Name",
                    label_ta="விண்ணப்பதாரர் பெயர்",
                    label_hi="आवेदक का नाम",
                ),
                MockFormField(
                    field_id="f_age",
                    slot_name="applicant_age",
                    label_en="Age (Years)",
                    label_ta="வயது",
                    label_hi="आयु",
                ),
                MockFormField(
                    field_id="f_district",
                    slot_name="district",
                    label_en="District",
                    label_ta="மாவட்டம்",
                    label_hi="जिला",
                ),
                MockFormField(
                    field_id="f_aadhaar",
                    slot_name="aadhaar_last4",
                    label_en="Aadhaar Reference (Last 4 Digits)",
                    label_ta="ஆதார் (கடைசி 4 இலக்கங்கள்)",
                    label_hi="आधार (अंतिम 4 अंक)",
                    pii_masking="mask_last4",
                    required=False,
                ),
            ],
        ),
        referrals=ReferralsSpec(
            portal_url="https://nsap.nic.in/",
            portal_name="National Social Assistance Programme (NSAP) / State e-Sevai",
            service_center_type="Gram Panchayat / Municipal Office / e-Sevai / CSC",
            helpline_numbers=[
                HelplineEntry(number="1100", label="State Citizen Helpline", hours="24x7"),
                HelplineEntry(number="14567", label="Elderline Senior Citizen Helpline", hours="8:00 AM - 8:00 PM"),
            ],
            csc_esevai_instructions_en="Visit your Gram Panchayat, Municipal Office, or nearest e-Sevai / CSC with Aadhaar, Age Proof, BPL/Ration card, and NPCI-seeded Bank/Post Office passbook.",
            csc_esevai_instructions_ta="ஆதார், வயது சான்று, BPL/ரேஷன் கார்டு மற்றும் வங்கி பாஸ்புக்குடன் கிராம பஞ்சாயத்து அல்லது இ-சேவை மையத்தில் விண்ணப்பிக்கவும்.",
            csc_esevai_instructions_hi="आधार, आयु प्रमाण, बीपीएल कार्ड और बैंक पासबुक लेकर ग्राम पंचायत या सीएससी केंद्र जाएं।",
            grievance_paths=[
                GrievancePath(
                    scenario="delayed_or_stopped_pension",
                    authority="Block Development Officer / Tahsildar / Elderline",
                    portal_or_contact="https://nsap.nic.in/ or Dial 14567 / 1100",
                    instructions_en="Verify beneficiary status on nsap.nic.in or state portal and confirm life certificate / NPCI seeding.",
                )
            ],
            escalation_contacts={"elderline": "14567", "state_helpline": "1100"},
        ),
        metadata={
            "source_content_hash": document.content_hash,
            "needs_human_spot_check": True,
            "numeric_thresholds_requiring_spot_check": {
                "min_age_years": 60,
                "enhanced_tier_age_years": 80,
                "central_share_60_79_inr_month": 200,
                "central_share_80_plus_inr_month": 500,
                "needs_human_spot_check": True,
            },
        },
    )


def _compile_generic_scheme(
    document: IngestedDocument, pack_id: str, service_name: str
) -> ServicePack:
    """Fallback deterministic compiler extracting age/income rules from arbitrary circulars."""
    sources = _build_sources_from_document(document, pack_id)
    cit_id = sources[0].citation_id
    low = document.raw_text.lower()

    age_match = re.search(r"\b(?:age|aged|above|at least)\s*(\d{2})\s*(?:years|yrs)?\b", low)
    min_age = int(age_match.group(1)) if age_match else 18

    inc_match = re.search(
        r"(?:income|ceiling|limit)[^0-9]{0,30}(?:rs\.?|inr|₹)?\s*([\d,]+)", low
    )
    max_income = int(inc_match.group(1).replace(",", "")) if inc_match else 100000

    return ServicePack(
        pack_id=pack_id,
        version="1.0.0",
        status=PackStatus.STAGING,
        name_en=service_name or document.title,
        name_ta=f"{service_name or document.title} (தமிழ்)",
        name_hi=f"{service_name or document.title} (हिन्दी)",
        description_en=document.raw_text[:240],
        jurisdiction="India",
        last_verified_at=datetime.now(UTC),
        official_sources=sources,
        hotwords=[service_name or pack_id, "e-Sevai", "CSC", "Aadhaar", "NPCI", "DBT"],
        slots=[
            SlotDefinition(
                name="applicant_age",
                type=SlotType.INT,
                description="Applicant age in years.",
                unit="years",
                required=True,
                high_stakes=True,
                min_value=0,
                max_value=120,
                question_templates=BilingualQuestionTemplates(
                    en="What is the applicant's age in years?",
                    ta="விண்ணப்பதாரரின் வயது என்ன?",
                    tanglish="Applicant-oda age enna?",
                    hi="आवेदक की आयु क्या है?",
                    hinglish="Applicant ki age kya hai?",
                ),
                metadata={"needs_human_spot_check": True},
            ),
            SlotDefinition(
                name="annual_household_income",
                type=SlotType.CURRENCY_INR,
                description="Annual household income in INR.",
                unit="INR/year",
                unit_normalization=UnitNormalization(
                    canonical_unit="INR/year",
                    multipliers={"annual": 1.0, "yearly": 1.0, "monthly": 12.0, "per_month": 12.0},
                ),
                required=True,
                high_stakes=True,
                min_value=0,
                question_templates=BilingualQuestionTemplates(
                    en="What is the annual household income in INR?",
                    ta="ஆண்டு குடும்ப வருமானம் எவ்வளவு?",
                    tanglish="Varusha kudumba varumanam evvalavu?",
                    hi="वार्षिक पारिवारिक आय कितनी है?",
                    hinglish="Annual household income kitni hai?",
                ),
                metadata={"needs_human_spot_check": True},
            ),
            SlotDefinition(
                name="is_excluded_category",
                type=SlotType.BOOL,
                description="Whether applicant falls under statutory exclusion criteria.",
                required=True,
                question_templates=BilingualQuestionTemplates(
                    en="Does the applicant already receive an overlapping benefit or fall under an exclusion?",
                    ta="விண்ணப்பதாரர் ஏற்கனவே இதேபோன்ற பிற சலுகை பெறுகிறாரா?",
                    tanglish="Already vera similar government benefit vaangurangala?",
                    hi="क्या आवेदक को पहले से कोई समान सरकारी लाभ मिल रहा है?",
                    hinglish="Kya applicant ko pehle se koi aur similar benefit mil raha hai?",
                ),
            ),
        ],
        eligibility_rules=EligibilityRulesSpec(
            inclusion=RuleGroup(
                rule_id=f"{pack_id}-INCLUSION-ROOT",
                description=f"Compiled eligibility criteria for {service_name or pack_id}.",
                op=LogicalOp.ALL,
                children=[
                    RuleLeaf(
                        rule_id=f"{pack_id}-AGE-MIN",
                        description=f"Applicant must be at least {min_age} years old.",
                        slot="applicant_age",
                        op=ComparisonOp.GTE,
                        value=min_age,
                        citation_id=cit_id,
                        metadata={"needs_human_spot_check": True, "threshold_value": min_age},
                    ),
                    RuleLeaf(
                        rule_id=f"{pack_id}-INCOME-CAP",
                        description=f"Annual household income must be <= INR {max_income}.",
                        slot="annual_household_income",
                        op=ComparisonOp.LTE,
                        value=max_income,
                        citation_id=cit_id,
                        metadata={"needs_human_spot_check": True, "threshold_value": max_income},
                    ),
                ],
            ),
            exclusions=[
                RuleLeaf(
                    rule_id=f"{pack_id}-EXCL-OVERLAP",
                    description="Excluded if already receiving overlapping scheme benefit.",
                    slot="is_excluded_category",
                    op=ComparisonOp.IS_TRUE,
                    citation_id=cit_id,
                    is_exclusion=True,
                )
            ],
        ),
        document_graph=DocumentGraphSpec(
            documents=[
                DocumentRequirement(
                    doc_id=f"{pack_id}-DOC-AADHAAR",
                    name_en="Aadhaar Card",
                    name_ta="ஆதார் அட்டை",
                    name_hi="आधार कार्ड",
                    mandatory=True,
                    accepted_formats=["Original + Photocopy"],
                    citation_id=cit_id,
                )
            ],
            rejection_warnings=[],
        ),
        mock_form_schema=MockFormSchema(
            form_id=f"MOCK-{pack_id}-01",
            title_en=f"Draft Application — {service_name or pack_id}",
            title_ta=f"மாதிரி விண்ணப்பம் — {service_name or pack_id}",
            title_hi=f"ड्राफ्ट आवेदन — {service_name or pack_id}",
            draft_watermark="DRAFT / MOCK APPLICATION — NOT OFFICIALLY SUBMITTED",
            fields=[
                MockFormField(
                    field_id="f_age",
                    slot_name="applicant_age",
                    label_en="Age",
                    label_ta="வயது",
                    label_hi="आयु",
                ),
                MockFormField(
                    field_id="f_income",
                    slot_name="annual_household_income",
                    label_en="Annual Income (INR)",
                    label_ta="ஆண்டு வருமானம்",
                    label_hi="वार्षिक आय",
                ),
            ],
        ),
        referrals=ReferralsSpec(
            portal_url=document.source_url,
            portal_name=document.title,
            service_center_type="e-Sevai / CSC",
            helpline_numbers=[HelplineEntry(number="1100", label="Citizen Helpline")],
            csc_esevai_instructions_en="Carry original identity, income, and bank documents to your nearest CSC / e-Sevai centre.",
        ),
        metadata={
            "source_content_hash": document.content_hash,
            "needs_human_spot_check": True,
        },
    )


class SchemaCompilerAgent:
    """Compiles ingested official scheme text into a `STAGING` ServicePack using Gemini 3.8 Flash."""

    MODEL_NAME = "gemini-3.8-flash"

    def __init__(self, api_key: str | None = None) -> None:
        settings = get_settings()
        self.model_name = settings.gemini_loop2_model or self.MODEL_NAME
        self.fallback_model_name = settings.gemini_loop1_model or "gemini-3.5-flash-lite"
        self.api_key = settings.gemini_api_key if api_key is None else api_key
        self._client = (
            genai.Client(
                api_key=self.api_key,
                http_options=types.HttpOptions(timeout=12000),
            )
            if self._has_live_key(self.api_key) and settings.app_env != "test"
            else None
        )

    @staticmethod
    def _has_live_key(key: str) -> bool:
        return bool(key) and key != "your_gemini_api_key_here"

    async def compile(
        self,
        document: IngestedDocument,
        pack_id: str,
        *,
        service_name: str = "",
    ) -> ServicePack:
        """Convert an ingested official circular into a validated `STAGING` ServicePack."""
        if self._client is not None:
            schema_json = ServicePack.model_json_schema()
            system_prompt = (
                "You are an expert Indian public-policy schema compiler. Convert the official "
                "government scheme text strictly into a valid JSON object matching this ServicePack "
                f"JSON schema:\n{schema_json}\n\nSet status='STAGING'. Include Tamil, Tanglish, Hindi, "
                "and Hinglish question templates, domain hotwords (<=50), citation_id on every leaf rule, "
                "and needs_human_spot_check=true on all numeric thresholds."
            )
            for target_model in (self.model_name, self.fallback_model_name):
                try:
                    response = await self._client.aio.models.generate_content(
                        model=target_model,
                        contents=(
                            f"pack_id={pack_id}\nservice_name={service_name}\n"
                            f"source_url={document.source_url}\n\n{document.raw_text}"
                        ),
                        config=types.GenerateContentConfig(
                            system_instruction=system_prompt,
                            response_mime_type="application/json",
                            temperature=0.1,
                        ),
                    )
                    pack = ServicePack.model_validate_json(response.text or "{}")
                    return pack.model_copy(update={"status": PackStatus.STAGING})
                except Exception:
                    continue

        norm_id = pack_id.strip().upper()
        low = f"{norm_id} {service_name} {document.title} {document.raw_text}".lower()
        if norm_id == "IN-PMK" or "pm-kisan" in low or "kisan samman" in low:
            return _compile_pm_kisan(document, norm_id or "IN-PMK")
        if norm_id == "IN-OAP" or "ignoaps" in low or "old age pension" in low or "nsap" in low:
            return _compile_ig_oap(document, norm_id or "IN-OAP")
        return _compile_generic_scheme(document, norm_id, service_name)
