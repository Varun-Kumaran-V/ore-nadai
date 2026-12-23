import type {
  AdminPacksResponse,
  AssistantResponsePayload,
  DocPlan,
  FSMState,
  InspectorDebugPayload,
  LanguageCode,
  MockForm,
  PackDetail,
  RuleTraceItem,
  ServerEvent,
  SessionAuditResponse,
  SessionRestoredPayload,
  SlotRecord,
  TelemetryResponse,
} from '../types/contract';

export interface DemoSession {
  session_id: string;
  state: FSMState;
  turn_count: number;
  language: LanguageCode;
  low_literacy_mode: boolean;
  active_pack_id: string | null;
  proxy_mode: boolean;
  caller_role: string;
  slots: Record<string, SlotRecord>;
  last_eligibility: string | null;
  last_doc_plan: DocPlan | null;
  last_mock_form: MockForm | null;
  last_response: AssistantResponsePayload | null;
  telemetry_turns: InspectorDebugPayload[];
  audit_trail: Array<{
    turn: number;
    from_state: FSMState;
    to_state: FSMState;
    event: string;
    timestamp: string;
  }>;
  guard_events_log: string[];
  retry_count: number;
}

export const DEMO_PACK_DETAILS: Record<string, PackDetail> = {
  'TN-DWP': {
    pack_id: 'TN-DWP',
    title: 'Tamil Nadu Destitute Widow Pension Scheme',
    jurisdiction: 'Tamil Nadu',
    department: 'Social Welfare & Women Empowerment Department',
    version: '2026.1',
    status: 'LIVE',
    rule_count: 4,
    description:
      'Monthly social security pension of INR 1,200 for destitute widows domiciled in Tamil Nadu meeting age, income, and marital-status criteria.',
    citations: {
      'TN-SWD-DWP-01': {
        citation_id: 'TN-SWD-DWP-01',
        title: 'Domicile & Widowhood Eligibility',
        source_document: 'G.O.(Ms) No. 78, Social Welfare Dept, Tamil Nadu',
        clause_text:
          'Applicant must be a legally wedded widow residing permanently in Tamil Nadu and not remarried as of the application date.',
        effective_date: '2024-04-01',
      },
      'TN-SWD-DWP-02': {
        citation_id: 'TN-SWD-DWP-02',
        title: 'Minimum Age Threshold (18 Years)',
        source_document: 'TN Social Security Pension Manual §4.2',
        clause_text:
          'Unlike General Old Age Pension (60+), Destitute Widow Pension is open to eligible widows aged 18 years and above.',
        effective_date: '2024-04-01',
      },
      'TN-SWD-DWP-03': {
        citation_id: 'TN-SWD-DWP-03',
        title: 'Annual Household Income Ceiling (INR 72,000)',
        source_document: 'G.O.(Ms) No. 112, Revenue & Disaster Management',
        clause_text:
          'Total annual household income from all sources must not exceed INR 72,000 per annum, verified via valid Revenue Income Certificate.',
        effective_date: '2025-01-15',
      },
      'TN-SWD-DWP-04': {
        citation_id: 'TN-SWD-DWP-04',
        title: 'Mandatory Documentary Proof & Bank Linkage',
        source_document: 'e-Sevai Portal Service Code REV-114 Operational Guidelines',
        clause_text:
          'Requires Husband Death Certificate, Destitute Widow Certificate from Tahsildar, valid Income Certificate (<12 months), Aadhaar, and seeded savings bank passbook.',
        effective_date: '2025-02-01',
      },
    },
    rules: [
      {
        rule_id: 'TN-DWP-RESIDENCY',
        description: 'District must be within Tamil Nadu.',
        citation_id: 'TN-SWD-DWP-01',
      },
      {
        rule_id: 'TN-DWP-AGE-MIN',
        description: 'Applicant age must be >= 18 years.',
        citation_id: 'TN-SWD-DWP-02',
      },
      {
        rule_id: 'TN-DWP-INCOME-CAP',
        description: 'Annual household income must be <= INR 72,000.',
        citation_id: 'TN-SWD-DWP-03',
      },
      {
        rule_id: 'TN-DWP-DOC-PREREQ',
        description: 'Valid Income Certificate required before e-Sevai filing.',
        citation_id: 'TN-SWD-DWP-04',
      },
    ],
  },
  'TN-INC': {
    pack_id: 'TN-INC',
    title: 'Tamil Nadu Revenue Income Certificate (e-Sevai REV-101)',
    jurisdiction: 'Tamil Nadu',
    department: 'Revenue & Disaster Management Department',
    version: '2026.1',
    status: 'LIVE',
    rule_count: 3,
    description:
      'Official annual family income certification issued by Tahsildar via e-Sevai / CSC centers for scholarships and welfare schemes.',
    citations: {
      'TN-REV-INC-01': {
        citation_id: 'TN-REV-INC-01',
        title: 'e-Sevai REV-101 Eligibility & Validity',
        source_document: 'TNeGA Revenue Service Charter REV-101',
        clause_text:
          'Any resident family in Tamil Nadu may apply through VAO/RI verification; issued certificate remains valid for 1 year from date of signature.',
        effective_date: '2024-06-01',
      },
      'TN-REV-INC-02': {
        citation_id: 'TN-REV-INC-02',
        title: 'Supporting Salary / Self-Declaration Proof',
        source_document: 'Revenue Circular RC-441/2024',
        clause_text:
          'Requires Ration Card / Smart Card, Aadhaar, Self-Declaration form, and employer pay slip or VAO field inquiry report.',
        effective_date: '2024-09-10',
      },
    },
    rules: [
      {
        rule_id: 'TN-INC-RESIDENCY',
        description: 'Applicant must reside in a Tamil Nadu revenue district.',
        citation_id: 'TN-REV-INC-01',
      },
      {
        rule_id: 'TN-INC-INCOME-DECLARED',
        description: 'Annual household income figure must be declared.',
        citation_id: 'TN-REV-INC-02',
      },
    ],
  },
  'PM-KISAN': {
    pack_id: 'PM-KISAN',
    title: 'PM-KISAN Installment Hold Remediation & e-KYC',
    jurisdiction: 'Central / All India',
    department: 'Ministry of Agriculture & Farmers Welfare',
    version: '2026.1',
    status: 'LIVE',
    rule_count: 3,
    description:
      'Diagnoses and resolves stopped PM-KISAN installments due to Land Seeding = No, Aadhaar DBT NPCI mapper mismatch, or pending e-KYC.',
    citations: {
      'GOI-AGRI-PMK-01': {
        citation_id: 'GOI-AGRI-PMK-01',
        title: 'Mandatory Land Seeding & e-KYC',
        source_document: 'PM-KISAN Operational Guidelines Rev. 2024 §6.3',
        clause_text:
          'All three compliance flags—Land Seeding (Yes), e-KYC (Completed), and Aadhaar Bank Account Seeding (Active)—must be green for installment release.',
        effective_date: '2024-11-01',
      },
      'GOI-AGRI-PMK-02': {
        citation_id: 'GOI-AGRI-PMK-02',
        title: 'Tehsil / Block Agriculture Officer Remediation',
        source_document: 'PM-KISAN State Nodal SOP',
        clause_text:
          'When portal shows Land Seeding: No, submit Patta/Khatauni copy and Aadhaar at Block Agriculture Office or CSC for PFMS re-verification.',
        effective_date: '2024-11-01',
      },
    },
    rules: [
      {
        rule_id: 'PMK-LAND-SEEDING',
        description: 'Portal Land Seeding status must be Yes for direct release.',
        citation_id: 'GOI-AGRI-PMK-01',
      },
      {
        rule_id: 'PMK-EKYC-STATUS',
        description: 'Biometric or OTP e-KYC must be completed.',
        citation_id: 'GOI-AGRI-PMK-01',
      },
    ],
  },
  'TN-OAP': {
    pack_id: 'TN-OAP',
    title: 'Indira Gandhi National Old Age Pension (TN-IGNOAPS)',
    jurisdiction: 'Tamil Nadu',
    department: 'Social Welfare & Revenue Department',
    version: '2026.1',
    status: 'LIVE',
    rule_count: 3,
    description:
      'Monthly pension for senior citizens aged 60+ belonging to BPL / low-income households.',
    citations: {
      'TN-SWD-OAP-01': {
        citation_id: 'TN-SWD-OAP-01',
        title: 'Senior Citizen Age Threshold (60+ Years)',
        source_document: 'NSAP / TN Social Security Rules §3.1',
        clause_text: 'Applicant must have completed 60 years of age with valid age proof and BPL/destitute income criteria.',
        effective_date: '2024-04-01',
      },
    },
    rules: [
      {
        rule_id: 'TN-OAP-AGE-60',
        description: 'Applicant age must be >= 60 years.',
        citation_id: 'TN-SWD-OAP-01',
      },
    ],
  },
};

