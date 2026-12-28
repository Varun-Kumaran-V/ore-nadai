# Contributing to Ore Nadai

Thank you for helping families find out why their support stopped.

## Adding or changing a scheme, a reason or a fix

The facts are in `backend/service_packs/support/`, and the code reads them from there.

| File | What it holds |
| --- | --- |
| `schemes.json` | Scheme groups, their status pages, helplines, offices, and the reasons and questions that apply |
| `causes.json` | Each reason, its fix, the place, the papers and the sources |
| `checks.json` | The proof questions, and what each answer shows or rules out |
| `guide.json` | Sources, official pages and dated news |
| `practice_records.json` | Made-up payment records for trying the app |

1. Use official pages for rules, such as `.gov.in` sites, Government Orders and Gazette notices. Mark any other source with `"official": false`.
2. Add the source to `guide.json` first, then name it in the reason, fix or news item that uses it.
3. Write the Tamil, Hindi and English text in everyday words, the way people speak.
4. Add a test call to `tests/unit/test_support_case.py` that ends with the new reason.

`support_guide.py` stops the app from loading if a file names a source, page or reason that does not exist.

## Coding rules

- Python 3.11 or newer, with types. Pydantic v2 for structured data.
- The reason is chosen in `backend/app/core/support_case.py`, never in a prompt.
- Never go around `policy_guard.py`. Never log an OTP, a PIN or a full Aadhaar number.
- Tests must pass without keys or a network.

## Before you open a pull request

- [ ] `ruff check --config backend/pyproject.toml backend tests` shows no errors.
- [ ] `pytest -q tests` passes.
- [ ] `npm run lint` and `npm run build` pass in `frontend`.
- [ ] Every new fact has a source.
- [ ] There are no real people's details, OTPs, Aadhaar numbers or keys in code, tests or commits.
- [ ] The README and `docs/` match the change.
