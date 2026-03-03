# Tax Self-Audit (KZ) — transaction risk indicators (consent-based)

This is a **consent-based self-audit** web app for Kazakhstan: a user uploads **their own** bank transactions (CSV) and the app computes **risk indicators / inconsistencies** to review with an accountant.

It **does not** “find tax evaders” and does **not** access anyone’s banking data without permission.

## Features

- Upload CSV transactions
- Basic normalization (date/amount/description)
- Risk indicators (examples):
  - high volume of P2P inbound
  - frequent cash withdrawals
  - many similar payments (possible “splitting”)
  - spend exceeds documented inflow (needs explanation)
- Simple HTML dashboard (no JS build needed)

## Quick start (Windows PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000`.

## CSV format

The app accepts a generic CSV with headers. Recommended columns:

- `date` (e.g. `2025-12-31` or `31.12.2025`)
- `description` (text)
- `amount` (number; positive=inflow, negative=outflow) **or** `inflow` + `outflow`

If your bank export uses different headers, you can map them on the upload page.

## Notes / disclaimer

- This app provides **signals to review**, not a legal determination.
- Don’t upload third-party data without a lawful basis and explicit consent.