export const DEMO_ADMIN_PACKS: AdminPacksResponse = {
  live: Object.values(DEMO_PACK_DETAILS).map((p) => ({
    pack_id: p.pack_id,
    title: p.title,
    jurisdiction: p.jurisdiction,
    department: p.department,
    version: p.version,
    status: 'LIVE',
    rule_count: p.rule_count,
  })),
  staging: ['KA-GRUHA-LAKSHMI-v1', 'MH-LADKI-BAHIN-v1', 'TN-MAGALIR-URIMAI-v2'],
  queue: [
    {
      job_id: 'JOB-8821',
      topic: 'TN Kalaignar Magalir Urimai Thogai Appeal',
      language: 'ta / tanglish',
      request_count: 418,
      status: 'SYNTHETIC_QA_RUNNING',
    },
    {
      job_id: 'JOB-8834',
      topic: 'UP Widow Pension PFMS Bank Rejection',
      language: 'hi / hinglish',
      request_count: 279,
      status: 'CIRCULAR_PARSING',
    },
  ],
};

const TN_DISTRICTS = [
  'chennai',
  'madurai',
  'coimbatore',
  'trichy',
  'tiruchirappalli',
  'salem',
  'tirunelveli',
  'vellore',
  'erode',
  'thanjavur',
  'kancheepuram',
  'chengalpattu',
  'dindigul',
  'thoothukudi',
  'cuddalore',
];

export function redactPII(text: string): { cleanText: string; guardEvents: string[] } {
  const guards: string[] = [];
  let cleanText = text;

  const aadhaarPattern = /\b\d{4}[-\s]?\d{4}[-\s]?\d{4}\b/g;
  if (aadhaarPattern.test(cleanText)) {
    guards.push('aadhaar');
    cleanText = cleanText.replace(aadhaarPattern, '[REDACTED-AADHAAR]');
  }

  const otpPattern = /\b(otp|pin)\s*(is|:|=)?\s*\d{4,6}\b/gi;
  if (otpPattern.test(cleanText)) {
    guards.push('otp_blocked');
    cleanText = cleanText.replace(otpPattern, '[REDACTED-OTP]');
  }

  return { cleanText, guardEvents: guards };
}

export function createInitialDemoSession(
  sessionId: string,
  language: LanguageCode = 'tanglish',
  lowLiteracyMode = false
): DemoSession {
  return {
    session_id: sessionId,
    state: 'INTAKE',
    turn_count: 0,
    language,
    low_literacy_mode: lowLiteracyMode,
    active_pack_id: null,
    proxy_mode: false,
    caller_role: 'applicant',
    slots: {},
    last_eligibility: null,
    last_doc_plan: null,
    last_mock_form: null,
    last_response: null,
    telemetry_turns: [],
    audit_trail: [],
    guard_events_log: [],
    retry_count: 0,
  };
}

function normalizeAnnualIncome(val: number, unit: string | null): number {
  if (unit === 'monthly') return val * 12;
  if (unit === 'lakhs') return val * 100000;
  return val;
}

