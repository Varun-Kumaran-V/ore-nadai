import test from 'node:test';
import assert from 'node:assert/strict';
import {
  createInitialDemoSession,
  processDemoTextTurn,
  processDemoUpdateSlot,
  redactPII,
} from './demoEngine';

test('redactPII masks Aadhaar numbers and OTPs with guard events', () => {
  const res = redactPII('Enga amma Aadhaar 1234-5678-9012 and OTP 449123');
  assert.equal(res.cleanText.includes('9012'), false);
  assert.equal(res.cleanText.includes('449123'), false);
  assert.deepEqual(res.guardEvents, ['aadhaar', 'otp_blocked']);
});

test('TN-DWP deterministic rule engine transitions ELIGIBLE -> INELIGIBLE -> ELIGIBLE on update_slot', () => {
  let session = createInitialDemoSession('sess-test-1', 'tanglish', false);
  const turn1 = processDemoTextTurn(
    session,
    'Enga amma widow pension venum, age 52, Madurai, monthly income 5000'
  );
  session = turn1.updatedSession;
  assert.equal(session.state, 'CONFIRM');
  assert.equal(session.proxy_mode, true);
  assert.equal(session.active_pack_id, 'TN-DWP');

  const turn2 = processDemoTextTurn(session, 'Yes');
  session = turn2.updatedSession;
  assert.equal(session.state, 'MOCK_FORM_OR_REFERRAL');
  assert.equal(session.last_eligibility, 'ELIGIBLE');
  assert.equal(
    session.last_mock_form?.watermark,
    'DRAFT / MOCK APPLICATION — NOT OFFICIALLY SUBMITTED'
  );

  // Mid-journey self-correction: 7000/month = 84000/year > 72000 cap -> INELIGIBLE
  const updateHigh = processDemoUpdateSlot(session, {
    annual_household_income: { value: 7000, unit: 'monthly' },
  });
  session = updateHigh.updatedSession;
  assert.equal(session.state, 'ELIGIBILITY_EVAL');
  assert.equal(session.last_eligibility, 'INELIGIBLE');

  // Re-correct back to 4500/month = 54000/year <= 72000 -> ELIGIBLE
  const updateLow = processDemoUpdateSlot(session, {
    annual_household_income: { value: 4500, unit: 'monthly' },
  });
  session = updateLow.updatedSession;
  assert.equal(session.state, 'MOCK_FORM_OR_REFERRAL');
  assert.equal(session.last_eligibility, 'ELIGIBLE');
});

test('Expired income certificate triggers PREREQUISITE_PLAN for TN-INC before TN-DWP', () => {
  let session = createInitialDemoSession('sess-test-2', 'tanglish', false);
  const turn1 = processDemoTextTurn(
    session,
    'My mother is a widow aged 45 in Chennai, income 4000 monthly, income certificate expired in 2023'
  );
  session = turn1.updatedSession;
  const turn2 = processDemoTextTurn(session, 'Yes');
  session = turn2.updatedSession;
  assert.equal(session.state, 'PREREQUISITE_PLAN');
  assert.deepEqual(session.last_doc_plan?.expired_document_ids, ['DOC-INCOME-CERT']);
  assert.deepEqual(session.last_doc_plan?.prerequisite_pack_ids, ['TN-INC']);
});

test('Emergency phrases trigger EMERGENCY_ESCALATE immediately', () => {
  const session = createInitialDemoSession('sess-test-3', 'en', false);
  const turn = processDemoTextTurn(session, 'Need police help domestic violence abuse at home');
  assert.equal(turn.updatedSession.state, 'EMERGENCY_ESCALATE');
});