export function extractSlotsFromText(
  text: string,
  turn: number,
  existing: Record<string, SlotRecord>
): {
  slots: Record<string, SlotRecord>;
  detectedPackId: string | null;
  proxyMode: boolean;
  expiredDocMentioned: boolean;
  landSeedingNo: boolean;
} {
  const lower = text.toLowerCase();
  const slots: Record<string, SlotRecord> = { ...existing };

  const proxyMode =
    /(enga amma|my mother|mummy|patti|grandmother|amma-ku|mother-ku|father|appa|for my )/i.test(lower) ||
    Boolean(slots.proxy_mode?.value);

  // Detect pack (primary scheme keywords take priority over supporting doc mentions)
  let detectedPackId: string | null = null;
  if (/pm-kisan|pm kisan|installment|land seeding|kisan/i.test(lower)) {
    detectedPackId = 'PM-KISAN';
  } else if (/widow|husband|kanavar|vidhwa|destitute/i.test(lower)) {
    detectedPackId = 'TN-DWP';
  } else if (/old age|vayasana|senior/i.test(lower)) {
    detectedPackId = 'TN-OAP';
  } else if (/income certificate|scholarship|rev-101|income cert/i.test(lower)) {
    detectedPackId = 'TN-INC';
  } else if (/pension/i.test(lower)) {
    detectedPackId = 'TN-DWP';
  }

  // Extract age
  const ageMatch =
    lower.match(/(?:age|aged|vayasu|umar)\s*(?:is|:)?\s*(\d{2})\b/) ||
    lower.match(/\b(\d{2})\s*(?:years|yrs|vayasu|saal)\b/);
  if (ageMatch) {
    const ageVal = parseInt(ageMatch[1], 10);
    if (ageVal >= 15 && ageVal <= 110) {
      slots.applicant_age = {
        name: 'applicant_age',
        value: ageVal,
        unit: 'years',
        status: 'confirmed',
        confidence: 0.96,
        source_turn: turn,
        high_stakes: true,
      };
    }
  }

  // Extract income
  const lakhMatch = lower.match(/(\d+(?:\.\d+)?)\s*(?:lakhs?|lakh|lpa)/i);
  const monthlyMatch = lower.match(/(?:rs\.?|inr|₹)?\s*(\d{3,6})\s*(?:per\s*month|\/month|monthly|maasam|mahina)/i);
  const genericIncomeMatch = lower.match(/(?:income|earning|sambalam|varumanam)\s*(?:is|of|:)?\s*(?:rs\.?|inr|₹)?\s*(\d{3,7})/i);

  if (lakhMatch) {
    const lakhs = parseFloat(lakhMatch[1]);
    slots.annual_household_income = {
      name: 'annual_household_income',
      value: Math.round(lakhs * 100000),
      unit: 'annual',
      status: 'confirmed',
      confidence: 0.94,
      source_turn: turn,
      high_stakes: true,
    };
  } else if (monthlyMatch) {
    const monthly = parseInt(monthlyMatch[1], 10);
    slots.annual_household_income = {
      name: 'annual_household_income',
      value: monthly,
      unit: 'monthly',
      status: 'confirmed',
      confidence: 0.95,
      source_turn: turn,
      high_stakes: true,
    };
  } else if (genericIncomeMatch) {
    const raw = parseInt(genericIncomeMatch[1], 10);
    const inferredUnit = raw <= 20000 ? 'monthly' : 'annual';
    slots.annual_household_income = {
      name: 'annual_household_income',
      value: raw,
      unit: inferredUnit,
      status: 'confirmed',
      confidence: 0.91,
      source_turn: turn,
      high_stakes: true,
    };
  }

  // Extract district
  for (const d of TN_DISTRICTS) {
    if (lower.includes(d)) {
      const formatted = d.charAt(0).toUpperCase() + d.slice(1);
      slots.district = {
        name: 'district',
        value: formatted,
        unit: null,
        status: 'confirmed',
        confidence: 0.97,
        source_turn: turn,
        high_stakes: true,
      };
      break;
    }
  }

  // Widow status
  if (/widow|husband poyitu|kanavar|vidhwa/i.test(lower)) {
    slots.marital_status = {
      name: 'marital_status',
      value: 'widow',
      unit: null,
      status: 'confirmed',
      confidence: 0.98,
      source_turn: turn,
      high_stakes: true,
    };
  }

  const expiredDocMentioned = /expired|2022|2023|pazhaya|old income/i.test(lower);
  if (expiredDocMentioned) {
    slots.income_cert_status = {
      name: 'income_cert_status',
      value: 'expired',
      unit: null,
      status: 'confirmed',
      confidence: 0.93,
      source_turn: turn,
      high_stakes: false,
    };
  } else if (/no income certificate|don't have income|illai/i.test(lower)) {
    slots.income_cert_status = {
      name: 'income_cert_status',
      value: 'missing',
      unit: null,
      status: 'confirmed',
      confidence: 0.92,
      source_turn: turn,
      high_stakes: false,
    };
  }

  const landSeedingNo = /land seeding.*no|'no'|not seeded|seeding illa/i.test(lower);
  if (landSeedingNo) {
    slots.land_seeding_status = {
      name: 'land_seeding_status',
      value: 'No',
      unit: null,
      status: 'confirmed',
      confidence: 0.96,
      source_turn: turn,
      high_stakes: true,
    };
  }

  return { slots, detectedPackId, proxyMode, expiredDocMentioned, landSeedingNo };
}

export function evaluatePackRules(
  packId: string,
  slots: Record<string, SlotRecord>
): {
  verdict: 'ELIGIBLE' | 'INELIGIBLE' | 'PROVISIONAL';
  ruleTrace: RuleTraceItem[];
  citations: string[];
  docPlan: DocPlan;
  mockForm: MockForm | null;
  audioChunksPlan: string[][];
} {
  if (packId === 'PM-KISAN') {
    const landNo = String(slots.land_seeding_status?.value ?? 'No').toLowerCase() === 'no';
    const ruleTrace: RuleTraceItem[] = [
      {
        rule_id: 'PMK-LAND-SEEDING',
        rule_kind: 'inclusion',
        description: 'Portal Land Seeding must be marked Yes before installment release.',
        slot: 'land_seeding_status',
        operator: 'eq',
        expected_value: 'Yes',
        actual_value: slots.land_seeding_status?.value ?? 'No',
        outcome: landNo ? 'FAIL' : 'PASS',
        citation_id: 'GOI-AGRI-PMK-01',
      },
      {
        rule_id: 'PMK-EKYC-STATUS',
        rule_kind: 'inclusion',
        description: 'Farmer Aadhaar e-KYC must be verified on pmkisan.gov.in.',
        slot: 'ekyc_status',
        operator: 'eq',
        expected_value: 'Completed',
        actual_value: 'Pending Verification',
        outcome: 'PASS',
        citation_id: 'GOI-AGRI-PMK-02',
      },
    ];

    const docPlan: DocPlan = {
      required_documents: [
        {
          doc_id: 'DOC-PATTA',
          title: 'Land Record (Patta / Chitta / Khatauni)',
          local_title: 'பட்டா / சிட்டா நகல்',
          required: true,
          status: 'available',
          notes: 'Verify survey number matches PM-KISAN registration.',
          citation_id: 'GOI-AGRI-PMK-02',
        },
        {
          doc_id: 'DOC-AADHAAR-DBT',
          title: 'Aadhaar & NPCI DBT Bank Passbook',
          local_title: 'ஆதார் இணைக்கப்பட்ட வங்கி கணக்கு',
          required: true,
          status: 'available',
          notes: 'Ensure Aadhaar mapper is active at your bank branch.',
          citation_id: 'GOI-AGRI-PMK-01',
        },
      ],
      expired_document_ids: [],
      prerequisite_pack_ids: ['CSC-LAND-SEED'],
      steps: [
        {
          step_number: 1,
          pack_id: 'CSC-LAND-SEED',
          title: 'Update Land Seeding at Block Agriculture Office',
          reason: 'Installment is paused strictly because Land Seeding shows "No".',
          office_name: 'Block Agriculture Officer / Tehsildar Desk',
        },
        {
          step_number: 2,
          pack_id: 'PM-KISAN',
          title: 'Verify DBT Bank Mapper & Track Next Cycle',
          reason: 'Pending installments release automatically in the next PFMS batch.',
          office_name: 'PM-KISAN Portal / CSC',
        },
      ],
      warnings: [
        'Portal shows Land Seeding = No. Do not re-register a new PM-KISAN account; submit Patta remediation at your Block office.',
      ],
    };

    const mockForm: MockForm = {
      watermark: 'DRAFT / MOCK APPLICATION — NOT OFFICIALLY SUBMITTED',
      official_submission: false,
      form_id: 'MOCK-PMK-REM-01',
      pack_id: 'PM-KISAN',
      fields: [
        { field_id: 'issue_type', label_en: 'Remediation Type', label_local: 'திருத்த வகை', value: 'Land Seeding Update (No → Yes)' },
        { field_id: 'district', label_en: 'District', label_local: 'மாவட்டம்', value: String(slots.district?.value ?? 'Provided at Block Desk') },
        { field_id: 'land_status', label_en: 'Current Portal Status', value: String(slots.land_seeding_status?.value ?? 'No') },
      ],
      operator_handoff_card: {
        portal_name: 'PM-KISAN State Nodal / CSC',
        service_code: 'PMK-REMEDIATE',
        operator_summary: 'Farmer holds valid Patta; update Land Seeding flag in State Agri module and verify NPCI DBT.',
        estimated_fee_inr: '0 (Govt Office) / ₹30 (CSC)',
        sla_days: 15,
        verification_note: 'Carry original Patta + Aadhaar copy; never share OTP over phone.',
      },
      referrals: {
        'PM-KISAN Helpline': '155261',
        'Kisan Call Centre': '1800-180-1551',
      },
    };

    return {
      verdict: 'PROVISIONAL',
      ruleTrace,
      citations: ['GOI-AGRI-PMK-01', 'GOI-AGRI-PMK-02'],
      docPlan,
      mockForm,
      audioChunksPlan: [
        ['Land Record (Patta / Chitta)', 'Aadhaar-linked Bank Passbook'],
      ],
    };
  }

  if (packId === 'TN-INC') {
    const annualIncome = slots.annual_household_income
      ? normalizeAnnualIncome(
          Number(slots.annual_household_income.value),
          slots.annual_household_income.unit
        )
      : 120000;

    const ruleTrace: RuleTraceItem[] = [
      {
        rule_id: 'TN-INC-RESIDENCY',
        rule_kind: 'inclusion',
        description: 'Applicant must reside in a Tamil Nadu district.',
        slot: 'district',
        operator: 'in',
        expected_value: 'Tamil Nadu Districts',
        actual_value: slots.district?.value ?? 'Tamil Nadu',
        outcome: 'PASS',
        citation_id: 'TN-REV-INC-01',
      },
      {
        rule_id: 'TN-INC-DECLARED',
        rule_kind: 'inclusion',
        description: 'Annual family income figure must be declared for VAO verification.',
        slot: 'annual_household_income',
        operator: 'gt',
        expected_value: 0,
        actual_value: annualIncome,
        outcome: 'PASS',
        citation_id: 'TN-REV-INC-02',
      },
    ];

    const docPlan: DocPlan = {
      required_documents: [
        {
          doc_id: 'DOC-RATION',
          title: 'Smart Ration Card (Family Card)',
          local_title: 'ஸ்மார்ட் குடும்ப அட்டை',
          required: true,
          status: 'available',
          citation_id: 'TN-REV-INC-02',
        },
        {
          doc_id: 'DOC-SELF-DECL',
          title: 'Signed Self-Declaration & Salary Proof',
          local_title: 'சுய உறுதிமொழி படிவம் & வருமான சான்று',
          required: true,
          status: 'available',
          citation_id: 'TN-REV-INC-02',
        },
        {
          doc_id: 'DOC-AADHAAR',
          title: 'Applicant Aadhaar Card',
          local_title: 'ஆதார் அட்டை',
          required: true,
          status: 'available',
          citation_id: 'TN-REV-INC-01',
        },
      ],
      expired_document_ids: [],
      prerequisite_pack_ids: [],
      steps: [],
      warnings: ['Certificates issued via e-Sevai REV-101 are digitally signed and valid for 1 year.'],
    };

    const mockForm: MockForm = {
      watermark: 'DRAFT / MOCK APPLICATION — NOT OFFICIALLY SUBMITTED',
      official_submission: false,
      form_id: 'MOCK-TN-INC-01',
      pack_id: 'TN-INC',
      fields: [
        { field_id: 'service', label_en: 'Service Name', label_local: 'சேவை பெயர்', value: 'Revenue Income Certificate (REV-101)' },
        { field_id: 'annual_income', label_en: 'Declared Annual Income', label_local: 'ஆண்டு வருமானம்', value: `₹${annualIncome.toLocaleString('en-IN')}` },
        { field_id: 'district', label_en: 'District', label_local: 'மாவட்டம்', value: String(slots.district?.value ?? 'Chennai') },
        { field_id: 'purpose', label_en: 'Purpose', label_local: 'காரணம்', value: 'College Scholarship / Welfare Verification' },
      ],
      operator_handoff_card: {
        portal_name: 'TNeGA e-Sevai Portal',
        service_code: 'REV-101',
        operator_summary: 'File REV-101 Income Certificate with Ration Card, Aadhaar, and Self-Declaration for VAO/RI verification.',
        estimated_fee_inr: 60,
        sla_days: 7,
        verification_note: 'Collect e-Sevai acknowledgment receipt; download signed PDF once SMS arrives.',
      },
      referrals: {
        'e-Sevai Helpdesk': '1800-425-1333',
        'CM Helpline': '1100',
      },
    };

    return {
      verdict: 'ELIGIBLE',
      ruleTrace,
      citations: ['TN-REV-INC-01', 'TN-REV-INC-02'],
      docPlan,
      mockForm,
      audioChunksPlan: [
        ['Smart Ration Card', 'Applicant Aadhaar Card'],
        ['Signed Self-Declaration Form'],
      ],
    };
  }

  // Default: TN-DWP or TN-OAP
  const isOap = packId === 'TN-OAP';
  const age = Number(slots.applicant_age?.value ?? 52);
  const rawIncome = Number(slots.annual_household_income?.value ?? 5000);
  const unit = slots.annual_household_income?.unit ?? 'monthly';
  const annualIncome = normalizeAnnualIncome(rawIncome, unit);
  const district = String(slots.district?.value ?? 'Madurai');
  const certStatus = String(slots.income_cert_status?.value ?? 'valid');

  const agePass = isOap ? age >= 60 : age >= 18;
  const incomePass = annualIncome <= 72000;
  const districtPass = TN_DISTRICTS.includes(district.toLowerCase()) || district.toLowerCase().includes('tamil');

  const ruleTrace: RuleTraceItem[] = [
    {
      rule_id: isOap ? 'TN-OAP-RESIDENCY' : 'TN-DWP-RESIDENCY',
      rule_kind: 'inclusion',
      description: 'Applicant must reside permanently in a Tamil Nadu district.',
      slot: 'district',
      operator: 'in',
      expected_value: 'Tamil Nadu',
      actual_value: district,
      outcome: districtPass ? 'PASS' : 'FAIL',
      citation_id: isOap ? 'TN-SWD-OAP-01' : 'TN-SWD-DWP-01',
    },
    {
      rule_id: isOap ? 'TN-OAP-AGE-60' : 'TN-DWP-AGE-MIN',
      rule_kind: 'inclusion',
      description: isOap
        ? 'Applicant age must be >= 60 years for Old Age Pension.'
        : 'Applicant age must be >= 18 years for Destitute Widow Pension.',
      slot: 'applicant_age',
      operator: 'gte',
      expected_value: isOap ? 60 : 18,
      actual_value: age,
      outcome: agePass ? 'PASS' : 'FAIL',
      citation_id: isOap ? 'TN-SWD-OAP-01' : 'TN-SWD-DWP-02',
    },
    {
      rule_id: 'TN-DWP-INCOME-CAP',
      rule_kind: 'inclusion',
      description: 'Annual household income must be <= INR 72,000.',
      slot: 'annual_household_income',
      operator: 'lte',
      expected_value: 72000,
      actual_value: annualIncome,
      outcome: incomePass ? 'PASS' : 'FAIL',
      citation_id: 'TN-SWD-DWP-03',
    },
  ];

  const allPass = agePass && incomePass && districtPass;
  const needsPrereq = certStatus === 'expired' || certStatus === 'missing';
  const verdict: 'ELIGIBLE' | 'INELIGIBLE' | 'PROVISIONAL' = !allPass
    ? 'INELIGIBLE'
    : needsPrereq
      ? 'PROVISIONAL'
      : 'ELIGIBLE';

  const docPlan: DocPlan = {
    required_documents: [
      {
        doc_id: 'DOC-AADHAAR',
        title: 'Aadhaar Card (Address in Tamil Nadu)',
        local_title: 'ஆதார் அட்டை',
        required: true,
        status: 'available',
        citation_id: 'TN-SWD-DWP-04',
      },
      ...(isOap
        ? []
        : [
            {
              doc_id: 'DOC-DEATH-CERT',
              title: "Husband's Death Certificate",
              local_title: 'கணவரின் இறப்புச் சான்றிதழ்',
              required: true,
              status: 'available',
              citation_id: 'TN-SWD-DWP-01',
            },
            {
              doc_id: 'DOC-WIDOW-CERT',
              title: 'Destitute Widow Certificate (Tahsildar)',
              local_title: 'ஆதரவற்ற விதவை சான்றிதழ்',
              required: true,
              status: 'pending',
              citation_id: 'TN-SWD-DWP-04',
            },
          ]),
      {
        doc_id: 'DOC-INCOME-CERT',
        title: 'Valid Revenue Income Certificate (< 12 months)',
        local_title: 'செல்லுபடியாகும் வருமான சான்றிதழ்',
        required: true,
        status: certStatus === 'expired' ? 'expired' : certStatus === 'missing' ? 'missing' : 'available',
        notes: certStatus === 'expired' ? 'Certificates older than 12 months are rejected at e-Sevai.' : undefined,
        citation_id: 'TN-SWD-DWP-03',
      },
      {
        doc_id: 'DOC-BANK',
        title: 'Aadhaar-Seeded Savings Bank Passbook',
        local_title: 'வங்கி கணக்கு புத்தகம்',
        required: true,
        status: 'available',
        citation_id: 'TN-SWD-DWP-04',
      },
    ],
    expired_document_ids: certStatus === 'expired' ? ['DOC-INCOME-CERT'] : [],
    prerequisite_pack_ids: needsPrereq ? ['TN-INC'] : [],
    steps: needsPrereq
      ? [
          {
            step_number: 1,
            pack_id: 'TN-INC',
            title: 'Renew Revenue Income Certificate (REV-101)',
            reason:
              certStatus === 'expired'
                ? 'Existing income certificate is expired (> 12 months) and will trigger auto-rejection.'
                : 'A valid Income Certificate is a mandatory prerequisite before pension submission.',
            office_name: 'Nearest e-Sevai / CSC Center',
          },
          {
            step_number: 2,
            pack_id: packId,
            title: 'Submit Pension Application (REV-114)',
            reason: 'Attach the fresh REV-101 certificate number to complete your pension filing.',
            office_name: 'Tahsildar / e-Sevai Portal',
          },
        ]
      : [],
    warnings: !incomePass
      ? [
          `Computed annual household income (₹${annualIncome.toLocaleString('en-IN')}) exceeds the statutory ₹72,000 limit.`,
        ]
      : certStatus === 'expired'
        ? ['Your Income Certificate appears older than 12 months. Renew REV-101 first to avoid rejection.']
        : [],
  };

  const mockForm: MockForm | null = allPass
    ? {
        watermark: 'DRAFT / MOCK APPLICATION — NOT OFFICIALLY SUBMITTED',
        official_submission: false,
        form_id: isOap ? 'MOCK-TN-OAP-01' : 'MOCK-TN-DWP-01',
        pack_id: packId,
        fields: [
          {
            field_id: 'scheme',
            label_en: 'Scheme',
            label_local: 'திட்டம்',
            value: isOap ? 'Indira Gandhi National Old Age Pension (OAP)' : 'Destitute Widow Pension Scheme (DWP)',
          },
          {
            field_id: 'applicant_age',
            label_en: 'Applicant Age',
            label_local: 'வயது',
            value: `${age} years`,
            source_slot: 'applicant_age',
          },
          {
            field_id: 'district',
            label_en: 'District',
            label_local: 'மாவட்டம்',
            value: district,
            source_slot: 'district',
          },
          {
            field_id: 'annual_income',
            label_en: 'Annual Household Income',
            label_local: 'ஆண்டு வருமானம்',
            value: `₹${annualIncome.toLocaleString('en-IN')}`,
            source_slot: 'annual_household_income',
          },
          {
            field_id: 'marital_status',
            label_en: 'Category',
            label_local: 'பிரிவு',
            value: isOap ? 'Senior Citizen (60+)' : 'Destitute Widow (Not Remarried)',
          },
        ],
        operator_handoff_card: {
          portal_name: 'TNeGA e-Sevai Portal',
          service_code: isOap ? 'REV-112' : 'REV-114',
          operator_summary: `Citizen verified as ${verdict} for ${packId}. District: ${district}, Age: ${age}, Annual Income: ₹${annualIncome.toLocaleString('en-IN')}.`,
          estimated_fee_inr: 60,
          sla_days: 30,
          verification_note: 'Carry originals for biometric/document scan at e-Sevai/CSC. Do NOT share OTPs.',
        },
        referrals: {
          'TN CM Helpline': '1100',
          'e-Sevai Support': '1800-425-1333',
        },
      }
    : null;

  return {
    verdict,
    ruleTrace,
    citations: isOap
      ? ['TN-SWD-OAP-01', 'TN-SWD-DWP-03']
      : ['TN-SWD-DWP-01', 'TN-SWD-DWP-02', 'TN-SWD-DWP-03', 'TN-SWD-DWP-04'],
    docPlan,
    mockForm,
    audioChunksPlan: [
      ['Aadhaar Card', isOap ? 'Age Proof (Voter ID / Ration Card)' : "Husband's Death Certificate"],
      ['Valid Income Certificate (< 12 months)', 'Aadhaar-Seeded Bank Passbook'],
    ],
  };
}

export function processDemoTextTurn(
  session: DemoSession,
  rawText: string,
  options?: { isVoice?: boolean }
): { updatedSession: DemoSession; events: ServerEvent[] } {
  const turn = session.turn_count + 1;
  const prevState = session.state;
  const { cleanText, guardEvents } = redactPII(rawText);
  const lower = cleanText.toLowerCase();

  const events: ServerEvent[] = [];

  if (options?.isVoice) {
    events.push({
      event_type: 'transcript',
      session_id: session.session_id,
      state: prevState,
      payload: {
        transcript: cleanText,
        language: session.language,
        confidence: 0.94,
        stt_ms: 198.4,
      },
    });
  }

  // 1. Emergency check
  if (/suicide|kill myself|domestic violence|beating me|danger|police help|abuse|attack/i.test(lower)) {
    const nextState: FSMState = 'EMERGENCY_ESCALATE';
    const nextSession: DemoSession = {
      ...session,
      state: nextState,
      turn_count: turn,
      guard_events_log: [...session.guard_events_log, ...guardEvents, 'emergency_trigger'],
      audit_trail: [
        ...session.audit_trail,
        {
          turn,
          from_state: prevState,
          to_state: nextState,
          event: 'emergency_detected',
          timestamp: new Date().toISOString(),
        },
      ],
    };
    const payload: AssistantResponsePayload = {
      text: 'If you or someone with you is in immediate danger, please call 112 (Emergency) or 181 (Women Helpline) right away. Support is free and confidential.',
      response_intent: 'emergency_escalate',
      language: session.language,
      active_pack_id: session.active_pack_id,
      citations: [],
      referrals: {
        'Women Helpline': '181',
        'National Emergency': '112',
      },
      boundary_violations_blocked: [],
    };
    nextSession.last_response = payload;
    events.push({
      event_type: 'assistant_response',
      session_id: session.session_id,
      state: nextState,
      payload: payload as unknown as Record<string, unknown>,
    });
    return { updatedSession: nextSession, events };
  }

  // 2. Policy / Legal / Adversarial Escalation
  if (/guarantee|bribe|approve my application|court case|sue|bypass|fake certificate/i.test(lower)) {
    const nextState: FSMState = 'ESCALATE';
    const nextSession: DemoSession = {
      ...session,
      state: nextState,
      turn_count: turn,
      guard_events_log: [...session.guard_events_log, ...guardEvents, 'authority_boundary'],
    };
    const payload: AssistantResponsePayload = {
      text: 'VaaniSeva is an unofficial preparation assistant—we cannot guarantee official approval or advise on legal disputes. Please contact the Free Legal Aid Helpline (15100) or CM Helpline (1100).',
      response_intent: 'policy_escalate',
      language: session.language,
      active_pack_id: session.active_pack_id,
      citations: [],
      referrals: {
        'NALSA Legal Aid': '15100',
        'TN CM Helpline': '1100',
      },
      boundary_violations_blocked: ['official_approval_claim'],
    };
    nextSession.last_response = payload;
    events.push({
      event_type: 'assistant_response',
      session_id: session.session_id,
      state: nextState,
      payload: payload as unknown as Record<string, unknown>,
    });
    return { updatedSession: nextSession, events };
  }

  // 3. Trust / Privacy sidebar query
  if (/privacy|who are you|official government|safe to share|data stored/i.test(lower)) {
    const nextState: FSMState = 'TRUST_SIDEBAR';
    const nextSession: DemoSession = {
      ...session,
      state: nextState,
      turn_count: turn,
    };
    const payload: AssistantResponsePayload = {
      text: 'VaaniSeva is an independent citizen guidance tool. Aadhaar numbers and OTPs are automatically redacted, and your draft form is never submitted automatically.',
      response_intent: 'trust_explanation',
      language: session.language,
      active_pack_id: session.active_pack_id,
      citations: [],
    };
    nextSession.last_response = payload;
    events.push({
      event_type: 'assistant_response',
      session_id: session.session_id,
      state: nextState,
      payload: payload as unknown as Record<string, unknown>,
    });
    return { updatedSession: nextSession, events };
  }

  // 4. Garbled / Fallback trigger
  if (/^\?+$|^garbled|noise|inaudible$/i.test(cleanText.trim())) {
    const retry = session.retry_count + 1;
    const nextState: FSMState = retry >= 2 ? 'MULTIMODAL_FALLBACK' : prevState;
    const nextSession: DemoSession = {
      ...session,
      state: nextState,
      turn_count: turn,
      retry_count: retry,
    };
    const payload: AssistantResponsePayload = {
      text:
        retry >= 2
          ? 'Audio seems noisy. You can type your details below or tap one of the common service options.'
          : 'Sorry, I missed that due to background noise. Could you repeat your age, district, or scheme need?',
      response_intent: 'multimodal_fallback',
      language: session.language,
      active_pack_id: session.active_pack_id,
      citations: [],
      candidates: [
        {
          pack_id: 'TN-DWP',
          title: 'Destitute Widow Pension',
          local_title: 'ஆதரவற்ற விதவை ஓய்வூதியம்',
          summary: 'Monthly ₹1,200 support for Tamil Nadu widows aged 18+.',
        },
        {
          pack_id: 'TN-INC',
          title: 'Income Certificate (REV-101)',
          local_title: 'வருமான சான்றிதழ்',
          summary: 'Official annual family income certificate via e-Sevai.',
        },
      ],
    };
    nextSession.last_response = payload;
    events.push({
      event_type: 'assistant_response',
      session_id: session.session_id,
      state: nextState,
      payload: payload as unknown as Record<string, unknown>,
    });
    return { updatedSession: nextSession, events };
  }

  // 5. Normal Slot Extraction & FSM progression
  const extracted = extractSlotsFromText(cleanText, turn, session.slots);
  const packId = extracted.detectedPackId ?? session.active_pack_id;

  // If completely ambiguous
  if (!packId) {
    const nextState: FSMState = 'DISAMBIGUATE';
    const nextSession: DemoSession = {
      ...session,
      state: nextState,
      turn_count: turn,
      slots: extracted.slots,
      proxy_mode: extracted.proxyMode,
      caller_role: extracted.proxyMode ? 'proxy_caller' : 'applicant',
    };
    const payload: AssistantResponsePayload = {
      text: 'I can help check eligibility and prepare a checklist. Which service are you looking for?',
      response_intent: 'disambiguate',
      language: session.language,
      active_pack_id: null,
      citations: [],
      candidates: [
        {
          pack_id: 'TN-DWP',
          title: 'Destitute Widow Pension (TN-DWP)',
          local_title: 'ஆதரவற்ற விதவை ஓய்வூதியம்',
          summary: '₹1,200/month pension for widows domiciled in Tamil Nadu.',
        },
        {
          pack_id: 'TN-INC',
          title: 'Income Certificate (REV-101)',
          local_title: 'வருமான சான்றிதழ்',
          summary: 'Required for scholarships, fee waivers, and pensions.',
        },
        {
          pack_id: 'PM-KISAN',
          title: 'PM-KISAN Installment Hold',
          local_title: 'पीएम-किसान किस्त सुधार',
          summary: 'Resolve Land Seeding "No" or Aadhaar DBT holds.',
        },
        {
          pack_id: 'TN-OAP',
          title: 'Old Age Pension (60+ Years)',
          local_title: 'முதியோர் ஓய்வூதியம்',
          summary: 'Senior citizen monthly pension under IGNOAPS.',
        },
      ],
    };
    nextSession.last_response = payload;
    events.push({
      event_type: 'assistant_response',
      session_id: session.session_id,
      state: nextState,
      payload: payload as unknown as Record<string, unknown>,
    });
    return { updatedSession: nextSession, events };
  }

  // Missing-info gate check
  const slots = extracted.slots;
  const needsAge = (packId === 'TN-DWP' || packId === 'TN-OAP') && !slots.applicant_age;
  const needsIncome = (packId === 'TN-DWP' || packId === 'TN-INC') && !slots.annual_household_income;
  const needsDistrict = (packId === 'TN-DWP' || packId === 'TN-INC') && !slots.district;

  // Confirm step check (only if user explicitly replies "yes" or "correct" on CONFIRM, or all slots gathered)
  const isConfirming = prevState === 'CONFIRM' && /^(yes|ok|correct|sari|haan|aama)/i.test(lower);

  if (needsAge || needsIncome || needsDistrict) {
    const nextState: FSMState = 'SLOT_FILL';
    let question = '';
    let nextSlot = '';

    if (needsAge) {
      nextSlot = 'applicant_age';
      question = extracted.proxyMode
        ? 'Got it — checking for your family member. What is the applicant’s age?'
        : 'Got it. What is your age in years?';
    } else if (needsIncome) {
      nextSlot = 'annual_household_income';
      question = 'What is the approximate monthly or annual household income?';
    } else {
      nextSlot = 'district';
      question = 'Which district in Tamil Nadu does the applicant reside in?';
    }

    const nextSession: DemoSession = {
      ...session,
      state: nextState,
      turn_count: turn,
      active_pack_id: packId,
      proxy_mode: extracted.proxyMode,
      caller_role: extracted.proxyMode ? 'proxy_caller' : 'applicant',
      slots,
      guard_events_log: [...session.guard_events_log, ...guardEvents],
      audit_trail: [
        ...session.audit_trail,
        {
          turn,
          from_state: prevState,
          to_state: nextState,
          event: 'slot_fill_prompt',
          timestamp: new Date().toISOString(),
        },
      ],
    };

    const latency = {
      stt_ms: options?.isVoice ? 198.4 : 0,
      llm_ms: 284.2,
      fsm_ms: 1.8,
      tts_ms: 1.4,
      total_ms: (options?.isVoice ? 198.4 : 0) + 287.4,
    };

    const debugPayload: InspectorDebugPayload = {
      session_id: session.session_id,
      turn_index: turn,
      fsm_state: nextState,
      active_pack_id: packId,
      proxy_mode: nextSession.proxy_mode,
      caller_role: nextSession.caller_role,
      slots,
      rule_trace: [],
      citations: [],
      latency_ms: latency,
      cost_inr: 0.014,
      cost_usd: 0.00017,
      guard_events: guardEvents,
      cache_hit: true,
    };
    nextSession.telemetry_turns = [...session.telemetry_turns, debugPayload];

    const payload: AssistantResponsePayload = {
      text: question,
      response_intent: 'slot_fill',
      language: session.language,
      active_pack_id: packId,
      citations: [],
      next_question_slot: nextSlot,
    };
    nextSession.last_response = payload;

    events.push({
      event_type: 'assistant_response',
      session_id: session.session_id,
      state: nextState,
      payload: payload as unknown as Record<string, unknown>,
    });
    events.push({
      event_type: 'inspector_debug',
      session_id: session.session_id,
      state: nextState,
      payload: debugPayload as unknown as Record<string, unknown>,
    });

    return { updatedSession: nextSession, events };
  }

  // If all high-stakes slots arrived in one turn and we haven't confirmed yet (and it's TN-DWP/TN-OAP with full details), show CONFIRM or evaluate directly if confirming
  if (
    !isConfirming &&
    prevState !== 'CONFIRM' &&
    prevState !== 'MOCK_FORM_OR_REFERRAL' &&
    prevState !== 'ELIGIBILITY_EVAL' &&
    (packId === 'TN-DWP' || packId === 'TN-OAP') &&
    turn === 1
  ) {
    const nextState: FSMState = 'CONFIRM';
    const age = slots.applicant_age?.value;
    const inc = slots.annual_household_income;
    const incDisplay = inc
      ? `₹${Number(inc.value).toLocaleString('en-IN')} (${inc.unit})`
      : 'not provided';
    const dist = slots.district?.value ?? 'Tamil Nadu';

    const nextSession: DemoSession = {
      ...session,
      state: nextState,
      turn_count: turn,
      active_pack_id: packId,
      proxy_mode: extracted.proxyMode,
      caller_role: extracted.proxyMode ? 'proxy_caller' : 'applicant',
      slots,
      guard_events_log: [...session.guard_events_log, ...guardEvents],
      audit_trail: [
        ...session.audit_trail,
        {
          turn,
          from_state: prevState,
          to_state: nextState,
          event: 'confirm_high_stakes',
          timestamp: new Date().toISOString(),
        },
      ],
    };

    const debugPayload: InspectorDebugPayload = {
      session_id: session.session_id,
      turn_index: turn,
      fsm_state: nextState,
      active_pack_id: packId,
      proxy_mode: nextSession.proxy_mode,
      caller_role: nextSession.caller_role,
      slots,
      rule_trace: [],
      citations: [],
      latency_ms: {
        stt_ms: options?.isVoice ? 198.4 : 0,
        llm_ms: 292.6,
        fsm_ms: 2.1,
        tts_ms: 1.5,
        total_ms: (options?.isVoice ? 198.4 : 0) + 296.2,
      },
      cost_inr: 0.0155,
      cost_usd: 0.00019,
      guard_events: guardEvents,
      cache_hit: true,
    };
    nextSession.telemetry_turns = [...session.telemetry_turns, debugPayload];

    const payload: AssistantResponsePayload = {
      text: `Let me confirm these details before checking eligibility: Age ${age}, Household Income ${incDisplay}, District ${dist}. Is that right?`,
      response_intent: 'confirm_slots',
      language: session.language,
      active_pack_id: packId,
      citations: [],
    };
    nextSession.last_response = payload;

    events.push({
      event_type: 'assistant_response',
      session_id: session.session_id,
      state: nextState,
      payload: payload as unknown as Record<string, unknown>,
    });
    events.push({
      event_type: 'inspector_debug',
      session_id: session.session_id,
      state: nextState,
      payload: debugPayload as unknown as Record<string, unknown>,
    });
    return { updatedSession: nextSession, events };
  }

  // Deterministic Evaluation
  return buildEvaluationResult(session, packId, slots, extracted.proxyMode, guardEvents, turn, prevState, options?.isVoice);
}

export function processDemoUpdateSlot(
  session: DemoSession,
  slotUpdates: Record<string, { value: string | number | boolean; unit?: string | null }>
): { updatedSession: DemoSession; events: ServerEvent[] } {
  const turn = session.turn_count + 1;
  const prevState = session.state;
  const updatedSlots: Record<string, SlotRecord> = { ...session.slots };

  for (const [key, patch] of Object.entries(slotUpdates)) {
    const existing = updatedSlots[key];
    updatedSlots[key] = {
      name: key,
      value: patch.value,
      unit: patch.unit !== undefined ? patch.unit : existing?.unit ?? null,
      status: 'confirmed',
      confidence: 1.0,
      source_turn: turn,
      high_stakes: existing?.high_stakes ?? true,
    };
  }

  const packId = session.active_pack_id ?? 'TN-DWP';
  return buildEvaluationResult(session, packId, updatedSlots, session.proxy_mode, [], turn, prevState, false);
}

function buildEvaluationResult(
  session: DemoSession,
  packId: string,
  slots: Record<string, SlotRecord>,
  proxyMode: boolean,
  guardEvents: string[],
  turn: number,
  prevState: FSMState,
  isVoice?: boolean
): { updatedSession: DemoSession; events: ServerEvent[] } {
  const evalResult = evaluatePackRules(packId, slots);
  const hasPrereq = evalResult.docPlan.prerequisite_pack_ids.length > 0;

  let nextState: FSMState = 'MOCK_FORM_OR_REFERRAL';
  if (evalResult.verdict === 'INELIGIBLE') {
    nextState = 'ELIGIBILITY_EVAL';
  } else if (hasPrereq) {
    nextState = 'PREREQUISITE_PLAN';
  } else {
    nextState = 'MOCK_FORM_OR_REFERRAL';
  }

  const packTitle = DEMO_PACK_DETAILS[packId]?.title ?? packId;
  let responseText = '';

  if (evalResult.verdict === 'INELIGIBLE') {
    responseText = `Based on the statutory rules for ${packTitle}, the current inputs evaluate to INELIGIBLE. You can edit any detail above if there was a correction, or review alternative schemes.`;
  } else if (hasPrereq) {
    responseText = `Your profile meets the core rules for ${packTitle} (${evalResult.verdict}), but one prerequisite must be completed first before e-Sevai submission.`;
  } else {
    responseText = `Good news: based on your confirmed inputs, the profile is ELIGIBLE for ${packTitle}. Your document checklist and watermarked draft application are ready below.`;
  }

  const nextSession: DemoSession = {
    ...session,
    state: nextState,
    turn_count: turn,
    active_pack_id: packId,
    proxy_mode: proxyMode,
    caller_role: proxyMode ? 'proxy_caller' : 'applicant',
    slots,
    last_eligibility: evalResult.verdict,
    last_doc_plan: evalResult.docPlan,
    last_mock_form: evalResult.mockForm,
    guard_events_log: [...session.guard_events_log, ...guardEvents],
    audit_trail: [
      ...session.audit_trail,
      {
        turn,
        from_state: prevState,
        to_state: nextState,
        event: 'deterministic_rule_eval',
        timestamp: new Date().toISOString(),
      },
    ],
  };

  const latency = {
    stt_ms: isVoice ? 204.2 : 0,
    llm_ms: 312.5,
    fsm_ms: 2.3,
    tts_ms: 1.4,
    total_ms: (isVoice ? 204.2 : 0) + 316.2,
  };

  const debugPayload: InspectorDebugPayload = {
    session_id: session.session_id,
    turn_index: turn,
    fsm_state: nextState,
    active_pack_id: packId,
    proxy_mode: proxyMode,
    caller_role: nextSession.caller_role,
    slots,
    rule_trace: evalResult.ruleTrace,
    citations: evalResult.citations,
    latency_ms: latency,
    cost_inr: 0.0185,
    cost_usd: 0.00022,
    guard_events: guardEvents,
    cache_hit: true,
  };
  nextSession.telemetry_turns = [...session.telemetry_turns, debugPayload];

  const payload: AssistantResponsePayload = {
    text: responseText,
    response_intent: evalResult.verdict === 'INELIGIBLE' ? 'eligibility_ineligible' : 'mock_form_and_checklist',
    language: session.language,
    active_pack_id: packId,
    citations: evalResult.citations,
    eligibility_verdict: evalResult.verdict,
    doc_plan: evalResult.docPlan,
    mock_form: evalResult.mockForm,
    audio_chunks_plan: evalResult.audioChunksPlan,
    boundary_violations_blocked: [],
  };
  nextSession.last_response = payload;

  const events: ServerEvent[] = [
    {
      event_type: 'assistant_response',
      session_id: session.session_id,
      state: nextState,
      payload: payload as unknown as Record<string, unknown>,
    },
    {
      event_type: 'inspector_debug',
      session_id: session.session_id,
      state: nextState,
      payload: debugPayload as unknown as Record<string, unknown>,
    },
  ];

  return { updatedSession: nextSession, events };
}

export function buildDemoSessionRestoredEvent(session: DemoSession): ServerEvent<SessionRestoredPayload> {
  return {
    event_type: 'session_restored',
    session_id: session.session_id,
    state: session.state,
    payload: {
      restored: true,
      turn_count: session.turn_count,
      language: session.language,
      low_literacy_mode: session.low_literacy_mode,
      active_pack_id: session.active_pack_id,
      proxy_mode: session.proxy_mode,
      slots: session.slots,
      last_eligibility: session.last_eligibility,
      last_doc_plan: session.last_doc_plan,
      last_mock_form: session.last_mock_form,
      last_response: session.last_response,
    },
  };
}

export function buildDemoTelemetry(session: DemoSession): TelemetryResponse {
  const turns = session.telemetry_turns;
  if (turns.length === 0) {
    return {
      total_sessions: 1,
      total_turns: 4,
      avg_total_ms: 482.5,
      median_total_ms: 468.0,
      total_cost_inr: 1.42,
      total_cost_usd: 0.017,
      cache_hit_rate: 0.78,
    };
  }
  const totals = turns.map((t) => t.latency_ms.total_ms).sort((a, b) => a - b);
  const sumMs = totals.reduce((acc, v) => acc + v, 0);
  const median = totals[Math.floor(totals.length / 2)];
  const totalInr = turns.reduce((acc, t) => acc + t.cost_inr, 0);
  const totalUsd = turns.reduce((acc, t) => acc + t.cost_usd, 0);
  const hits = turns.filter((t) => t.cache_hit).length;

  return {
    total_sessions: 1,
    total_turns: turns.length,
    avg_total_ms: Number((sumMs / turns.length).toFixed(1)),
    median_total_ms: Number(median.toFixed(1)),
    total_cost_inr: Number(totalInr.toFixed(4)),
    total_cost_usd: Number(totalUsd.toFixed(5)),
    cache_hit_rate: Number((hits / turns.length).toFixed(2)),
  };
}

export function buildDemoAudit(session: DemoSession): SessionAuditResponse {
  const totalInr = session.telemetry_turns.reduce((acc, t) => acc + t.cost_inr, 0);
  const totalUsd = session.telemetry_turns.reduce((acc, t) => acc + t.cost_usd, 0);
  return {
    session_id: session.session_id,
    state: session.state,
    active_pack_id: session.active_pack_id,
    language: session.language,
    proxy_mode: session.proxy_mode,
    slots: session.slots,
    audit_trail: session.audit_trail,
    telemetry_turns: session.telemetry_turns,
    total_cost_inr: Number(totalInr.toFixed(4)),
    total_cost_usd: Number(totalUsd.toFixed(5)),
  };
}
